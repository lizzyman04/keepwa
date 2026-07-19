# Phase 0 — vivo X7Plus recurrent-ban diagnosis (X7Plus vs X9)

**Status:** diagnosis complete for the two-device comparison. No playbook or remediation written.
This document finds the cause; it does not assume it. The X9 diff **refuted the leading
hypothesis** — recorded honestly below.

**The puzzle (from the device owner):** two vivo phones, both Funtouch, both with the same
aggressive background killer. On the **vivo X9**, official WhatsApp runs fine and is never banned.
On this **vivo X7Plus**, the same official app gets banned recurrently. Background management
*alone* cannot be the cause — or the X9 would be banned too. Something is specific to the X7Plus.

> **Privacy note.** Phase-0 working document, may be committed to a public repo. Same rule as a
> device report: **no IMEI, no phone number, no account, no raw serial.** Device-scoped identifiers
> (`android_id`, `ro.serialno`) are referenced by *shape* only, marked **REDACT**.

Devices, both probed by `adb` over USB, shell uid 2000 (no root):

| | X7Plus (banned) | X9 (healthy) |
|---|---|---|
| Model / device | vivo X7Plus / PD1603 | vivo X9 / PD1616 |
| OS / API | **Android 5.1.1 / API 22** | **Android 8.1.0 / API 27** |
| Funtouch | 2.5.1 | 4.0 |
| SIM(s) | Movitel MZ only | Vodacom + Movitel MZ (dual) |

---

## Gate 1 — is the WhatsApp build official? **YES, on BOTH — and byte-identical.**

The first gate in `PLAN.md` §3. The collector had it as `null`. Resolved on hardware, and the diff
makes it airtight: **both phones run the exact same official WhatsApp binary** — same signing
certificate to the byte. The one that gets banned and the one that never does are the *same app*.
The mod hypothesis is **dead**, and not on the strength of one reading — on two devices agreeing.

| Signal | X7Plus | X9 |
|---|---|---|
| Cert subject | `CN=Brian Acton, O=WhatsApp Inc.` | **identical** |
| Cert SHA-256 | `39:87:D0:43:D1:0A:EF:AF:5A:87:10:B3:67:14:18:FE:57:E0:E1:9B:65:3C:9D:F8:25:58:FE:B5:FF:CE:5D:44` | **identical** |
| Cert SHA-1 | `38:A0:F7:D5:…:DB:D7:99` (canonical official) | (same cert) |
| versionName / code | 2.26.27.85 / 262708500 | 2.26.27.85 / 262708500 |

Extraction (reproducible on either device): `adb pull …/base.apk` → `keytool -printcert -jarfile`,
cross-checked with `unzip -p 'META-INF/BNDLTOOL.DSA' | openssl pkcs7 … | openssl x509 -sha256`.

> **Byproduct for issue #9:** the same SHA-256 now appears on two independent first-party
> Play/Store-delivered APKs. Stronger candidate baseline for `devices/whatsapp-signatures.json`
> — still **not** written here (diagnosis task, not a data change).

---

## What the X9 diff CONFIRMED, and what it REFUTED

The X9 was connected specifically to test the two X7Plus-distinctive findings. Result: one held,
one collapsed.

**(a) WhatsApp install type — CONFIRMED distinctive.**
- X7Plus: `flags=[ SYSTEM … UPDATED_SYSTEM_APP … PRIVILEGED ]`, hidden copy at
  `/system/priv-app/WhatsApp` — an **OEM privileged system preload**, Play-updated.
