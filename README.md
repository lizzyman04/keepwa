# KeepWA

Stop Chinese-ROM background management from getting the official WhatsApp app banned.

Aggressive background killers on Funtouch/OriginOS (vivo), ColorOS (OPPO/realme) and
MIUI/HyperOS (Xiaomi) suspend WhatsApp's process and network stack. WhatsApp's anti-abuse
heuristics can read the resulting behaviour as abuse and ban the account. KeepWA fixes the
*operating system* configuration that causes it — on Android 6 through the latest release,
with or without a PC.

## What KeepWA does

1. **Fingerprints** the device (manufacturer, ROM family + version, region, Android API,
   WhatsApp origin, current permission state).
2. **Resolves a playbook** — versioned JSON in [`devices/`](devices/) that maps
   *(manufacturer, ROM, version range)* to a list of remediation actions.
3. **Applies** every action the current environment allows (Intent → Shizuku → ADB → guided
   manual), and reports what is still pending and how to unlock it.
4. **Verifies** — and this is the part that matters. Applying configuration is not success.
   Success is *WhatsApp survived N hours in the background*, measured by the watchdog.

## What KeepWA is not

- It does **not** modify, patch, clone, containerize or inject anything into WhatsApp. Only
  OS configuration. You stay inside WhatsApp's Terms of Service.
- It does **not** claim to bypass server-side firmware flagging. If your ban survives complete
  and verified remediation, KeepWA will tell you so honestly and point you at
  `docs/rom-alternatives.md` rather than sell you a false fix.

## Status

Early. Phase 0 (proof of cause) is not finished — see the open issues. What exists today:

| Piece | State |
|---|---|
| `devices/schema.json` — playbook contract | 🔍 in review (#2) |
| `devices/vivo/funtouch-3.x.json` — first playbook | 🔍 in review (#2) |
| `tools/keepwa-collect.sh` — fingerprint collection (`keepwa collect`) | 🔍 in review (#3) |
| CI: schema + guide + semantic validation | 🔍 in review (#2) |
| `core/` engine, Android APK, desktop CLI | ⛔ not started — blocked on Phase 0 (#8) and the open decisions (#5, #6, #7) |

This table says what is *merged*, not what is planned. If a row is not ✅, the thing is not there.

## Contributing a device

You do not need to write code. Once the collector lands (#3), you run it and open a device report:

```bash
# from a PC, phone connected with USB debugging on
./tools/keepwa-collect.sh

# or directly on the device (Termux / adb shell)
./keepwa-collect.sh --local
```

It writes an anonymized JSON fingerprint. Paste it into a
[device report issue](.github/ISSUE_TEMPLATE/device-report.yml). That is how the playbook base
grows — the same model [dontkillmyapp](https://dontkillmyapp.com) uses.

See [`PLAN.md`](PLAN.md) for the full design, [`CLAUDE.md`](CLAUDE.md) for the conventions any
contributor (human or agent) is expected to follow, and [`docs/DECISIONS.md`](docs/DECISIONS.md)
for the decisions still on the table.
