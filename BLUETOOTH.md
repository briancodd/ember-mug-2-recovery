# Bluetooth disconnects and factory reset

[Overview](README.md) · [Recovery](RECOVERY.md) · [Results](data/README.md)

The mug pairs with my Pixel 10. The problem is keeping it paired. I have to forget it and pair it again fairly often, usually after I take it off the charger.

The other issue is the button. I can hold it down through the blue flashes, my custom color and then nothing. It never gets to blinking red.

I haven’t captured the phone’s Bluetooth log and the mug’s power readings at the same time during a failure. The tests below are firmware simulations.

## Coming off the charger

I started by looking for anything that would delete the saved pairing when I picked up the mug. I didn’t see an erase request in any of the [66 removal tests](data/coaster_bluetooth.csv).

What does happen is a battery check. The removal detector at `0x1D300` sends event `0x0E`. The application updates the battery status and, if there’s a connection, asks the radio to notify the phone.

In charge state 2, the application returned 100% for every valid gauge input I tried. On removal it switched to state 3 and used the calculated percentage again. It also checked voltage separately. I varied those inputs independently to see which would shut Bluetooth down.

| Pack voltage and percentage after removal | Firmware response |
| --- | --- |
| 8.166 V and 100% or 90% | No disconnect, even when the notification call returned an error |
| 5.979 V and 100% | Immediate Bluetooth shutdown and restart request |
| 5.988 V and 100% | Stayed active |
| 8.166 V and 1% | Immediate Bluetooth shutdown and restart request |
| 8.166 V and 2% or 5% | Restart request after ten one-minute callbacks in mode 0. No restart in the mode 4 test window. |
| 6.569 V or 6.741 V and 6% | No disconnect request |

I supplied those voltages. I haven’t measured a drop to 5.979 V on the repaired mug. The test shows how a mug displaying 100% could still shut down when lifted. It doesn’t establish that mine did.

Of the 66 cases, 18 requested an immediate restart, 6 requested one later and 42 stayed active. Those numbers depend on the inputs I chose. In the 28 cases that still had a connection, I simulated a link loss. Each time the application asked the radio to resume advertising with a connection filter.

## Finding the mug vs. reconnecting

The firmware checks seven slots for saved devices starting at `0x3DC00`. The first readback after programming had none. Later readbacks had one, including the snapshots on either side of the Sandstone model correction. I don’t know which device that was or what’s stored now.

With a saved device, the mug can show up in a scan while restricting which devices can connect. Blue pairing mode opens the connection filter. If a phone is already connected when you enter pairing mode, the application first asks to disconnect it. The [S110 header](https://github.com/Seeed-Studio/mbed_ble/blob/master/nRF51822/nordic/nrf-sdk/s110/ble_gap.h) defines the filter values.

That gives me a way to explain a visible mug that won’t connect. It still doesn’t explain why I have to keep pairing the same phone.

## Holding the button

[Ember’s reset instructions](https://support.ember.com/en-US/ember-mug-how-to-reset-1757480) describe blue, yellow and red, followed by a white pulse after release. I couldn’t get through that sequence on the original pack. I saw a red blink after replacing the battery and before erasing the controller. I can’t confirm a completed reset at any point.

I ran the same 66 button and startup scenarios twice, once with blank history and once with 369/238. The results matched in every pair. In the awake, off-coaster test, holding the button for 20 seconds got as far as pairing. On the coaster, the button handler ignored the initial press in the state I tested.

I could get blue to end with the button still down by simulating a [secured connection or completed setup](https://docs.nordicsemi.com/r/bundle/nrf5_sdk_v10.0.0/page/group_link_status_events.html?contentId=8i8SfiH668UzzC6~~7xlBA). An advertising-idle event also ended blue. Neither reproduced the full sequence I see on the mug.

A separate input produced a restart request with marker `0x74`. I don’t know what drives that input on the board. I tested every possible marker byte with the coaster signal on and off. Both `0x74` and `0x75` took the same startup path as zero. The original bootloader is missing, so I can’t say what a factory unit would do with those markers.

[Button and startup results](data/button_check.csv) · [Bluetooth and reset results](data/reset_bluetooth.csv)

## What I’d like to compare

If yours disconnects when you pick it up, does it keep heating? Does the percentage change suddenly? Does it reconnect if you put it right back on the charger without forgetting it first?

[Report what you observed](.github/ISSUE_TEMPLATE/mug-observation.md) · [Ember’s connection guide](https://support.ember.com/en-US/ember-mug-not-staying-connected-1757479)
