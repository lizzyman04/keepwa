#!/usr/bin/env bash
#
# keepwa collect — build the structured fingerprint of a device (PLAN.md §3).
#
# The output is what a playbook is matched against, and what a device report issue is made of.
# Proprietary ROMs cannot be emulated, so this script is the only way the knowledge base ever
# learns about a phone none of the maintainers owns.
#
# Two ways to run it:
#
#   ./keepwa-collect.sh                 # from a PC, phone on USB, debugging enabled
#   ./keepwa-collect.sh --local         # on the phone itself (Termux, or inside `adb shell`)
#
# It collects no serial number, no IMEI, no phone number, no account. Read the file before you
# paste it anywhere — you should not find anything in there you regret.
#
# This is shell, on purpose: device reports needed to start flowing before the CLI's language
# was decided (see docs/DECISIONS.md #3). When the real CLI exists, `keepwa collect` subsumes
# this and the script stays as the zero-install fallback for on-device use.

set -euo pipefail

VERSION="0.1.0"
WA_PKG="com.whatsapp"
WAB_PKG="com.whatsapp.w4b"
SHIZUKU_PKG="moe.shizuku.privileged.api"

MODE="adb"
SERIAL=""
OUTPUT=""
VERIFY_SIGNATURE="no"

TMPDIR_="$(mktemp -d)"
trap 'rm -rf "$TMPDIR_"' EXIT

PROPS="$TMPDIR_/props"

usage() {
    cat <<'USAGE'
keepwa collect — fingerprint a device for a KeepWA device report

usage: keepwa-collect.sh [options]

  --local                run on the device itself (Termux / adb shell) instead of over adb
  -s, --serial SERIAL    target this device (adb mode, when several are connected)
  -o, --output FILE      write here instead of ./keepwa-report-<device>-<timestamp>.json
      --verify-signature pull WhatsApp's APK and hash its signing certificate (adb mode; slow,
                         needs apksigner or openssl; the digest is reported, never judged —
                         see devices/whatsapp-signatures.json)
  -h, --help             this

Collects no serial, no IMEI, no phone number, no account identifier.
USAGE
}

while [ $# -gt 0 ]; do
    case "$1" in
        --local) MODE="local" ;;
        -s|--serial) SERIAL="${2:?--serial needs a value}"; shift ;;
        -o|--output) OUTPUT="${2:?--output needs a value}"; shift ;;
        --verify-signature) VERIFY_SIGNATURE="yes" ;;
        -h|--help) usage; exit 0 ;;
        *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

log() { printf '%s\n' "$*" >&2; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

# ---------------------------------------------------------------------------------------------
# Running commands on the device

if [ "$MODE" = "adb" ]; then
    command -v adb >/dev/null 2>&1 || die "adb is not on PATH. Install Android platform-tools, or run this on the phone with --local."

    if [ -z "$SERIAL" ]; then
        devices="$(adb devices | awk 'NR>1 && $2=="device" {print $1}')"
        count="$(printf '%s' "$devices" | grep -c . || true)"
        [ "$count" -eq 0 ] && die "no device. Connect the phone, enable USB debugging, and accept the authorization prompt on screen."
        [ "$count" -gt 1 ] && die "several devices connected. Pick one with --serial: $(printf '%s' "$devices" | tr '\n' ' ')"
        SERIAL="$devices"
    fi
    log "device: $SERIAL"
fi

# Run a command on the device and hand back its stdout, without the CR that adb's line
# discipline adds. Never fails the script: a probe that is unsupported on this Android version
# is a fact worth recording, not a crash.
on_device() {
    if [ "$MODE" = "adb" ]; then
        adb -s "$SERIAL" shell "$1" 2>/dev/null | tr -d '\r' || true
    else
        sh -c "$1" 2>/dev/null | tr -d '\r' || true
    fi
}

# ---------------------------------------------------------------------------------------------
# JSON emission. No jq: it is not on a stock phone, and half the point of this script is that it
# runs where nothing is installed.

json_escape() {
    printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g' | tr -d '\000-\037'
}

jstr() { printf '"%s"' "$(json_escape "$1")"; }

# A value we could not read is null, never "" and never false. The difference between "we asked
# and the answer was no" and "we could not ask" is the whole difference between a device report
# that helps and one that misleads.
jstr_or_null() {
    if [ -z "$1" ]; then printf 'null'; else jstr "$1"; fi
}

jbool() {
    case "$1" in
        yes|true|1) printf 'true' ;;
        no|false|0) printf 'false' ;;
        *) printf 'null' ;;
    esac
}

