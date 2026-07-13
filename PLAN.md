# KeepWA — Implementation Plan

**Goal:** an open source tool that eliminates the recurring bans of the official WhatsApp app caused by aggressive background management on Chinese ROMs (Funtouch/OriginOS, ColorOS, MIUI/HyperOS), working from Android 6 to the latest, with or without a PC.

**Non-goal (stated in the README):** bypassing server-side firmware flagging by WhatsApp. If the ban persists after complete and verified remediation, the project informs the user honestly and points to the alternatives (Global/custom ROM).

---

## 1. Architecture principles

1. **Two clients, one brain.** Android APK + PC CLI share the same knowledge base (playbooks) and the same decision engine. No duplicated logic: the "what to do on this device" lives in versioned data, not in code.
2. **Graceful degradation in layers.** Each remediation declares its minimum requirement (none / Shizuku / ADB / optional-root). The engine applies everything the current environment allows and reports what remains pending and how to unlock it.
3. **Success is measured, not assumed.** Applying configuration is not success. Success = WhatsApp survived N hours in the background with a stable connection. The verifier is a core module, not an accessory.
4. **Playbooks are community data.** `devices/` as versioned JSON, with schema validated in CI. Each entry = (manufacturer, ROM, version range) → list of actions. The community fills in what the maintainers don't have on hand.
5. **Zero modification of WhatsApp.** No injection, no clone, no container. Only operating system configuration. This keeps the user within the ToS.

---

## 2. Component overview

```
keepwa/
├── core/                  # Kotlin Multiplatform (shared APK + CLI)
│   ├── detector/          # device/ROM fingerprinting
│   ├── engine/            # resolves playbook → action plan
│   ├── actions/           # action types and execution contracts
│   └── verifier/          # survival verification protocol
├── app-android/           # APK (Kotlin, minSdk 23)
│   ├── executor-intent/   # actions via Intent (zero privilege)
│   ├── executor-shizuku/  # privileged actions without PC (API 30+... see §5)
│   ├── guide-ui/          # illustrated step-by-step per ROM
│   └── watchdog/          # in-production verifier
├── cli-desktop/           # PC tool (Kotlin/JVM or Python)
│   ├── adb-bridge/        # detection, execution, confirmation screenshots
│   └── flows/             # assisted mode for Android 6–10
├── devices/               # knowledge base (JSON + schema)
│   ├── schema.json
│   ├── vivo/
│   ├── oppo/
│   └── xiaomi/
├── docs/
└── ci/                    # schema validation, tests, emulator matrix
```

---

## 3. Detector module (core)

Collects a **structured fingerprint** of the device. Sources, in order:

| Signal | How to obtain (APK) | How to obtain (CLI) |
|---|---|---|
| Manufacturer/model | `Build.MANUFACTURER`, `Build.MODEL`, `Build.DEVICE` | `adb shell getprop ro.product.*` |
| ROM and version | proprietary props: `ro.vivo.os.version`, `ro.vivo.os.name`, `ro.build.version.opporom`, `ro.miui.ui.version.name`, `ro.mi.os.version.name` (HyperOS) | same via getprop |
| ROM region (CN vs Global) | `ro.product.locale`, `ro.miui.region`, `ro.oppo.regionmark`, package presence (e.g., `com.android.vending` absent ⇒ strong CN indicator) | same + `pm list packages` |
| Android API | `Build.VERSION.SDK_INT` | `getprop ro.build.version.sdk` |
| WhatsApp origin | `PackageManager.getInstallerPackageName("com.whatsapp")` + signature verification (SHA-256 of the official cert hardcoded) | `pm dump com.whatsapp` |
| Current permission state | `AppOpsManager`, `PowerManager.isIgnoringBatteryOptimizations` | `cmd appops get`, `dumpsys deviceidle` |

**Output:** a serializable `DeviceProfile` object. It is the lookup key into the playbooks and the payload (anonymized, opt-in) for community telemetry.

**Critical rule:** if the WhatsApp signature does not match the official one, the flow **stops** and informs the user they are running a mod — because in that case the ban has a different cause and no background remediation will help. This prevents false negatives for the entire project.

---

## 4. Knowledge base: playbook schema

