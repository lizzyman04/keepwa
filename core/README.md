# core/ — the decision engine

Shared brain: turns a `DeviceProfile` into an ordered action plan, then checks whether the plan
actually worked. **No product logic lives here that could instead live in `devices/*.json`.**

| Module | Responsibility |
|---|---|
| `detector/` | Builds a `DeviceProfile` from Build props / getprop, package state, appops, region signals. See `PLAN.md` §3. The reference implementation of this collection lives today in `tools/keepwa-collect.sh`. |
| `engine/` | `DeviceProfile` + playbooks → action plan. Match resolution, tier selection against available executors, ordering, dedup. Pure function, no I/O — this is what the conformance fixtures test. |
| `actions/` | Action *types* and their execution contracts. An action type declares what it needs (`intent` / `shizuku` / `adb` / `manual`) and what proves it worked. |
| `verifier/` | The survival protocol. Success = WhatsApp survived in the background, not "we ran the commands". |

**Language is not decided yet** (KMP vs. Kotlin/JVM + a Go port — see `docs/DECISIONS.md` #1).
Do not start here until that issue is closed. Whatever wins, the contract between
implementations is the JSON in `devices/` plus a shared fixture suite: *(fingerprint → expected
plan)* pairs that every implementation must reproduce byte-for-byte.
