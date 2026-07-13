# When KeepWA cannot fix it

> **Status: stub.** This page is written *before* the product on purpose. It is the exit path we
> promise the user in the README, and a promise with no page behind it is a lie. Fill it in
> during Phase 0.

If the watchdog reports `NOT RESOLVED` after **complete and verified** remediation — every
action in your device's playbook applied, verified, and WhatsApp still dying in the background
or still getting banned — then the cause is not something KeepWA can reach from user space.

The two realistic explanations:

1. **Server-side firmware flagging.** WhatsApp's anti-abuse side may be scoring the device
   fingerprint itself, not its runtime behaviour. Nothing you configure locally changes that.
2. **The ROM is killing WhatsApp through a mechanism we have not mapped yet.** In that case,
   your device report is the most valuable thing you can give this project — open one.

## What to do instead

To be written in Phase 0, with evidence rather than folklore:

- [ ] Global ROM vs CN ROM: does switching regions actually change the outcome? (needs data)
- [ ] Custom ROM options per device family, and what they cost you (warranty, banking apps,
      camera quality, OTA).
- [ ] Realistic risk of bricking, per manufacturer bootloader-unlock policy.
- [ ] The "just use a second device" answer, stated without embarrassment — it is sometimes the
      correct one.

We would rather send you here than take another week of your life pretending we can fix
something we cannot.
