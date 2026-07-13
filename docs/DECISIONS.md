# Open decisions

`PLAN.md` §11 left three decisions open. Each is written up here with a recommendation and the
reasoning, so they can be closed with an argument rather than a preference. Two more surfaced
while building the knowledge base; they are at the bottom.

Nothing in `core/`, `app-android/` or `cli-desktop/` should be written until #5 and #7 are closed.
That is not process for its own sake — those two decide what language the code is in.

---

## 1. `core/`: Kotlin Multiplatform, or a shared data contract? (#5)

> *KMP is elegant but raises the contribution barrier; evaluate.* — PLAN §11.1

### Recommendation: neither. The question dissolves.

The plan already answers it, one section later: **"the shared brain is the data, not the code."**
Take that seriously and KMP stops being interesting.

`core/engine` is a pure function — `(DeviceProfile, playbooks) → ActionPlan`. Matching, ordering,
tier selection. A few hundred lines. Sharing *that* through KMP costs a multiplatform Gradle
build and a real contribution barrier for exactly the people this project needs most: the Android
developer who owns an affected vivo, not the build engineer who owns a MacBook. Writing it twice
costs a few hundred lines.

**The contract between implementations is therefore:**

1. `devices/schema.json` — the data format, validated in CI.
2. A **conformance fixture suite**: `core/fixtures/<case>/{profile.json, expected-plan.json}`.
   Every implementation must reproduce every expected plan exactly. A fixture two implementations
   disagree on is a bug in one of them, and CI says which.

That buys the thing KMP was going to buy — no behavioural drift between the APK and the CLI — and
adds something KMP would not: an executable specification of the engine, which a third
implementation could be written against by someone who has never met us.

| | Fixture conformance (recommended) | KMP |
|---|---|---|
| Behavioural drift | Caught by CI on every PR | Impossible by construction |
| Contribution barrier | Low — Kotlin devs write Kotlin, Go devs write Go | High — everyone learns the KMP build |
| Engine changes | Written twice | Written once |
| Toolchain | Gradle + Go, both boring | Gradle multiplatform, less boring |

**The cost is real:** engine changes get written twice. Acceptable while the engine is small and
the *data* is where the churn actually is — and the data is shared either way.

**Reconsider if** the engine passes roughly 1.5k lines, or starts carrying real algorithmic weight
(ROM version-range comparison getting genuinely hairy is the likely candidate). At that point KMP
earns its keep, and the fixture suite is what makes the migration safe.

---

## 2. Name and license (#6)

> *GPLv3 (ensures commercial forks give playbooks back) or Apache-2.0 (easier adoption).* — PLAN §11.2

### Recommendation

- **Code** (`core/`, `app-android/`, `cli-desktop/`, `ci/`, `tools/`) — **GPL-3.0-only**
- **Data** (`devices/`, `guides/`, `docs/`) — **CC-BY-SA-4.0**

### One correction to the plan's reasoning first

§11.2 says GPLv3 "ensures commercial forks give playbooks back". **It does not** — and this matters,
because it was the entire premise of the question.

Playbooks are *data*, not a derivative work of the code. A closed-source fork could ship our
playbooks alongside GPL code without contributing a single new one back: GPL's copyleft reaches
the code it links, not the JSON it reads. The thing that actually forces playbook improvements
back into the commons is **CC-BY-SA on `devices/`**, whose ShareAlike binds adaptations of the
data itself.

So the data license is doing the load-bearing work, and it is not negotiable. The code license is
a separate, smaller question.

### Then why GPL-3.0 for the code?

The realistic adversary is not a friendly OEM wanting to adopt us. It is one of the "phone
optimizer / app booster" apps that already monetize this exact pain, absorbing our engine and
shipping it closed, with ads, to the people we built it for. Apache-2.0 permits that. GPL-3.0 does
not. We give up nothing we want in exchange, because the adoption Apache-2.0 buys — vendors
embedding us — is not a path this project is on.

**The cost, plainly:** GPL-3.0 on Google Play is legally contested (the argument that Play's
distribution terms impose "additional restrictions" GPLv3 forbids). Per PLAN §7 our primary
channels are **F-Droid and GitHub Releases** — F-Droid is where the audience without a Play Store
actually lives — so this costs us little. If Play ever becomes important, revisit it then. Do not
pre-emptively weaken the license for a channel we may never use.

