#!/usr/bin/env python3
"""Prove the validator still bites.

A validator nobody tests is a rubber stamp: it will happily keep exiting 0 long after a
refactor has quietly stopped it from checking anything. So for each rule the knowledge base
depends on, break the rule in a throwaway copy of the tree and assert the validator catches it.

    python3 ci/test_validator.py
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAYBOOK = "devices/vivo/funtouch-3.x.json"


def run(tree: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(tree / "ci" / "validate_playbooks.py")],
        capture_output=True,
        text=True,
    )


def tree_copy(tmp: Path) -> Path:
    dst = tmp / "repo"
    dst.mkdir()
    for d in ("devices", "guides", "ci"):
        shutil.copytree(ROOT / d, dst / d)
    return dst


def action(doc: dict, action_id: str) -> dict:
    return next(a for a in doc["actions"] if a["id"] == action_id)


# Each case mutates the knowledge base into a state that must not be allowed to merge, and
# names a fragment of the message the validator is expected to produce.
CASES: list[tuple[str, callable, str]] = [
    (
        "shell commands on an intent-tier action",
        lambda tree, doc: action(doc, "battery-whitelist").update(
            {"commands": ["cmd appops set com.whatsapp RUN_IN_BACKGROUND allow"]}
        ),
        "no shell to run them in",
    ),
    (
        "a risky action with no undo",
        lambda tree, doc: action(doc, "vivo-highbg-limit").pop("undo"),
        "undo",
    ),
    (
        "an undo that cannot restore the previous value",
        lambda tree, doc: action(doc, "vivo-highbg-limit")["undo"][0].update(
            {"restore": "settings put system vivo_high_power_bg_limit 1"}
        ),
        "{previous}",
    ),
    (
        "an action that changes more state than it can undo",
        lambda tree, doc: action(doc, "appops-background")["undo"].pop(),
        "silently leave the rest applied",
    ),
    (
        "an appops write with no undo at all",
        lambda tree, doc: action(doc, "appops-background").pop("undo"),
        "no `undo`",
    ),
    (
        "a user-confirm action with no guide",
        lambda tree, doc: action(doc, "vivo-autostart").pop("guide"),
        "guide",
    ),
    (
        "a guide reference pointing nowhere",
        lambda tree, doc: action(doc, "vivo-autostart").update({"guide": "guides/vivo/nope/"}),
        "does not exist",
    ),
    (
        "a verify method missing the arguments it needs",
        lambda tree, doc: action(doc, "appops-background")["verifyArgs"].pop("op"),
        "needs verifyArgs",
    ),
    (
        "an id that disagrees with the filename",
        lambda tree, doc: doc.update({"id": "vivo/funtouch-9.x"}),
        "file path says it should be",
    ),
    (
        "an inverted SDK range",
        lambda tree, doc: doc["match"].update({"sdkRange": [28, 23]}),
        "inverted",
    ),
    (
        "an action nobody can verify",
        lambda tree, doc: action(doc, "battery-whitelist").pop("verify"),
        "verify",
    ),
    (
        "a signature gate that claims to be verified while empty",
        lambda tree, doc: _break_signatures(tree),
        "no certificates",
    ),
]


def _break_signatures(tree: Path) -> None:
    path = tree / "devices" / "whatsapp-signatures.json"
    doc = json.loads(path.read_text())
    doc["status"] = "verified"
    path.write_text(json.dumps(doc, indent=2))


def main() -> int:
    failures = 0

    with tempfile.TemporaryDirectory() as tmp:
        tree = tree_copy(Path(tmp))
        result = run(tree)
        if result.returncode != 0:
            print("FAIL: the unmodified knowledge base does not validate")
            print(result.stdout + result.stderr)
            return 1
        print("ok    the unmodified knowledge base validates")

    for name, mutate, expected in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            tree = tree_copy(Path(tmp))
            playbook = tree / PLAYBOOK
            doc = json.loads(playbook.read_text())
            mutate(tree, doc)
            playbook.write_text(json.dumps(doc, indent=2))

            result = run(tree)
            output = result.stdout + result.stderr

            if result.returncode == 0:
                print(f"FAIL: {name} — validator accepted it")
                failures += 1
            elif expected not in output:
                print(f"FAIL: {name} — rejected, but not for the right reason")
                print(f"      expected the message to mention {expected!r}, got:\n{output}")
                failures += 1
            else:
                print(f"ok    rejected: {name}")

    if failures:
        print(f"\n{failures} rule(s) the validator is no longer enforcing.", file=sys.stderr)
        return 1

    print(f"\nall {len(CASES)} rules still enforced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