# ---------------------------------------------------------------------------------------------
# Properties

log "reading system properties..."
on_device "getprop" > "$PROPS"
[ -s "$PROPS" ] || die "getprop returned nothing. In adb mode, check the phone is authorized (adb devices)."

prop() {
    sed -n "s/^\[$1\]: \[\(.*\)\]$/\1/p" "$PROPS" | head -n 1
}

MANUFACTURER="$(prop ro.product.manufacturer)"
BRAND="$(prop ro.product.brand)"
MODEL="$(prop ro.product.model)"
DEVICE="$(prop ro.product.device)"
FINGERPRINT="$(prop ro.build.fingerprint)"
SDK="$(prop ro.build.version.sdk)"
RELEASE="$(prop ro.build.version.release)"
PATCH="$(prop ro.build.version.security_patch)"
BUILD_ID="$(prop ro.build.id)"

[ -n "$MANUFACTURER" ] || die "could not read ro.product.manufacturer — this does not look like an Android device."

# The ROM properties that identify the families this project exists for. We emit every one we
# find, not just the one we recognise: the property that turns out to matter on a ROM nobody has
# mapped yet is, by definition, one we are not looking for today.
ROM_PROP_KEYS="
ro.vivo.os.version
ro.vivo.os.name
ro.vivo.os.build.display.id
ro.vivo.product.version
ro.build.version.opporom
ro.build.version.oplusrom
ro.oppo.version
ro.miui.ui.version.name
ro.miui.ui.version.code
ro.mi.os.version.name
ro.mi.os.version.code
ro.build.version.emui
ro.build.version.realmeui
ro.rom.version
"

rom_props_json() {
    local first=1 key value
    printf '{'
    for key in $ROM_PROP_KEYS; do
        value="$(prop "$key")"
        [ -z "$value" ] && continue
        [ $first -eq 0 ] && printf ','
        printf '\n      %s: %s' "$(jstr "$key")" "$(jstr "$value")"
        first=0
    done
    [ $first -eq 0 ] && printf '\n    '
    printf '}'
}

rom_family() {
    if [ -n "$(prop ro.vivo.os.version)" ]; then echo "vivo-funtouch"
    elif [ -n "$(prop ro.mi.os.version.name)" ]; then echo "xiaomi-hyperos"
    elif [ -n "$(prop ro.miui.ui.version.name)" ]; then echo "xiaomi-miui"
    elif [ -n "$(prop ro.build.version.oplusrom)" ] || [ -n "$(prop ro.build.version.opporom)" ]; then echo "oppo-coloros"
    elif [ -n "$(prop ro.build.version.emui)" ]; then echo "huawei-emui"
    else echo ""
    fi
}

ROM_FAMILY="$(rom_family)"

# ---------------------------------------------------------------------------------------------
# Region. A CN ROM and a Global ROM of the same handset behave differently, and the CN one is
# usually the one killing WhatsApp. No single property says which you have, so we record the
# signals and let the engine (and a human) weigh them.

LOCALE="$(prop ro.product.locale)"
[ -n "$LOCALE" ] || LOCALE="$(prop ro.product.locale.language)"
MIUI_REGION="$(prop ro.miui.region)"
OPPO_REGION="$(prop ro.oppo.regionmark)"
VIVO_OVERSEAS="$(prop ro.vivo.product.overseas)"

log "checking installed packages..."
HAS_PLAY="no"
if on_device "pm list packages com.android.vending" | grep -q "com.android.vending"; then
    HAS_PLAY="yes"
fi

HAS_SHIZUKU="no"
if on_device "pm list packages $SHIZUKU_PKG" | grep -q "$SHIZUKU_PKG"; then
    HAS_SHIZUKU="yes"
fi

# Absent Play Store is a strong CN indicator, not proof (a de-Googled Global ROM exists too).
REGION_GUESS="unknown"
if [ "$MIUI_REGION" = "CN" ] || [ "$VIVO_OVERSEAS" = "no" ] || [ "$VIVO_OVERSEAS" = "false" ]; then
    REGION_GUESS="cn"
elif [ -n "$MIUI_REGION" ] || [ "$VIVO_OVERSEAS" = "yes" ] || [ "$VIVO_OVERSEAS" = "true" ]; then
    REGION_GUESS="global"
elif [ "$HAS_PLAY" = "no" ]; then
    REGION_GUESS="cn"
elif [ "$HAS_PLAY" = "yes" ]; then
    REGION_GUESS="global"
fi

# ---------------------------------------------------------------------------------------------
# WhatsApp