```jsonc
// devices/vivo/funtouch-3.x.json
{
  "match": {
    "manufacturer": "vivo",
    "romProp": "ro.vivo.os.version",
    "romRange": [">=3.0", "<4.0"],
    "sdkRange": [24, 28]
  },
  "actions": [
    {
      "id": "battery-whitelist",
      "tier": "intent",                       // intent | shizuku | adb | manual
      "type": "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
      "verify": "powermanager.isIgnoring"
    },
    {
      "id": "vivo-autostart",
      "tier": "manual-assisted",
      "intent": {
        "component": "com.vivo.permissionmanager/.activity.BgStartUpManagerActivity",
        "fallbackComponents": ["com.iqoo.secure/.ui.phoneoptimize.AddWhiteListActivity"]
      },
      "guide": "guides/vivo/funtouch3/autostart/",   // screenshots per language
      "verify": "user-confirm"                        // no verification API
    },
    {
      "id": "appops-background",
      "tier": "shizuku|adb",
      "commands": [
        "cmd appops set com.whatsapp RUN_IN_BACKGROUND allow",
        "cmd appops set com.whatsapp RUN_ANY_IN_BACKGROUND allow",
        "dumpsys deviceidle whitelist +com.whatsapp"
      ],
      "verify": "appops.query"
    },
    {
      "id": "vivo-highbg-limit",
      "tier": "adb",
      "commands": ["settings put system vivo_high_power_bg_limit 0"],
      "risk": "medium",                     // requires explicit confirmation
      "verify": "settings.query"
    }
  ]
}
```

Design points:

- **`tier` with alternatives** (`"shizuku|adb"`): the engine picks the best executor available in the current environment.
- **`fallbackComponents`**: proprietary ComponentNames change between ROM versions; they are tried in order, catching `ActivityNotFoundException`.
- **`verify` per action**: each action knows how to confirm its own effect. Actions without a verification API use `user-confirm` with a reference screenshot.
- **`risk`**: actions touching system `settings` require explicit consent and are reversible (the engine records the previous value before changing it — a persisted `undo log`).
- **Schema validated in CI** (`schema.json` + tests): a community PR that breaks the format doesn't get merged.

---

## 5. Android executor (APK)

### 5.1 Capability matrix by version

| Android | Intents | Shizuku without PC | Shizuku w/ PC once per boot | ADB via PC |
|---|---|---|---|---|
| 6–10 (X9 included) | ✅ | ❌ | ✅ (API 23+) | ✅ |
| 11+ | ✅ | ✅ (Wireless Debugging) | ✅ | ✅ |

Important correction imposed by the X9 observation: on Android 6–10 Shizuku **works**, but starting it requires one ADB command per boot. So for those devices the right design is: **PC once → Shizuku active → everything else happens on the phone**. And since `appops`/`deviceidle` changes **persist across reboots**, in practice the PC is needed **once in the device's lifetime**, not once per boot — Shizuku would only be re-required to *reapply* or *audit*. The APK must make this clear so users are not scared away.

### 5.2 Executors

1. **IntentExecutor** (minSdk 23, zero privilege)
   - `ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS`
   - Opening proprietary screens (Vivo/Oppo/Xiaomi autostart) via ComponentName with a fallback chain — use/contribute to the **AutoStarter** library as the initial source of the map
   - `ACTION_APPLICATION_DETAILS_SETTINGS` as the universal last resort
2. **ShizukuExecutor** — runs the playbook `commands` via `Shizuku.newProcess`. Detects Shizuku presence/permission and orchestrates onboarding (deep link to installation and pairing).
3. **GuideUI** — for every `manual-assisted` action: real screenshots per (ROM, version, language pt/en), an "open screen now" button, confirmation checkbox. Images live in `guides/` in the repo, shipped bundled + updatable via releases.

### 5.3 Watchdog (in-production verifier)

The heart of the project's credibility:

- `WorkManager` schedules checks: is the WhatsApp process alive? (`ActivityManager.getRunningAppProcesses` is limited on newer APIs — use `UsageStatsManager` with usage-access permission, which the guide requests)
- Connection proxy metric: measuring notification delivery delay is impossible without access to the app; so the honest metric is **process survival + absence of a new user-reported ban** at a 24h/72h/7d check-in
- The watchdog result feeds the final report: `REMEDIATED`, `PARTIAL (pending actions: …)` or `NOT RESOLVED — likely firmware flag; see docs/rom-alternatives.md`

### 5.4 Reapplication after updates

Chinese ROMs sometimes reset appops/autostart on OTA. The APK registers `MY_PACKAGE_REPLACED`/boot receivers and, upon detecting a change in `ro.build.fingerprint`, triggers a re-audit and notifies: "Your system updated — verify WhatsApp settings (2 min)".

---

## 6. Desktop CLI

