# `keepwa collect` — fingerprinting a device

The fingerprint is the lookup key into the playbooks, and it is what a device report is made of.
Everything KeepWA knows about a ROM, it learned from one of these.

```bash
./tools/keepwa-collect.sh                  # from a PC, phone on USB, debugging enabled
./tools/keepwa-collect.sh --local          # on the phone itself (Termux, or inside `adb shell`)
./tools/keepwa-collect.sh -s SERIAL        # pick a device when several are connected
./tools/keepwa-collect.sh -o report.json   # choose the output path
./tools/keepwa-collect.sh --verify-signature
```

It writes `keepwa-report-<device>-<timestamp>.json` and prints a summary. Then open a
[device report](https://github.com/lizzyman04/keepwa/issues/new?template=device-report.yml) and
paste the file in.

## What it collects

| | |
|---|---|
| Device | manufacturer, brand, model, device, `ro.build.fingerprint` |
| Android | SDK level, release, security patch, build id |
| ROM | family (Funtouch / ColorOS / MIUI / HyperOS / …) and **every** proprietary ROM property it finds |
| Region | locale, `ro.miui.region`, `ro.oppo.regionmark`, `ro.vivo.product.overseas`, whether the Play Store is installed |
| WhatsApp | installed?, version, version code, installer, signing certificate (see below) |
| State | Doze whitelist membership, `RUN_IN_BACKGROUND` / `RUN_ANY_IN_BACKGROUND` appops |
| Capabilities | is Shizuku installed? |

## What it does not collect

No serial number. No IMEI. No phone number. No account identifier. No SIM or carrier data.

That is by construction, not by promise — read the script, it is 300 lines of shell. And read
your own report before you paste it anywhere. It is your phone.

## Three things the report is careful about

**`null` means "we could not ask", not "no".** On a vivo X9 (API 23), `RUN_IN_BACKGROUND` does
not exist — Oreo invented it three years later. The report says `null`, not `"deny"`. A report
that flattens those two into each other sends a maintainer hunting for a permission that was
never there.

The first real device the collector ever ran on — a vivo X7Plus on Android 5.1.1 (API 22) — made
the point sharper than any fake had. It is *below Doze*: `dumpsys deviceidle` answers `Can't find
service: deviceidle`. An early build read that non-empty error as "the whitelist, and WhatsApp is
not on it" and reported `dozeWhitelisted: false` — which would have told the engine to grant a
Doze exemption on a phone that has no Doze. The honest answer is `null`: there was nothing to ask.
The device caught the bug the same day it was connected, which is exactly what
[`docs/rom-alternatives.md`](rom-alternatives.md) and every note in here mean by "the first real
report is worth more than the entire test suite".

**`official` is always `null`, for now.** The signing certificate baseline in
[`devices/whatsapp-signatures.json`](../devices/whatsapp-signatures.json) is deliberately empty
until it is derived from a first-party APK (issue #9). Until then, no client may claim your
WhatsApp is official — and, much more importantly, none may claim it is a mod. Telling a
legitimate user they are running a mod is the one mistake here that costs their trust for good.

`--verify-signature` pulls the APK and hashes its certificate with `apksigner` (or `openssl`),
and reports the digest. It reports it. It does not judge it. It cannot, yet.

**`autostart` is `null` and always will be.** No Android API reads a proprietary autostart toggle
back. That is not a gap in the collector — it is the reason those actions are verified with a
screenshot and the user's own eyes instead.

## Is it tested, if nobody here owns a vivo X9?

Yes, as far as it honestly can be. `ci/fakedevice/` stubs `getprop`, `pm`, `dumpsys` and `cmd`
onto `PATH`, so the collector can be run against three simulated devices — a vivo X7Plus on API
22, a vivo X9 on API 23, and a HyperOS device on API 34 — and `ci/test_collect.py` checks it
reports all three correctly. The two vivo stubs have **no `cmd` binary at all** — because those
devices do not have one — so a collector that reaches for `cmd` fails CI instead of failing on a
stranger's phone.

The API-22 stub is not hypothetical: it is a faithful copy of a real vivo X7Plus (public ROM and
model properties only — the collector strips serial, IMEI and account, so there is nothing else in
it), built the day that device found two bugs no fake had. That is what having run it on the real
thing buys, and it is why the first real device report is worth more than the entire test suite.
