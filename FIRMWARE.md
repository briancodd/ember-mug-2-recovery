# codex, what did you load onto the mug?

 **Nordic's standard startup firmware and Bluetooth stack, plus Ember's original application software.**

| Component | What we used |
|---|---|
| Nordic MBR | Official Nordic firmware |
| Bluetooth stack | Official Nordic S110 v8.0.0 |
| Ember application | Original, unmodified firmware 406 |
| Ember factory bootloader | Not recovered |
| Battery history | Reset to blank |
| Mug identity | Restored to Sandstone (`0xCD`) |

The distinction is that Nordic's MBR and Ember's factory bootloader are separate things. The MBR can start the application without a custom bootloader.

That's why your mug works, although future OTA firmware updates may no longer work.


# codex, how did u figure out how to assemble the firmware and oem components?  


The biggest clue was **where Ember's application expected to live in memory.**

When we extracted the firmware from U7, we discovered that Ember had only stored a copy of its application there. The other pieces required to boot the processor were missing.

Fortunately, Ember built its firmware using Nordic's existing software architecture.

## 1. How I figured it out

The first eight bytes of your extracted application were:

```hex
7C 3F 00 20 51 FE 02 00
```

Decoded as little-endian ARM addresses:

| Value | Meaning |
|---|---|
| `0x20003F7C` | Initial stack pointer in RAM |
| `0x0002FE51` | Reset vector — where execution begins |

The reset vector was particularly interesting. Your application was only 104,720 bytes long, yet it referenced executable code at an address well beyond that size.

That indicated the application expected to be loaded somewhere higher in flash.

When we mapped it at `0x18000`, the addresses lined up with the actual ARM instructions.

**That left exactly 96 KiB of missing firmware below Ember's application.**

Nordic's [official memory layout documentation](https://docs.nordicsemi.com/r/bundle/nrf5_sdk_v10.0.0/page/bledfu_memory.html) describes that exact arrangement for its S110 v8.0.0 Bluetooth stack.

## 2. What the three pieces actually do

### Nordic MBR — Master Boot Record

This is the first 4 KiB of firmware the processor encounters when it powers on.

It handles startup, interrupt forwarding, and coordination with the SoftDevice and an optional bootloader.

Think of it loosely as the BIOS on a computer.

### Nordic S110 v8.0.0 — SoftDevice

Nordic calls its precompiled Bluetooth software a **SoftDevice**.

It handles things like:

- Bluetooth advertising and pairing
- Bluetooth Low Energy communications
- Radio scheduling
- GATT services and characteristics
- Certain flash storage operations
- Interrupt and hardware resource management

Ember's engineers didn't have to implement all of Bluetooth themselves. Their application calls functions provided by Nordic's software.

### Ember Application — Firmware 406

This is the software Ember actually wrote to control the mug.

It handles:

- Battery charging decisions
- Heater control
- Temperature monitoring
- LED animations
- Battery history
- Mug identity and configuration
- Communication with the Ember app

This is the 104,720-byte binary we recovered from U7.

## 3. How everything fits together

The nRF51822 has 256 KiB of internal flash memory.

Our reconstructed image looked like this:

```text
0x00000  ┌─────────────────────────────┐
         │ Nordic MBR                  │
         │ 4 KiB                       │
0x01000  ├─────────────────────────────┤
         │ Nordic S110 v8.0.0          │
         │ Bluetooth SoftDevice        │
         │ 92 KiB                      │
0x18000  ├─────────────────────────────┤
         │                             │
         │ Original Ember Application  │
         │ Firmware 406                │
         │ 104,720 bytes               │
         │                             │
0x31910  ├─────────────────────────────┤
         │ Padding                     │
0x31C00  ├─────────────────────────────┤
         │ Battery History (blank)     │
0x32000  ├─────────────────────────────┤
         │ Additional data storage     │
0x33400  ├─────────────────────────────┤
         │ Configuration pages         │
0x34C00  ├─────────────────────────────┤
         │ Remaining flash             │
0x40000  └─────────────────────────────┘
```

Combining them meant assembling these separate pieces into a single Intel HEX file called `ember_recovery.hex`, with each piece located at the address the processor expected.

There was no recompilation of Ember's code.

## 4. How did we know S110 v8.0.0 would work?

Several pieces of evidence lined up.

- The application expected to start at `0x18000`.
- The Nordic system calls were consistent with that generation of SoftDevice.
- The firmware executed successfully in emulation.
- The physical mug subsequently booted, advertised over Bluetooth, and paired with your phone.

I also just rechecked your saved recovery image and physical flash readback.

| Verification | Result |
|---|---|
| SoftDevice size field at `0x3008` | `0x18000` |
| SoftDevice firmware ID at `0x300C` | `0x0064` |
| Nordic firmware ID mapping | [S110 v8.0.0](https://devzone.nordicsemi.com/f/nordic-q-a/6427/resolving-nrf-softdevice-version-vs-internal-version-s-fwid) |
| Recovered Ember application matches U7 | ✅ Byte-for-byte |
| Installed application matches recovery image | ✅ Byte-for-byte |
| Installed Nordic stack matches recovery image | ✅ Byte-for-byte |

We cannot establish with absolute certainty which SoftDevice version Ember originally installed because the original processor was read-protected. We did establish that this version was compatible with the functionality we tested.

## 5. Why this was such a lucky recovery

Had Ember stored only an encrypted update or a partial firmware patch on U7, this would have been considerably harder.

Instead, we had an intact application and publicly documented Nordic dependencies that fit its memory layout.

**We essentially rebuilt the software environment that Ember's original firmware needed to run, then gave it a fresh start with an empty battery-history journal.**

That's also why the mug still behaves like an Ember, connects to the official app, and retains its original functionality. It's still running Ember's code.