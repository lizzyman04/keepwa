# When KeepWA cannot fix it

> **Status: one section now evidence-backed, the rest still stub.** This page was written *before*
> the product on purpose — it is the exit path the README promises, and a promise with no page
> behind it is a lie. Phase 0 has now filled in the first real case from hardware.

## Device is classified untrusted (old-OS integrity floor)

**This is not a background-management problem, and KeepWA cannot fix it.** If your device runs an
old Android version (roughly Android 5.x / API ≤ 22, sometimes higher on uncertified firmware), the
platform may be unable to pass modern **device attestation** — and WhatsApp's anti-abuse can classify
an un-attestable device as untrusted and ban it, *before background management is even in play*.

The tell that you are in this case, not the background-kill case:

- The ban is **device-bound** — it follows the phone, not the number. Swapping SIMs does not change
  it, and a number banned on this phone works fine on another.
- It recurs no matter what you configure. There is no autostart toggle or battery whitelist that
  moves the outcome, because your WhatsApp is not being *killed* into a ban — it is being *classified*
  into one.

This was confirmed on a real device in Phase 0 — a vivo X7Plus on Android 5.1.1 (API 22), banned
recurrently, next to a vivo X9 on Android 8.1 (API 27) running the byte-identical official WhatsApp
and never banned. Full evidence trail: [`phase0/x7plus-diagnosis.md`](phase0/x7plus-diagnosis.md).

**What actually helps, honestly:**

- **A newer device.** The single reliable fix. A phone on a current, certified Android version does
  not trip this. It is the unglamorous answer, and for this case it is the correct one.
- **A custom ROM that raises the API level**, *if* your device has one and you accept the cost — see
  the risk checklist below. Raising Android version can restore attestation; it is a real project,
  not a settings change.
- **What does not help:** any KeepWA remediation, any background/autostart/battery setting, buying a
  new SIM, or re-registering. If the ban is device-bound, none of these touch the cause.

---

## The general case (still being written)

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
