#!/usr/bin/env python3
"""Validate the KeepWA knowledge base.

Structural validation is JSON Schema's job. This script exists for the rules a schema cannot
express — the ones that would otherwise be discovered at runtime, on a stranger's phone:

  * a playbook whose id disagrees with its filename
  * an intent-tier action carrying shell commands it has no shell to run
  * an undo that cannot actually restore anything
  * a `user-confirm` action pointing at a guide directory that is not in the repo
  * a guide that claims to be complete while its screenshots are missing

Run it before you open a PR:

    pip install -r ci/requirements.txt
    python3 ci/validate_playbooks.py

Exit code 1 means the knowledge base is broken. Warnings do not fail the build, but they are
the list of things a maintainer should be uncomfortable about.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
except ImportError:
    sys.exit("jsonschema is not installed. Run: pip install -r ci/requirements.txt")

ROOT = Path(__file__).resolve().parent.parent
DEVICES = ROOT / "devices"
GUIDES = ROOT / "guides"

SHELL_TIERS = {"shizuku", "adb", "root"}

# verify method -> the verifyArgs it cannot work without.
REQUIRED_VERIFY_ARGS = {
    "appops.query": {"package", "op", "expect"},
    "settings.query": {"namespace", "key", "expect"},
    "deviceidle.query": {"package", "expect"},
    "package.installed": {"package"},
    "powermanager.isIgnoring": set(),
    "user-confirm": set(),
}

errors: list[str] = []
warnings: list[str] = []

# Guides are reached twice — once through the action that references them, once through the
# sweep that catches orphans. Check the contents only the first time; a missing directory is
# still reported against every action that points at it.
checked_guides: set[Path] = set()


def error(where: str, msg: str) -> None:
    errors.append(f"{where}: {msg}")


def warn(where: str, msg: str) -> None:
    warnings.append(f"{where}: {msg}")


def load(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        error(path.relative_to(ROOT).as_posix(), f"is not valid JSON — {exc}")
        return None


def schema_errors(validator: Draft202012Validator, doc: dict, where: str) -> bool:
    found = False
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        location = "/".join(str(p) for p in err.absolute_path) or "(root)"
        error(where, f"{location}: {err.message}")
        found = True
    return found


def check_guide(guide_dir: Path, guide_validator: Draft202012Validator, referenced_by: str) -> None:
    where = (guide_dir.relative_to(ROOT) / "guide.json").as_posix()

    if not guide_dir.is_dir():
        error(referenced_by, f"points at guide directory '{guide_dir.relative_to(ROOT)}' which does not exist")
        return

    manifest = guide_dir / "guide.json"
    if not manifest.is_file():
        error(referenced_by, f"guide directory '{guide_dir.relative_to(ROOT)}' has no guide.json")
        return

    if guide_dir in checked_guides:
        return
    checked_guides.add(guide_dir)

    doc = load(manifest)
    if doc is None or schema_errors(guide_validator, doc, where):
        return

    expected_id = guide_dir.relative_to(GUIDES).as_posix()
    if doc["id"] != expected_id:
        error(where, f"id is '{doc['id']}' but the directory says it should be '{expected_id}'")

    complete = doc["status"] == "complete"
    for step in doc["steps"]:
        image = step.get("image")
        if not image:
            if complete:
                error(where, f"step '{step['key']}' has no screenshot, but status is 'complete'")
            else:
                warn(where, f"step '{step['key']}' has no screenshot yet (guide is a draft)")
            continue
        if not (guide_dir / image).is_file():
            msg = f"step '{step['key']}' references '{image}', which is not in the guide directory"
            (error if complete else warn)(where, msg)

    if complete and not doc.get("romVersions"):
        error(where, "status is 'complete' but romVersions is empty — a screenshot with no ROM build attached ages into a lie")


def check_action(action: dict, playbook_sdk: list[int] | None, where: str) -> None:
    aid = action["id"]
    at = f"{where}: action '{aid}'"

    tiers = set(action["tier"].split("|"))
    has_shell_tier = bool(tiers & SHELL_TIERS)
    commands = action.get("commands")
    atype = action.get("type")

    if commands and not has_shell_tier:
        error(at, f"carries `commands` but its tier is '{action['tier']}' — there is no shell to run them in")
    if has_shell_tier and not commands and atype != "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS":
        error(at, f"tier '{action['tier']}' expects a shell, but the action has no `commands`")

    if atype == "OPEN_COMPONENT" and not action.get("intent"):
        error(at, "type is OPEN_COMPONENT but no `intent` is declared")
    if atype == "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS" and "intent" not in tiers:
        error(at, "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS is a zero-privilege system dialog; its tier should be 'intent'")
    if atype in {"SETTINGS_WRITE", "APPOPS_SET"} and "undo" not in action:
        error(at, f"{atype} changes state on the user's phone with no `undo` — PLAN §7 forbids an irreversible write")

    undo = action.get("undo", [])
    for i, entry in enumerate(undo):
        if "{previous}" not in entry["restore"]:
            error(at, f"undo[{i}].restore has no {{previous}} placeholder, so it cannot restore anything")

    # One undo entry per piece of state the action changes. An action that runs two commands and
    # carries one undo entry will report a restore it did not perform — which is worse than
    # admitting up front that it cannot revert.
    if undo and commands and len(undo) < len(commands):
        error(
            at,
            f"runs {len(commands)} command(s) but declares only {len(undo)} undo entr(y/ies) — "
            "`keepwa revert` would silently leave the rest applied",
        )

    verify = action["verify"]
    required = REQUIRED_VERIFY_ARGS.get(verify, set())
    provided = set(action.get("verifyArgs", {}))
    missing = required - provided
    if missing:
        error(at, f"verify '{verify}' needs verifyArgs {sorted(missing)}")
    if verify != "user-confirm" and not required and provided:
        warn(at, f"verify '{verify}' takes no arguments, but verifyArgs were given")

    sdk = action.get("sdkRange")
    if sdk and sdk[0] > sdk[1]:
        error(at, f"sdkRange {sdk} is inverted")
    if sdk and playbook_sdk and (sdk[0] < playbook_sdk[0] or sdk[1] > playbook_sdk[1]):
        warn(at, f"sdkRange {sdk} reaches outside the playbook's own range {playbook_sdk}; the wider part is dead")

    if action.get("guide"):
        check_guide(ROOT / action["guide"].rstrip("/"), GUIDE_VALIDATOR, at)


def check_playbook(path: Path, validator: Draft202012Validator, seen_ids: dict[str, str]) -> None:
    where = path.relative_to(ROOT).as_posix()
    doc = load(path)
    if doc is None or schema_errors(validator, doc, where):
        return

    expected_id = path.relative_to(DEVICES).with_suffix("").as_posix()
    if doc["id"] != expected_id:
        error(where, f"id is '{doc['id']}' but the file path says it should be '{expected_id}'")

    if doc["id"] in seen_ids:
        error(where, f"id '{doc['id']}' is already used by {seen_ids[doc['id']]}")
    seen_ids[doc["id"]] = where

    sdk = doc["match"].get("sdkRange")
    if sdk and sdk[0] > sdk[1]:
        error(where, f"match.sdkRange {sdk} is inverted")

    seen_actions: set[str] = set()
    for action in doc["actions"]:
        if action["id"] in seen_actions:
            error(where, f"duplicate action id '{action['id']}'")
        seen_actions.add(action["id"])
        check_action(action, sdk, where)


def check_signature_baseline() -> None:
    path = DEVICES / "whatsapp-signatures.json"
    where = path.relative_to(ROOT).as_posix()
    doc = load(path)
    if doc is None:
        return

    populated = any(pkg["certificates"] for pkg in doc["packages"].values())

    if doc["status"] == "unverified":
        if populated:
            error(where, "status is 'unverified' but certificates are present — a half-populated security gate is worse than an empty one")
        else:
            warn(where, "signature baseline is still empty; clients must report official=null and must never report official=false (see #9)")
        return

    for name, pkg in doc["packages"].items():
        if not pkg["certificates"]:
            error(where, f"status is '{doc['status']}' but '{name}' has no certificates")
        for cert in pkg["certificates"]:
            for field in ("sha256", "source", "apkVersion", "extractedAt"):
                if not cert.get(field):
                    error(where, f"'{name}' certificate is missing '{field}' — nobody can re-derive a digest we did not source")


def main() -> int:
    global GUIDE_VALIDATOR

    device_schema = load(DEVICES / "schema.json")
    guide_schema = load(GUIDES / "schema.json")
    if device_schema is None or guide_schema is None:
        print("\n".join(errors), file=sys.stderr)
        return 1

    Draft202012Validator.check_schema(device_schema)
    Draft202012Validator.check_schema(guide_schema)
    playbook_validator = Draft202012Validator(device_schema)
    GUIDE_VALIDATOR = Draft202012Validator(guide_schema)

    playbooks = sorted(
        p for p in DEVICES.rglob("*.json")
        if p.name not in {"schema.json", "whatsapp-signatures.json"}
    )
    if not playbooks:
        error("devices/", "no playbooks found")

    seen_ids: dict[str, str] = {}
    for path in playbooks:
        check_playbook(path, playbook_validator, seen_ids)

    check_signature_baseline()

    for path in sorted(GUIDES.rglob("guide.json")):
        check_guide(path.parent, GUIDE_VALIDATOR, path.relative_to(ROOT).as_posix())

    print(f"checked {len(playbooks)} playbook(s), {len(list(GUIDES.rglob('guide.json')))} guide(s)")

    for w in warnings:
        print(f"warning: {w}")
    sys.stdout.flush()
    for e in errors:
        print(f"error: {e}", file=sys.stderr)

    if errors:
        print(f"\n{len(errors)} error(s) — the knowledge base is broken.", file=sys.stderr)
        return 1

    print(f"OK — {len(warnings)} warning(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
