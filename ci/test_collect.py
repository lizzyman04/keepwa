#!/usr/bin/env python3
"""Run the collector against fake devices and check what it says about them.

Proprietary ROMs cannot be emulated, so the collector will always meet its real devices for the
first time in production. What we *can* pin down is its behaviour on the cases that matter most,
and that we already understand well enough to write down:

  * a vivo X7Plus on Funtouch 2.5 (API 22, Global) — a REAL device a maintainer connected, the
    first the collector ever met on hardware. It is below Doze (API 23) and below the
    background-execution appops (API 26): the features simply do not exist, and it caught two
    bugs where the collector reported their absence as "no"/"unsupported" instead of null;
  * a vivo X9 on Funtouch 3 (API 23, CN, no Play Store) — the device that motivated the project,
    and the one where half the modern Android surface simply does not exist;
  * a Xiaomi on HyperOS (API 34, Global) — already partly remediated, so the collector must
    report that rather than flatten it into "not done".

The stubs in ci/fakedevice/ are shell scripts named `getprop`, `pm`, `dumpsys`, `cmd`, `appops`.
Putting one of those directories on PATH is enough for `keepwa-collect.sh --local` to believe it
is standing on the phone. `cmd` is deliberately ABSENT from the API-23 stub: it does not exist on
that Android, and a collector that calls it anyway is a collector that would have crashed on the
exact phone this project was built for.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COLLECT = ROOT / "tools" / "keepwa-collect.sh"
FAKES = ROOT / "ci" / "fakedevice"

EXPECTED: dict[str, dict] = {
    "vivo-x9-funtouch3": {
        "device.manufacturer": "vivo",
        "device.model": "vivo X9",
        "android.sdk": 23,
        "rom.family": "vivo-funtouch",
        "rom.props.ro.vivo.os.version": "3.0",
        "region.guess": "cn",
        "region.hasPlayStore": False,
        "whatsapp.installed": True,
        "whatsapp.businessInstalled": True,
        "whatsapp.versionName": "2.24.1.75",
        "whatsapp.official": None,
        "whatsapp.signatureSha256": None,
        # Doze exists on API 23 and WhatsApp is not on the list. This is the "before" state the
        # whole project is about, and the report has to be able to say it out loud.
        #
        # The stub whitelists com.whatsapp.w4b and NOT com.whatsapp. A substring grep matches the
        # w4b line and reports False as True — wrong in the direction of "nothing to fix here",
        # which would make the engine skip the one action this phone needed.
        "state.dozeWhitelisted": False,
        # The op does not exist on API 23. null means "we could not ask", which is NOT the same
        # as "denied" — and a report that confuses the two sends a maintainer hunting a
        # permission that was never there.
        "state.appops.RUN_IN_BACKGROUND": None,
        "state.appops.RUN_ANY_IN_BACKGROUND": None,
        "capabilities.shizukuInstalled": False,
    },
    "vivo-x7plus-funtouch2": {
        # A REAL vivo X7Plus (PD1603) a maintainer connected — the first device the collector met
        # on hardware, and it immediately caught two bugs no fake had. It is Android 5.1.1 (API
        # 22): below Doze (API 23) and below the background-execution appops (API 26). The whole
        # test is that "the feature does not exist here" reports as null, never as "no"/"unsupported".
        "device.manufacturer": "vivo",
        "device.model": "vivo X7Plus",
        "android.sdk": 22,
        "rom.family": "vivo-funtouch",
        "rom.props.ro.vivo.os.version": "2.5",
        # Play Store present, no CN signal -> global.
        "region.guess": "global",
        "region.hasPlayStore": True,
        "whatsapp.installed": True,
        "whatsapp.businessInstalled": False,
        "whatsapp.versionName": "2.26.27.85",
        "whatsapp.installer": "com.android.vending",
        "whatsapp.official": None,
        # Trap 1: `dumpsys deviceidle whitelist` answers 'Can't find service: deviceidle' — a
        # non-empty error, not an empty whitelist. Reading it as "no" (dozeWhitelisted=false) tells
        # the engine to grant a Doze exemption on a phone with no Doze. It must be null.
        "state.dozeWhitelisted": None,
        # Trap 2: the appops op does not exist AND the shell cannot read it (SecurityException).
        # Both mean "could not ask" = null. A string like "unsupported" would be a state the engine
        # might act on — the exact `null`-is-not-`false` collapse CLAUDE.md forbids.
        "state.appops.RUN_IN_BACKGROUND": None,
        "state.appops.RUN_ANY_IN_BACKGROUND": None,
        "capabilities.shizukuInstalled": False,
    },
    "xiaomi-hyperos": {
        "device.manufacturer": "xiaomi",
        "android.sdk": 34,
        "rom.family": "xiaomi-hyperos",
        "rom.props.ro.mi.os.version.name": "OS1.0.6.0.UNBMIXM",
        "region.guess": "global",
        "region.hasPlayStore": True,
        "whatsapp.installed": True,
        "whatsapp.businessInstalled": True,
        # `pm list packages -i com.whatsapp` is a prefix match: the stub returns com.whatsapp.w4b
        # first, with a different installer. Anything that trusts the ordering reports WhatsApp
        # Business's installer as WhatsApp's — and `installer` is a signal we reason about, not
        # decoration.
        "whatsapp.installer": "com.android.vending",
        "whatsapp.official": None,
        "state.dozeWhitelisted": True,
        "state.appops.RUN_ANY_IN_BACKGROUND": "allow",
        "capabilities.shizukuInstalled": True,
    },
}


def dig(doc: dict, path: str):
    """Walk a dotted path — where the keys themselves may contain dots.

    'rom.props.ro.vivo.os.version' has to resolve to doc['rom']['props']['ro.vivo.os.version'],
    because Android property names are full of dots. So at each level take the longest key that
    actually exists, rather than assuming every dot is a separator.
    """
    node = doc
    parts = path.split(".")
    i = 0
    while i < len(parts):
        if not isinstance(node, dict):
            raise KeyError(path)
        for j in range(len(parts), i, -1):
            key = ".".join(parts[i:j])
            if key in node:
                node = node[key]
                i = j
                break
        else:
            raise KeyError(path)
    return node


def collect(fake: Path, out: Path) -> dict:
    env = dict(os.environ)
    env["PATH"] = f"{fake}{os.pathsep}{env['PATH']}"
    result = subprocess.run(
        ["bash", str(COLLECT), "--local", "-o", str(out)],
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(f"collector failed on {fake.name}:\n{result.stdout}\n{result.stderr}")
    return json.loads(out.read_text())


def main() -> int:
    failures = 0

    for name, expectations in EXPECTED.items():
        fake = FAKES / name
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "report.json"
            try:
                doc = collect(fake, out)
            except AssertionError as exc:
                print(f"FAIL {name}: {exc}")
                failures += 1
                continue

        print(f"\n{name}")
        for path, expected in expectations.items():
            try:
                actual = dig(doc, path)
            except KeyError:
                print(f"  FAIL {path}: missing from the report")
                failures += 1
                continue

            if actual != expected:
                print(f"  FAIL {path}: expected {expected!r}, got {actual!r}")
                failures += 1
            else:
                print(f"  ok   {path} = {actual!r}")

    if failures:
        print(f"\n{failures} failure(s).", file=sys.stderr)
        return 1

    print(f"\nthe collector reports all {len(EXPECTED)} fake devices correctly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
