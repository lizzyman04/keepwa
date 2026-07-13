# app-android/ — the APK (minSdk 23)

Distributed via GitHub Releases and **F-Droid** — the target audience runs CN ROMs without the
Play Store, so Play-only distribution would miss the people who need this most.

| Module | Responsibility |
|---|---|
| `executor-intent/` | Zero-privilege tier. `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`, proprietary autostart screens opened by `ComponentName` with a fallback chain, `ACTION_APPLICATION_DETAILS_SETTINGS` as the universal last resort. |
| `executor-shizuku/` | Runs a playbook's `commands` through `Shizuku.newProcess`. Handles presence/permission detection and onboarding. |
| `guide-ui/` | Every `manual-assisted` action: real screenshots per (ROM, version, language), an "open the screen now" button, an explicit confirmation checkbox. Content comes from `guides/`. |
| `watchdog/` | The in-production verifier. `WorkManager` + `UsageStatsManager` process-survival checks, 24h/72h/7d check-ins, re-audit on `MY_PACKAGE_REPLACED` and on `ro.build.fingerprint` change (OTAs reset appops on these ROMs). |

## Two rules that are not negotiable

1. **No AccessibilityService automation.** We do not click through proprietary settings screens
   on the user's behalf. It is fragile, it breaks on every OTA, and it is exactly the signature
   app stores flag as malware. An honest guided screenshot beats opaque automation.
2. **Verify the WhatsApp signature before acting.** If the installed `com.whatsapp` is not the
   official build, stop and tell the user — their ban has a different cause and no background
   remediation will help. See `devices/whatsapp-signatures.json`.

## Android 6–10 is not a dead end

Shizuku works there; it just needs one ADB command to start. And because `appops` /
`deviceidle` changes **persist across reboots**, the PC is needed *once in the device's
lifetime*, not once per boot — Shizuku is only re-required to reapply or re-audit. The
onboarding copy must say this plainly, or we scare away the exact users we built this for.