whatsapp_installed() {
    on_device "pm path $1" | grep -q "package:" && echo "yes" || echo "no"
}

WA_INSTALLED="$(whatsapp_installed "$WA_PKG")"
WAB_INSTALLED="$(whatsapp_installed "$WAB_PKG")"

WA_VERSION=""
WA_VERSION_CODE=""
WA_INSTALLER=""
if [ "$WA_INSTALLED" = "yes" ]; then
    log "reading WhatsApp package info..."
    WA_DUMP="$TMPDIR_/wa_dump"
    on_device "dumpsys package $WA_PKG" > "$WA_DUMP"
    WA_VERSION="$(sed -n 's/.*versionName=\([^ ]*\).*/\1/p' "$WA_DUMP" | head -n 1)"
    WA_VERSION_CODE="$(sed -n 's/.*versionCode=\([0-9]*\).*/\1/p' "$WA_DUMP" | head -n 1)"
    # `pm list packages com.whatsapp` filters by SUBSTRING: it returns com.whatsapp.w4b as well.
    # Taking the first line would report WhatsApp Business's installer as WhatsApp's on any phone
    # that has both — and `installer` is a signal we reason about, not decoration. Match the
    # package exactly.
    WA_INSTALLER="$(on_device "pm list packages -i $WA_PKG" \
        | grep -E "^package:${WA_PKG}[[:space:]]" \
        | sed -n 's/.*installer=\(.*\)$/\1/p' | head -n 1 || true)"
    if [ -z "$WA_INSTALLER" ] || [ "$WA_INSTALLER" = "null" ]; then
        WA_INSTALLER="$(sed -n 's/.*installerPackageName=\(.*\)$/\1/p' "$WA_DUMP" | head -n 1)"
    fi
fi

# The signing certificate cannot be read from the shell on most Android versions. So we do not
# guess it, and we never report official=false on the strength of a number we did not check:
# telling a legitimate user they are running a mod is the one mistake here that costs us their
# trust permanently. With --verify-signature we pull the APK and hash the cert properly.
WA_SIG=""
WA_SIG_SOURCE="unavailable-from-shell"

if [ "$VERIFY_SIGNATURE" = "yes" ] && [ "$WA_INSTALLED" = "yes" ]; then
    if [ "$MODE" != "adb" ]; then
        log "warning: --verify-signature needs a PC (it hashes the APK there); skipping."
    else
        apk_path="$(on_device "pm path $WA_PKG" | sed -n 's/^package:\(.*base\.apk\)$/\1/p' | head -n 1)"
        if [ -z "$apk_path" ]; then
            log "warning: could not locate WhatsApp's base.apk; skipping signature check."
        else
            log "pulling WhatsApp's APK (this takes a minute)..."
            if adb -s "$SERIAL" pull "$apk_path" "$TMPDIR_/wa.apk" >/dev/null 2>&1; then
                if command -v apksigner >/dev/null 2>&1; then
                    WA_SIG="$(apksigner verify --print-certs "$TMPDIR_/wa.apk" 2>/dev/null \
                        | sed -n 's/.*certificate SHA-256 digest: \(.*\)$/\1/p' | head -n 1)"
                    [ -n "$WA_SIG" ] && WA_SIG_SOURCE="apksigner"
                fi
                if [ -z "$WA_SIG" ] && command -v openssl >/dev/null 2>&1 && command -v unzip >/dev/null 2>&1; then
                    WA_SIG="$(unzip -p "$TMPDIR_/wa.apk" 'META-INF/*.RSA' 2>/dev/null \
                        | openssl pkcs7 -inform DER -print_certs 2>/dev/null \
                        | openssl x509 -noout -fingerprint -sha256 2>/dev/null \
                        | sed -n 's/^.*Fingerprint=//p' | tr -d ':' | tr 'A-Z' 'a-z')"
                    [ -n "$WA_SIG" ] && WA_SIG_SOURCE="openssl (v1 signature block)"
                fi
                if [ -z "$WA_SIG" ]; then
                    WA_SIG_SOURCE="tools-unavailable (install apksigner, or openssl + unzip)"
                    log "warning: no apksigner and no usable openssl — cannot hash the certificate."
                fi
            else
                WA_SIG_SOURCE="apk-pull-failed"
                log "warning: could not pull the APK."
            fi
        fi
    fi
fi

# ---------------------------------------------------------------------------------------------
# Current state — what the ROM is doing to WhatsApp right now. This is the "before" half of the
# evidence: without it, a device report cannot tell us whether an action changed anything.

log "reading current background-restriction state..."

