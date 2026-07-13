# cli-desktop/ — the PC tool

For Android 6–10, and for anyone who would rather drive this from a computer. Must run on
Windows/Linux/macOS with no complex install — ship a binary with adb alongside it, the way
scrcpy does.

| Module | Responsibility |
|---|---|
| `adb-bridge/` | Device detection, fingerprint collection, command execution, confirmation screenshots pulled back from the phone. |
| `flows/` | The assisted mode: apply every `adb` / `shizuku\|adb` action, then walk the user through the manual ones — open the screen on the phone with `am start`, show the reference screenshot **on the PC**, ask for confirmation. |

Ends by offering to install and activate Shizuku so the phone becomes autonomous afterwards,
then emits a machine-readable report plus a QR code the APK scans to import the state — so the
watchdog on the phone picks up the follow-up.

**Language is not decided yet** (see `docs/DECISIONS.md` #3; the current leaning is Go, single
static binary, consuming the same `devices/*.json`). Until it is, fingerprint collection is
already usable: `tools/keepwa-collect.sh`, which is the future `keepwa collect` subcommand.
