# KeepWA

**Find out why your official WhatsApp keeps getting banned — and whether it can actually be fixed.**

KeepWA is **diagnostic-first**. Before it changes anything, it works out *why* your account is being
banned, and tells you honestly whether that cause is something OS configuration can fix. Only for one
specific, fixable cause — a Chinese-ROM background killer suspending an app the OS would otherwise let
run — does it then offer remediation, and even then success is measured by whether WhatsApp actually
survives, not by whether the commands ran.

This order matters. Phase 0 found a real device (a vivo X7Plus on Android 5.1.1) whose recurrent bans
were **not** the background-kill case at all — the device was being classified as untrusted because of
its old-Android integrity floor, which no setting can fix. A tool that had jumped straight to
"applying a playbook" would have reported a confident green checkmark and fixed nothing. Diagnosis
first is how KeepWA avoids being one more of those. See
[`docs/phase0/x7plus-diagnosis.md`](docs/phase0/x7plus-diagnosis.md).

## What KeepWA does

1. **Fingerprints** the device (manufacturer, ROM family + version, region, Android API,
   WhatsApp origin, current permission state).
2. **Diagnoses the cause.** Is WhatsApp a mod? A clone? Is the device classified untrusted (old-OS
   integrity floor)? Or is it the genuine background-kill case? It tells you which — and, critically,
   **whether it is fixable at all**. Some causes (untrusted-device classification, server-side
   flagging) are not OS-config-remediable, and KeepWA says so instead of selling a fix.
3. **Only for the background-kill case: resolves a playbook** — versioned JSON in
   [`devices/`](devices/) mapping *(manufacturer, ROM, version range)* to remediation actions — and
   **applies** every action the current environment allows (Intent → Shizuku → ADB → guided manual),
   reporting what is still pending and how to unlock it.
4. **Verifies** — the part that matters. Applying configuration is not success. Success is *WhatsApp
   survived N hours in the background*, measured by the watchdog. If it did not, KeepWA points you at
   [`docs/rom-alternatives.md`](docs/rom-alternatives.md) rather than claim a win it did not earn.

## What KeepWA is not

- It does **not** modify, patch, clone, containerize or inject anything into WhatsApp. Only
  OS configuration. You stay inside WhatsApp's Terms of Service.
- It does **not** claim to bypass server-side firmware flagging. If your ban survives complete
  and verified remediation, KeepWA will tell you so honestly and point you at
  `docs/rom-alternatives.md` rather than sell you a false fix.

## Status

Early. Phase 0 (proof of cause) has its **first hardware result**, and it is a cautionary one: the
device we could test turned out to be a *non*-background-kill case (see the diagnostic-first note
above). The background-kill case KeepWA targets is still real but **unproven** — it needs a clean
test device (a modern, attestable phone on an aggressive ROM) to validate against. What exists today:

| Piece | State |
|---|---|
| `docs/phase0/x7plus-diagnosis.md` — first hardware diagnosis (X7Plus vs X9) | ✅ cause identified, not remediable for that device class (#8) |
| `tools/keepwa-collect.sh` — fingerprint collection (`keepwa collect`) | ✅ ([docs](docs/collect.md)) |
| `devices/schema.json` — playbook contract | ✅ |
| `devices/vivo/funtouch-3.x.json` — first playbook | ✅ (unverified on hardware — needs a clean test device) |
| CI: schema + guide + semantic validation | ✅ |
| Diagnosis engine, `core/` remediation engine, Android APK, desktop CLI | ⛔ not started — the diagnosis layer is now the priority; remediation stays blocked on a clean-device validation and the open decisions (#5, #6, #7) |

This table says what is *merged*, not what is planned. If a row is not ✅, the thing is not there.

## Contributing a device

You do not need to write code. Run the collector and open a device report:

```bash
# from a PC, phone connected with USB debugging on
./tools/keepwa-collect.sh

# or directly on the device (Termux / adb shell)
./tools/keepwa-collect.sh --local
```

It writes an anonymized JSON fingerprint. Paste it into a
[device report issue](.github/ISSUE_TEMPLATE/device-report.yml). That is how the playbook base
grows — the same model [dontkillmyapp](https://dontkillmyapp.com) uses.

See [`PLAN.md`](PLAN.md) for the full design, [`CLAUDE.md`](CLAUDE.md) for the conventions any
contributor (human or agent) is expected to follow, and [`docs/DECISIONS.md`](docs/DECISIONS.md)
for the decisions still on the table.
