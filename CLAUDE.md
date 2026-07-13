# Working on KeepWA

Conventions for anyone contributing here, human or agent. `PLAN.md` is the design; this is how
we hold to it.

The four rules below are not style preferences. Each of them is the difference between a tool
people can trust with their phone and one they cannot, and each of them will feel inconvenient
at the exact moment it matters most. That is what they are for.

---

## 1. Playbooks are data, not code

Device-specific behaviour lives in `devices/*.json`. It does not live in a branch inside the
engine. If you find yourself writing `if (manufacturer == "vivo")` in the detector, the engine or
an executor, stop — the thing you wanted was a playbook field, and the schema is where to add it.

**Why:** the maintainers own two phones between them and the problem spans hundreds. The only
version of this project that can ever cover the field is one where a person who owns the phone can
fix it *without being able to build the app*. That means the knowledge has to be in a file they
can edit, review and PR without a toolchain.

**In practice:**
- New device behaviour → a playbook, or a new field in `devices/schema.json`.
- New *kind* of action → an action `type` in the schema, plus an executor that implements it.
- CI (`ci/validate_playbooks.py`) enforces the schema. The validator has its own tests
  (`ci/test_validator.py`), because an untested validator is a rubber stamp that keeps exiting 0
  long after a refactor stopped it checking anything.

## 2. Zero modification of WhatsApp

No injection. No clone. No container. No patched APK. No AccessibilityService clicking through
screens on the user's behalf. We change **operating system configuration** and nothing else.

**Why:** this is what keeps the user inside WhatsApp's Terms of Service, and it is the entire
reason this project is defensible. The moment we touch WhatsApp itself we become the thing we are
protecting people from — and we hand WhatsApp a much better reason to ban them than the ROM ever
did.

The AccessibilityService temptation deserves its own sentence, because it will come up every time
a proprietary settings screen resists automation: **no.** It is fragile (every OTA moves the
buttons), it is opaque (the user never learns what changed on their phone), and it is precisely
the behavioural signature app stores flag as malware — which would cost us F-Droid, the one
distribution channel our users actually have. An honest guided screenshot beats clever automation.

## 3. Graceful degradation across tiers

`intent` → `shizuku` → `adb` → `manual`. Every action declares its minimum requirement. The engine
applies everything the current environment allows, and **reports what is still pending and exactly
how to unlock it.**

**Why:** the user with the worst phone has the worst problem and the fewest options. A tool that
demands a PC, or root, or Android 11, before it does anything at all, abandons them. A tool that
does the four things it can do, and then tells them plainly what the fifth would take, does not.

**In practice:**
- `tier` accepts alternatives (`"shizuku|adb"`), so the *data* expresses the preference order and
  the engine picks the best executor actually available.
- An action that cannot be applied is reported as **pending, with the reason** — never silently
  dropped. A plan that quietly omits what it could not do is lying by omission.
- Android 6–10 is not a dead end. Shizuku works there; it just needs one ADB command to start.
  And since `appops`/`deviceidle` changes persist across reboots, the PC is needed **once in the
  device's lifetime**, not once per boot. Say so, loudly, wherever a user might otherwise give up.

## 4. Success is measured by the verifier, never assumed

Running the commands is not the outcome. **Surviving in the background is the outcome.**

**Why:** every other tool in this space stops at "applied ✓" and leaves the user to discover, two
weeks later, that nothing changed. That gap is the whole reason this project deserves to exist. If
we close it with a green checkmark we did not earn, we are just a prettier version of the thing
that already failed them.

**In practice:**
- Every action carries a `verify`. An action that cannot say how it proves itself is not an
  action, it is a wish. `user-confirm` is legitimate — but then a `guide` with a real screenshot
  is mandatory, because "did you tap the thing?" is not verification.
- The final report has three honest states, and only three:
  `REMEDIATED` · `PARTIAL (pending: …)` · `NOT RESOLVED — likely a firmware flag; see docs/rom-alternatives.md`
- **Never report a verification you did not perform.** If a client cannot run an action's verify
  method, the action is `applied but unverified` — which is a different thing from done, and the
  distinction must survive all the way into what the user reads (#15).
- Same rule for `revert`: it never claims to have restored something it did not (#16).

---

## What follows from the four rules

**`null` is not `false`.** "We could not ask" and "the answer is no" are different facts, and
collapsing them produces reports that send maintainers hunting for problems that do not exist. The
collector holds this line (`RUN_IN_BACKGROUND` on API 23 is `null`, not `"deny"`), and so must
everything downstream.

**Do not accuse the user.** `whatsapp.official` stays `null` until the signature baseline is
derived from a first-party APK (#9). We may not claim someone is running a mod on the strength of
a number nobody verified — that mistake costs their trust permanently, and they came here already
suspicious of software that tells them what is wrong with their phone.

**Say what has not been verified on hardware.** Playbook actions carry `sources[]` with
`verifiedOn`, and `notes` when a value came from a document rather than a device
(`vivo-highbg-limit` is the worked example). "It is in the plan" is not evidence. Mark it
`optional`, say so out loud, and let Phase 0 (#8) confirm it or delete it.

**Reversibility is not optional.** Every write to system state records the previous value first —
one `undo` entry per piece of state changed. CI rejects an action with fewer undo entries than
commands, because a revert that restores half of what it touched and reports success is worse
than one that admits it cannot.

---

## Mechanics

```bash
pip install -r ci/requirements.txt

python3 ci/validate_playbooks.py   # schema + semantic validation of devices/ and guides/
python3 ci/test_validator.py       # the validator must still reject each broken playbook
python3 ci/test_collect.py         # the collector, against fake vivo/Xiaomi devices
shellcheck --severity=warning tools/*.sh
```

All four run in CI on every PR.

**Commits:** Conventional Commits (`feat(devices):`, `fix(tools):`, `docs:`). Atomic — one
decision per commit. The body says *why*, not what; the diff already says what. If a commit
departs from `PLAN.md`, the body says so and says why (see the Funtouch playbook's API-23 fix).

**PRs:** describe what is knowingly incomplete, not only what works. A PR description that only
lists successes is the same failure mode as a verifier that only reports success.

**Issues:** cross-reference. A decision that blocks work names what it blocks; work that is
blocked names the decision.

---

## The thing that is easy to forget

The person on the other end of this has been banned, probably more than once, possibly on the only
phone they own, and they are three-quarters convinced that nothing they do will help. They will
not read the docs twice. They will not debug our tool for us.

Which is why we do not claim what we have not verified, do not automate what we cannot show them,
and do not report success we did not earn. When one of these rules is inconvenient, that is
exactly the moment it is doing its job.