- X9: `codePath=/data/app/com.whatsapp-UTGaBIzR8…==`, `flags=[ HAS_CODE ALLOW_CLEAR_USER_DATA
  ALLOW_BACKUP KILL_AFTER_RESTORE RESTORE_ANY_VERSION ]` — **no** `SYSTEM`/`PRIVILEGED`, a normal
  `/data` user install (installer `com.bbk.appstore`, vivo's store).

  So the privileged-preload trait is genuinely X7Plus-only. Whether it is *causal* is a separate,
  weaker question (see H2).

**(b) Engineering vs retail firmware — REFUTED.**
This was the leading hypothesis (old H1). It is **wrong**. The X9 is *also* an engineering build:

| | X7Plus | X9 |
|---|---|---|
| `ro.build.type` | user | user |
| `ro.build.tags` | release-keys | release-keys |
| `ro.build.version.incremental` | **eng.compiler.**20161007.105928 | **eng.compil.**20181022.152934 |
| `ro.build.fingerprint` | …/compiler10071102:user/release-keys | …/compil10221529:user/release-keys |

Both are generic, engineering-stamped, non-retail images. A healthy phone that is never banned runs
on the same *kind* of firmware as the banned one. **"Engineering / re-packed firmware" does not
explain the ban** and is removed as a differentiator. The privileged WhatsApp preload on the X7Plus
is real, but its *firmware being engineering* is not special — both are.

**What the diff surfaced instead:** the biggest clean difference between the two phones is the
**OS version** — API **22** (Lollipop) vs API **27** (Oreo), a five-level gap across the modern
integrity/attestation line. That, not the firmware provenance, is the axis to pursue.

---

## Full adb-observable comparison

| Field | X7Plus (banned) | X9 (healthy) | Distinctive? |
|---|---|---|---|
| WhatsApp cert SHA-256 | `39:87:D0:43…CE:5D:44` (official) | **identical** | **No — same binary** |
| WhatsApp versionName / code | 2.26.27.85 / 262708500 | 2.26.27.85 / 262708500 | No |
| **WhatsApp install type** | **SYSTEM / PRIVILEGED preload** (`/system/priv-app`) | normal `/data` user install | **Yes** |
| Installer | com.android.vending (Play) | com.bbk.appstore (vivo store) | minor |
| **OS / API** | **5.1.1 / 22** | **8.1.0 / 27** | **Yes — 5-level gap** |
| Funtouch version | 2.5.1 | 4.0 | Yes (tracks OS) |
| Firmware stamp | eng.compiler… | eng.compil… | **No — both engineering** |
| SIM operator(s) | Movitel MZ (64303) | Vodacom (64304) + Movitel (64303) | **Yes — possible number diff** |
| Users / clones | single `0:Owner` | single `0:Owner` | No |
| Root / Xposed / Magisk | none | none | No |
| SELinux / ro.secure / ro.debuggable | Enforcing / 1 / 0 | Enforcing / 1 / 0 | No |
| Clock vs host / auto-time | exact / on | exact / on | No |
| VPN / proxy / private DNS | none | none | No |
| Timezone | Africa/Maputo | Africa/Maputo | No |
| `android_id` shape | REDACT (16 hex, random-looking) | REDACT (16 hex, random-looking) | No shared constant |
| `ro.serialno` shape | REDACT (unique, not placeholder) | REDACT (unique, not placeholder) | No |
| Doze whitelist (WhatsApp) | n/a — **no Doze on API 22** | **not whitelisted** (yet fine) | see H5 |
| bg appops readable via shell | no (perm denied; op absent <26) | no (empty via shell) | No |

Two device-side differences survive the diff — **OS version** and **install type** — plus one
account-side unknown: **which number** (X9 is dual-SIM; the X7Plus account may be on a different
number entirely).

> Note for the test fixtures: the *physical* X9 is Funtouch 4.0 / API 27. The synthetic
> `ci/fakedevice/vivo-x9-funtouch3` (API 23) is a different, hypothetical case and is not this
> device — no fixture change is implied by this diagnosis.

---

## What adb CANNOT see (unchanged, stated honestly)

- **WhatsApp's appops** — `SecurityException: uid 2000 does not have GET_APP_OPS_STATS` on the
  X7Plus (API 22); empty via shell on the X9. Not readable without elevation.
- **Funtouch autostart / iManager whitelist** — private to `com.iqoo.secure` / `com.vivo.abe`, no
  root, not adb-readable on either phone. Needs a screenshot.
- **Play Protect / device certification** — not in any adb property here. Needs the Play Store
  certification screen.
- **The phone number(s) and their history** — not exposed to adb; account-side by nature. The X9's
  dual-SIM makes "which number is WhatsApp actually on?" impossible to answer from the device.
- **The in-app ban reason** — in `/data/data/com.whatsapp`, unreadable on a release build.

---

## Hypotheses, RE-RANKED after the diff

### H1 (new top) — OS-version integrity floor: API 22 cannot attest, API 27 can *(evidence-backed, but not OS-config-remediable)*
The cleanest surviving device difference. Android 5.1.1 (API 22, 2015) is below the level modern
**Play Integrity / device attestation** works at, and at/under WhatsApp's effective support floor;
Android 8.1 (API 27) passes. WhatsApp anti-abuse can weight an old, un-attestable device. Compounding
it: on API 22 the *only* OS background lever (Doze whitelist) **does not exist**, so a WhatsApp that
Funtouch kills has zero OS-level cushioning; on API 27 the X9 survives even **un-whitelisted** because
Oreo + modern FCM/Doze delivery is far gentler than Funtouch-2.5-on-Lollipop.
- **Confirm:** Play Protect certification screen — expect X7Plus **uncertified**, X9 **certified**.
- **Sober caveat:** if this is the cause, it is **not fixable by OS configuration** — you cannot
  upgrade the X7Plus past Android 5.1.1. The honest output would be a diagnostic + a pointer to
  `docs/rom-alternatives.md`, **not** a remediation playbook. That is itself a Phase-0 result worth
  having before writing engine code.

### H2 — X7Plus-only privileged `/system` WhatsApp preload *(confirmed-distinctive, causality unproven)*
Real structural difference (confirmed by the diff). But a privileged preload does not have an obvious
mechanism to trigger WhatsApp's *account* anti-abuse, so confidence it is causal is **low**.
- **Confirm:** would need a third device (privileged preload on a *modern* OS, or a normal install on
  API 22) to separate this axis from H1. None on hand.
- **Kill:** effectively killed if H3 (number) or H1 (OS) fully explains the pattern.

### H3 — the number/account, not the device *(the critical unknown — needs the owner)*
The X7Plus is **Movitel-only**; the X9 carries **Vodacom + Movitel**. If the two phones' WhatsApp
accounts are on **different numbers**, or the X7Plus number is a distrusted/recycled Movitel range,
or it is re-registered after every ban, the cause is account-side and no OS change will fix it.
- **Confirm (ask the owner — adb cannot):**
  1. Is the X7Plus WhatsApp on the **same** number as the X9, or a **different** SIM?
  2. On the X9, is WhatsApp registered on the **Vodacom** or the **Movitel** number?
  3. How often is the X7Plus number re-registered after a ban? Bought recently / second-hand?
- **Kill:** if the *same* number is banned on the X7Plus and fine on the X9 → cause is the device
  (promotes H1), not the number.

### H4 — engineering / uncertified firmware *(REFUTED as a differentiator)*
Both phones run engineering-stamped generic images; only one is banned. Removed. (Uncertified-ness
may still contribute via H1's OS-version axis, but not as "engineering vs retail".)

### H5 — background-kill *configuration* differential *(weakened by the diff; screenshot-only)*
The healthy X9 does **not** have WhatsApp Doze-whitelisted and is fine anyway — so on this pair, a
missing background exemption is *not* sufficient to cause bans. Weakens the pure-background thesis and
shifts weight to H1/H3. A configuration gap (autostart OFF on X7Plus vs ON on X9) could still
contribute via connection instability, but it is no longer the front-runner.
- **Confirm:** iManager *Autostart* + *High background power* screenshots on both phones.

---

## Bottom line and next steps

The diff earned its keep: it **killed the mod hypothesis** (same official binary, two devices) and
**refuted the engineering-firmware hypothesis** (both are engineering builds). What remains is a
two-way split that Phase 0 must resolve before any code is written:

- **If H3 (number) is the cause** — likely if the X7Plus is on a different / distrusted Movitel number
  — then this is **account-side and not OS-remediable**. KeepWA's honest role becomes diagnosis + ROM
  guidance, not a fix.
- **If H1 (OS-version integrity) is the cause** — likely if the *same* number is banned on the X7Plus
  and fine on the X9 — then it is **device-side but still not OS-config-remediable**: Android 5.1.1
  cannot be attested or upgraded in place.

Either way, the current evidence points *away* from "a background-management config the engine can
flip." That is the single most important thing to establish before Phase 0 greenlights building the
app, and it is exactly what `PLAN.md` §11 / issue #8 asks Phase 0 to decide.

**Next:**
1. **Ask the owner the H3 questions above.** This can settle the whole thing independent of hardware.
2. **Guided screenshots on both phones:** Play Protect certification (H1) and iManager autostart /
   high-background (H5) — the states adb cannot reach.
3. Only after 1–2: decide whether the X7Plus ban is remediable at all, or whether the honest answer
   is `docs/rom-alternatives.md`.