DOZE_WHITELISTED="unknown"
# Doze (deviceidle) arrived in API 23. Below that the service does not exist and `dumpsys
# deviceidle whitelist` answers 'Can't find service: deviceidle' — which is NOT an empty
# whitelist, it is the absence of the whole feature. Reading it as "no" would tell the engine
# WhatsApp needs a Doze exemption on a phone that has no Doze to be exempt from. So we only ask
# where the feature can exist, and we treat a service-absent answer as "could not ask" -> null.
if [ "$WA_INSTALLED" = "yes" ] && [ "${SDK:-0}" -ge 23 ] 2>/dev/null; then
    doze="$(on_device "dumpsys deviceidle whitelist")"
    case "$doze" in
        # A ROM can strip deviceidle even at API 23+; the string, not just the SDK, is the proof.
        *"Can't find service"*|*"Unknown command"*) doze="" ;;
    esac
    if [ -n "$doze" ]; then
        # The whitelist prints one 'source,package,uid' line per entry. A substring grep for
        # com.whatsapp also matches com.whatsapp.w4b — so a phone where only WhatsApp Business is
        # exempt would be reported as "com.whatsapp is fine", and the engine would skip the one
        # action that phone actually needed. Anchor on the field boundaries.
        if printf '%s\n' "$doze" | grep -qE "(^|,)${WA_PKG}(,|$)"; then
            DOZE_WHITELISTED="yes"
        else
            DOZE_WHITELISTED="no"
        fi
    fi
fi

# `cmd` does not exist before API 24, and RUN_IN_BACKGROUND only exists from API 26 (Oreo's
# background execution limits). On an older device the honest answer is "this op does not exist
# here", which is not the same as "it is denied".
appop() {
    local op="$1" out=""
    if [ "${SDK:-0}" -ge 24 ] 2>/dev/null; then
        out="$(on_device "cmd appops get $WA_PKG $op")"
    fi
    if [ -z "$out" ]; then
        out="$(on_device "appops get $WA_PKG $op")"
    fi
    case "$out" in
        *allow*) echo "allow" ;;
        *ignore*) echo "ignore" ;;
        *deny*) echo "deny" ;;
        *default*) echo "default" ;;
        # Everything else — empty, 'Unknown operation string' (the op does not exist on this
        # API), or a SecurityException (a stock shell without GET_APP_OPS_STATS cannot read it on
        # some old ROMs) — is "we could not ask", which is null. It is NOT a value the engine can
        # act on, and it must never be mistaken for "deny". Emitting a string like "unsupported"
        # here would be exactly that mistake with a friendlier face.
        *) echo "" ;;
    esac
}

OP_RUN_IN_BG=""
OP_RUN_ANY_IN_BG=""
if [ "$WA_INSTALLED" = "yes" ]; then
    OP_RUN_IN_BG="$(appop RUN_IN_BACKGROUND)"
    OP_RUN_ANY_IN_BG="$(appop RUN_ANY_IN_BACKGROUND)"
fi

# ---------------------------------------------------------------------------------------------
# Report

TIMESTAMP="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

if [ -z "$OUTPUT" ]; then
    slug="$(printf '%s-%s' "$MANUFACTURER" "$MODEL" | tr '[:upper:] ' '[:lower:]-' | tr -cd 'a-z0-9-')"
    OUTPUT="keepwa-report-${slug}-$(date -u +%Y%m%d%H%M%S).json"
fi

