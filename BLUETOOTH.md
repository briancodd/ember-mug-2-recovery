# What still fails after recovery

[Back to the case study](README.md) · [Board and recovery notes](RECOVERY.md) · [Results index](data/README.md)

I can heat coffee and connect from my Pixel 10. I often have to forget and re-pair the mug after lifting it off the coaster. A separate problem is that a long press goes blue → my custom color → dark.

I haven’t captured a live failure with synchronized power and phone logs. All the test results below come from offline execution of selected firmware routines.

## Does lifting the mug delete the pairing?

I found **no peer erase request in 66 simulated lifts**. The removal detector at `0x1D300` generated event `0x0E`. The application updated its battery status and requested a notification if a phone was connected.

One result stood out. The charging state I started in returned 100% for all valid gauge inputs tested. Lifting switched the firmware to a different state, where it used the calculated percentage. It also checked voltage separately.

| Simulated inputs after lift | What the firmware requested |
| --- | --- |
| 8.166 V and 100% or 90% | No disconnect. Returning an error from the notification call didn’t change this result. |
| 5.979 V and 100% | Immediate Bluetooth shutdown and restart. At 5.988 V and 100%, it stayed active. |
| 8.166 V and 1% | Immediate Bluetooth shutdown and restart |
| 8.166 V and 2% or 5% | A later restart after ten one-minute callbacks in mode 0. No restart in the mode 4 test window. |
| 6.569 V or 6.741 V and 6% | No disconnect request |

The emulator deliberately combined independent voltage and gauge inputs to isolate each check. **I haven’t seen a measured drop to 5.979 V on my repaired mug.** The figures describe software decisions and give no safe operating limits.

In the [lift results](data/coaster_bluetooth.csv), 18 cases restarted immediately, 6 later and 42 stayed active. These counts reflect the inputs I chose. In 28 surviving connected cases, I then injected a link loss into the advertising callback. It requested filtered advertising each time. The phone’s response is unknown.

## Why a visible mug might still fail to reconnect

The peer reader checked seven slots beginning at `0x3DC00`. The first verification image had no populated slot. Later snapshots had one, including the snapshots immediately before and after the Sandstone model correction. These were all post-recovery snapshots. I can’t say which device owned that entry or what is stored today.

With a saved entry, the application asked the radio to let devices scan but filter incoming connections. Blue pairing mode opened connection requests. When a link already existed, entering pairing requested disconnection first. See the [Nordic S110 filter definitions](https://github.com/Seeed-Studio/mbed_ble/blob/master/nRF51822/nordic/nrf-sdk/s110/ble_gap.h).

A simulated [secured link or completed setup](https://docs.nordicsemi.com/r/bundle/nrf5_sdk_v10.0.0/page/group_link_status_events.html?contentId=8i8SfiH668UzzC6~~7xlBA) ended blue while the button was still held. An advertising-idle event also ended blue. Neither reproduced my whole LED sequence. A reconnect remains one possible explanation.

## Does the button still perform a factory reset?

[Ember describes a successful reset](https://support.ember.com/en-US/ember-mug-how-to-reset-1757480) as blue, yellow, red and a white pulse after release. I couldn’t confirm that sequence with the original battery or after recovery. I did see a red blink between the pack swap and the erase.

- **Button trials.** A simulated off-coaster hold reached blue and stayed in pairing through 20 seconds. The on-coaster callback ignored the initial edge in this state. All 66 scenario pairs behaved identically with erased history and with 369/238. [132 button and startup cases](data/button_check.csv)
- **Restart trials.** A separate simulated input led to a restart with marker `0x74`. I don’t know what drives that physical input. Across 512 startup decisions, `0x74` and `0x75` took the same default branch as zero. The restored image lacks the original bootloader, so a restart in this model can’t establish what a factory unit would erase. [542 Bluetooth, input and startup cases](data/reset_bluetooth.csv)

## What would distinguish the causes?

The most useful observation is what happens **before** deleting any phone pairing. Does the mug keep regulating temperature when the app stops updating? Does the battery reading change abruptly? Does the connection come back when the mug goes back on the coaster? A working mug of the same revision is a useful comparison.

[Ember’s connection guide](https://support.ember.com/en-US/ember-mug-not-staying-connected-1757479) covers ordinary troubleshooting. [Share an observation](.github/ISSUE_TEMPLATE/mug-observation.md) without posting addresses, serials or phone logs.