For Android 6–10 and for those who prefer a PC. Requirements: run on Windows/Linux/macOS without complex installation (ship a binary with ADB bundled — like scrcpy does).

Flow:

1. Detects the device (`adb devices`), collects the fingerprint, resolves the playbook (same `core/`)
2. Applies all `tier: adb` and `shizuku|adb` actions
3. For manual actions: opens the screen on the phone via `adb shell am start` and shows the reference screenshot **on the PC**, asking for confirmation
4. Offers to install/activate Shizuku for the device's future autonomy
5. Generates a `.json` + human-readable report, and a QR code the APK reads to import the state (so the phone's watchdog continues the follow-up)

---

## 7. Security and trust

- **Signing and reproducibility:** reproducible builds, signed APK, published on GitHub Releases + F-Droid (critical: an audience without the Play Store on CN ROMs!). F-Droid also solves distribution for those without Google.
- **Official WhatsApp verification** (§3) before any action.
- **Undo log:** every write to `settings` is recorded with the previous value; the `keepwa revert` command restores it.
- **No mandatory network:** the app works 100% offline; playbook telemetry is opt-in, anonymized (fingerprint without identifiers), and goes to structured GitHub issues instead of a dedicated server (less infra, more transparency).
- **No abusive accessibility:** do not use AccessibilityService to "click by itself" through proprietary screens. Besides being fragile, that's the kind of behavior app stores flag as malware. Assisted guide > opaque automation.

---

## 8. Testing and CI

1. **Unit:** playbook resolution engine (fingerprint → plan) with fixtures from dozens of real devices collected from the community.
2. **Schema:** validation of all JSON in `devices/` + guide linting (does the referenced screenshot exist?).
3. **Instrumented:** AOSP emulators for APIs 23–35 for the generic path (standard Intents, appops via Shizuku on API 30+).
4. **Community physical matrix:** proprietary ROMs cannot be emulated. Create a "device report" issue template with a collection script (`keepwa collect`) that generates the fingerprint + result, and an auto-generated `TESTED_DEVICES.md`. This is how dontkillmyapp maintains their base — copy that model shamelessly.
5. **Optional farm:** Firebase Test Lab / BrowserStack have some real Oppo/Vivo/Xiaomi devices for release smoke tests.

---

## 9. Roadmap by phases

**Phase 0 — Proof of cause (1–2 weeks).** Before writing the product: take 2–3 affected devices, apply the actions manually via ADB, run for 7 days and measure whether the ban goes away. If the resolution rate is low, the problem is mostly server-side and the project scope changes (it becomes a diagnostic tool + ROM guide). **Do not skip this phase.**

**Phase 1 — CLI MVP (2–3 weeks).** `core/` + CLI with playbooks for Vivo Funtouch 3–13, ColorOS 7–14, MIUI 12–HyperOS. Covers the X9 as well.

**Phase 2 — APK (4–6 weeks).** IntentExecutor + GuideUI + Watchdog. F-Droid publication.

**Phase 3 — Shizuku (2 weeks).** Full autonomy on Android 11+; assisted onboarding.

**Phase 4 — Community (ongoing).** Device report template, translation (pt/en/zh/id/hi — the markets where these devices dominate), playbook contribution documentation.

---

## 10. Risks and honest mitigation

| Risk | Probability | Mitigation |
|---|---|---|
| Ban is a server-side firmware flag | Medium | Phase 0 measures this before investing; alternative-ROM docs as the exit path |
| ROM changes ComponentNames in an OTA | High | fallbackComponents + post-update re-audit + community |
| Shizuku onboarding scares non-technical users | High | Illustrated guide; CLI as an alternative; Intents cover the basics with nothing required |
| WhatsApp changes its anti-abuse heuristics | Unknown | Watchdog + check-ins detect field regressions quickly |
| appops reset by the ROM's "optimizer" | Medium | Watchdog audits periodically and reapplies (with Shizuku) or alerts |

---

## 11. Open decisions (for the repo's initial issues)

1. Kotlin Multiplatform for `core/` vs. a Kotlin/JVM core + a simple port — KMP is elegant but raises the contribution barrier; evaluate.
2. Final name and license — I suggest **GPLv3** (ensures commercial forks give playbooks back) or **Apache-2.0** (easier adoption). Playbooks/guides as **CC-BY-SA**.
3. CLI distribution: Kotlin/JVM binary (heavy) vs. Python + adb (light, but runtime dependency) vs. Go (ideal single binary, but breaks code sharing with the core). My leaning: **Go for the CLI** consuming the same JSONs from `devices/` — the "shared brain" is the data, not the code.