{
    printf '{\n'
    printf '  "schemaVersion": 1,\n'
    printf '  "collectedAt": %s,\n' "$(jstr "$TIMESTAMP")"
    printf '  "collector": { "name": "keepwa-collect", "version": %s, "mode": %s },\n' \
        "$(jstr "$VERSION")" "$(jstr "$MODE")"

    printf '  "device": {\n'
    printf '    "manufacturer": %s,\n' "$(jstr "$(printf '%s' "$MANUFACTURER" | tr '[:upper:]' '[:lower:]')")"
    printf '    "brand": %s,\n' "$(jstr_or_null "$BRAND")"
    printf '    "model": %s,\n' "$(jstr_or_null "$MODEL")"
    printf '    "device": %s,\n' "$(jstr_or_null "$DEVICE")"
    printf '    "buildFingerprint": %s\n' "$(jstr_or_null "$FINGERPRINT")"
    printf '  },\n'

    printf '  "android": {\n'
    printf '    "sdk": %s,\n' "${SDK:-null}"
    printf '    "release": %s,\n' "$(jstr_or_null "$RELEASE")"
    printf '    "securityPatch": %s,\n' "$(jstr_or_null "$PATCH")"
    printf '    "buildId": %s\n' "$(jstr_or_null "$BUILD_ID")"
    printf '  },\n'

    printf '  "rom": {\n'
    printf '    "family": %s,\n' "$(jstr_or_null "$ROM_FAMILY")"
    printf '    "props": %s\n' "$(rom_props_json)"
    printf '  },\n'

    printf '  "region": {\n'
    printf '    "guess": %s,\n' "$(jstr "$REGION_GUESS")"
    printf '    "locale": %s,\n' "$(jstr_or_null "$LOCALE")"
    printf '    "miuiRegion": %s,\n' "$(jstr_or_null "$MIUI_REGION")"
    printf '    "oppoRegionMark": %s,\n' "$(jstr_or_null "$OPPO_REGION")"
    printf '    "vivoOverseas": %s,\n' "$(jstr_or_null "$VIVO_OVERSEAS")"
    printf '    "hasPlayStore": %s\n' "$(jbool "$HAS_PLAY")"
    printf '  },\n'

    printf '  "whatsapp": {\n'
    printf '    "installed": %s,\n' "$(jbool "$WA_INSTALLED")"
    printf '    "businessInstalled": %s,\n' "$(jbool "$WAB_INSTALLED")"
    printf '    "versionName": %s,\n' "$(jstr_or_null "$WA_VERSION")"
    printf '    "versionCode": %s,\n' "$(jstr_or_null "$WA_VERSION_CODE")"
    printf '    "installer": %s,\n' "$(jstr_or_null "$WA_INSTALLER")"
    printf '    "signatureSha256": %s,\n' "$(jstr_or_null "$WA_SIG")"
    printf '    "signatureSource": %s,\n' "$(jstr "$WA_SIG_SOURCE")"
    printf '    "official": null,\n'
    printf '    "$officialComment": "Deliberately null. The baseline in devices/whatsapp-signatures.json is not populated yet (issue #9), so no client may claim this WhatsApp is official OR that it is a mod. We do not accuse a user on the strength of a number we have not verified."\n'
    printf '  },\n'

    printf '  "state": {\n'
    printf '    "dozeWhitelisted": %s,\n' "$(jbool "$DOZE_WHITELISTED")"
    printf '    "appops": {\n'
    printf '      "RUN_IN_BACKGROUND": %s,\n' "$(jstr_or_null "$OP_RUN_IN_BG")"
    printf '      "RUN_ANY_IN_BACKGROUND": %s\n' "$(jstr_or_null "$OP_RUN_ANY_IN_BG")"
    printf '    },\n'
    printf '    "autostart": null,\n'
    printf '    "$autostartComment": "No API reads the proprietary autostart toggle back. Its state is unknowable from here, which is exactly why the playbook verifies it with a screenshot and the user'"'"'s own eyes."\n'
    printf '  },\n'

    printf '  "capabilities": {\n'
    printf '    "shizukuInstalled": %s,\n' "$(jbool "$HAS_SHIZUKU")"
    printf '    "adbAvailable": %s\n' "$(jbool "$([ "$MODE" = "adb" ] && echo yes || echo no)")"
    printf '  }\n'
    printf '}\n'
} > "$OUTPUT"

# Fail loudly rather than hand someone a broken report to paste into an issue.
if command -v python3 >/dev/null 2>&1; then
    python3 -c "import json,sys; json.load(open(sys.argv[1]))" "$OUTPUT" \
        || die "the report is not valid JSON. This is a bug in keepwa-collect — please open an issue and attach $OUTPUT."
fi

log ""
log "wrote $OUTPUT"
log ""
log "  device:     $MANUFACTURER $MODEL (Android ${RELEASE:-?}, API ${SDK:-?})"
log "  ROM:        ${ROM_FAMILY:-unrecognised}  region: $REGION_GUESS"
log "  WhatsApp:   ${WA_VERSION:-not installed}"
log "  Doze:       $DOZE_WHITELISTED whitelisted   appops(RUN_ANY_IN_BACKGROUND): ${OP_RUN_ANY_IN_BG:-n/a}"
log "  Shizuku:    $HAS_SHIZUKU"
log ""
if [ -z "$ROM_FAMILY" ]; then
    log "This ROM is not one we recognise — which makes your report more useful than most."
fi
log "Next: open a device report and paste this file in."
log "  https://github.com/lizzyman04/keepwa/issues/new?template=device-report.yml"
log ""
log "Read it first. It contains no serial, no IMEI, no phone number, no account — but it is"
log "your phone, and you should be the one who decides that it is fine to publish."