### The name — one flag worth raising before it gets expensive

`keepwa` is fine as a repository and project name. But **"WA" in a user-facing app name is a
trademark risk.** WhatsApp's brand guidelines object to names implying affiliation, and an F-Droid
listing called *KeepWA* is exactly the kind of thing that attracts a takedown. That would be a
stupid way to lose a project that works.

Suggested split:
- Repo and project: `keepwa` (developer-facing, low risk)
- Store listing: a name without "WA" in it, function explained in the description
- A prominent **"not affiliated with WhatsApp or Meta"** disclaimer in the README, the app's about
  screen, and the F-Droid description

Decide before the first F-Droid submission, not after.

---

## 3. CLI distribution (#7)

> *Kotlin/JVM (heavy) vs Python + adb (light, runtime dependency) vs Go (single binary). My leaning: Go.* — PLAN §11.3

### Recommendation: Go. The plan's leaning is right.

The CLI's user is someone on Android 6–10 whose WhatsApp keeps getting banned, on a Windows
machine, who has never installed a runtime in their life. **Every dependency we ask them to
install is a person we lose.** That constraint decides it on its own.

| | Go | Kotlin/JVM | Python |
|---|---|---|---|
| User installs a runtime | No | **Yes — a JRE** | **Yes — Python 3** |
| Distribution | One static binary per OS | Fat JAR + JRE, or a jlink image (40 MB+) | Wheel + venv, or PyInstaller |
| Windows antivirus | Fine | Fine | PyInstaller bundles are routinely flagged |
| Shares engine code with the APK | No | **Yes** | No |
| Cross-compiles from CI | Trivially | Per-OS runners | Per-OS runners |

The only column Go loses is code sharing — and per #5 we are not sharing engine code anyway. Once
that lands, Go's single drawback evaporates.

**Details that belong to this decision:**

- **adb bundling.** Ship `adb` next to the binary on Windows, as scrcpy does — Windows is where
  "go and install platform-tools" loses the most people. On Linux/macOS, find `adb` on `PATH`
  first, bundled copy as fallback. **Check the platform-tools redistribution terms before shipping
  them in a release artifact.** Do not assume, and do not assume scrcpy's precedent is a licence.
- **No cgo**, so `GOOS/GOARCH` cross-compilation from CI stays genuinely trivial and the binary
  stays genuinely static.
- The collector is already shell (`tools/keepwa-collect.sh`) precisely so device reports could
  start flowing before this decision landed. When the Go CLI exists, `keepwa collect` subsumes it
  and the script remains the zero-install fallback for on-device use.

---

## Decisions that surfaced while building

Neither is in PLAN §11. Both are the engine's contract, so both must be settled before #12 — a
contract retrofitted after two implementations exist means changing both of them.

### 4. `verify` methods are not available to every client (#15)

`powermanager.isIgnoring` is an Android API: the APK can call it, a CLI driving the phone over ADB
cannot. As the schema stands, a playbook can hand a client a verify method it has no way to run,
and that client's only options are to skip the check silently or to claim a pass it never made.
Both are the exact failure this project says it will not commit.

Whatever shape the fix takes, the rule stands: an action whose verification cannot be run is
**applied but unverified** — never *done* — and that distinction has to survive into the report the
user reads.

### 5. `revert` cannot express membership-style actions (#16)

The `undo` model is `{read, restore}` pairs: read the old value, put it back. That covers
`settings put` and `cmd appops set`. It does not cover *membership* — `dumpsys deviceidle whitelist
+com.whatsapp` adds a package to a list, and what needs restoring is not a value but a fact (*was
it on the list before we touched it?*).

So `deviceidle-whitelist` currently ships with no `undo`, documented in its notes. Low harm — a
stale Doze exemption hurts nobody — but PLAN §7 says we put back everything we touched, and right
now we do not. Same rule as above: **revert never claims to have restored something it did not.**

---

## And the one that is not a decision

**Phase 0 (#8) gates everything.** Do not build the APK before 2–3 real devices have run manually
applied remediation for seven days and told us whether the bans actually stop.

If the resolution rate is low, the cause is mostly server-side, and the honest project is a
diagnostic tool plus a ROM guide — not a fix. That is still worth building. What is not worth
building is a fix that does not fix, shipped to people who have already been let down once.
