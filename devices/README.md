# devices/ — the knowledge base

**This directory is the product.** The APK and the CLI are clients for it. Device-specific
behaviour lives here as versioned JSON — never as a branch inside the engine. If you find
yourself writing `if (manufacturer == "vivo")` in code, the thing you wanted was a playbook
field.

## Writing a playbook

One file per (manufacturer, ROM family, version range). The filename is the playbook `id`:
`devices/vivo/funtouch-3.x.json` ⇒ `"id": "vivo/funtouch-3.x"`. CI enforces that.

Start from [`vivo/funtouch-3.x.json`](vivo/funtouch-3.x.json) and read
[`schema.json`](schema.json) — the field descriptions are the real documentation.

## The rules CI will hold you to

| Rule | Why |
|---|---|
| Every action declares a `verify` | An action that cannot prove it worked is not an action, it is a wish. |
| `verify: user-confirm` requires a `guide` | "Did you tap the thing?" with no reference screenshot is not verification. |
| `risk: medium` or `high` requires an `undo` | PLAN §7. We never make an irreversible write to someone's phone. |
| `commands` only on a `shizuku` / `adb` / `root` tier | An intent-tier action has no shell to run them in. Better to fail in CI than on a user's device. |
| A referenced `guide` directory must exist and contain a valid `guide.json` | A playbook pointing at a guide that is not in the repo ships a dead end. |

Run the validator locally before you open a PR:

```bash
pip install -r ci/requirements.txt
python3 ci/validate_playbooks.py
```

## Things worth being honest about in a playbook

- **Say where a component name came from.** Use `sources[]`, and record the ROM build you pulled
  it from. Proprietary `ComponentName`s move between OTAs; a source with no version attached is
  unmaintainable by the next person.
- **Mark what you have not verified.** If you copied a settings key from a forum and it worked on
  your phone, say so in `notes` and set `optional: true`. A playbook we tell people to trust
  cannot contain a setting we cannot prove. The `vivo-highbg-limit` action is an example of how
  to flag one.
- **Prefer the action you can verify** over the one that sounds more powerful. `deviceidle`
  whitelist state can be read back. A proprietary autostart toggle cannot.

## Adding a device without writing JSON

Run `tools/keepwa-collect.sh` and open a device report issue. Someone will turn it into a
playbook, and your fingerprint becomes a test fixture. That is a complete contribution.
