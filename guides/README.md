# guides/ — the screens we cannot verify

Some remediation has no API behind it. Funtouch's autostart toggle, ColorOS's background
freeze list, MIUI's battery saver exception — nothing in the SDK reads them back. The only
proof we get is the user telling us they did it.

That confirmation is worth something **only if they were looking at a picture of the right
screen**. That is what a guide is: `guide.json` with the steps in the user's language, plus the
screenshots to match, per (ROM, version). It is why `verify: user-confirm` requires a `guide`
and CI rejects the action without one.

## Why we do not just automate these screens

Because the honest version works better than the clever one. An `AccessibilityService` clicking
through proprietary settings on the user's behalf is fragile (every OTA moves the buttons),
opaque (the user never learns what changed on their phone), and it is precisely the behaviour
pattern app stores flag as malware — which would get us removed from the one distribution
channel our users actually have.

## Contributing screenshots

The most useful thing you can give this project, if you own an affected phone:

1. Take the screenshots on your device, following the steps in the guide.
2. Crop out anything personal. Status bar included — it carries your carrier and often your
   signal identity.
3. Name them `01-*.png`, `02-*.png`, in step order.
4. Set `status: "complete"` and fill in `romVersions` with your exact ROM build.

CI enforces that last part: a guide marked `complete` with a missing screenshot, or with no ROM
build recorded, fails the build. A screenshot with no version attached ages into a lie, and a
lie in a guide is worse than a gap in one.
