# codex prompt:  "can u step by step tell me how the mug diagnosis and fix went?"


We essentially brought back a dead Ember Mug 2 by recovering its original software, reverse engineering its charging logic, and rebuilding the firmware environment on its main processor.

Here's how the whole thing unfolded.

## 1. The original failure

Your 14 oz Sandstone Ember Mug 2 had only been used a few dozen times before sitting uncharged for over a year.

When you tried using it again:

- It immediately cycled yellow → green → red on the charger.
- Leaving it charging overnight accomplished nothing.
- A different charging coaster made no difference.
- Holding the power button never completed a factory reset.
- It was completely undiscoverable over Bluetooth.

Ember support diagnosed a firmware loop and offered to replace it.

## 2. We replaced the battery

You opened the mug using strap wrenches and installed a Cameron Sino CS-EMB200SL replacement battery.

That partially revived it.

| Function | Original battery | Replacement battery |
|---|---|---|
| Powers up normally | No | Yes |
| Bluetooth pairing | No | Yes |
| Battery reading | Unavailable | 6% |
| Charges successfully | No | No |
| Three-color warning | Yes | Yes |

This was our first indication that there was a second problem beyond the battery.

## 3. We identified the electronics

We examined the circuit board and identified the major components.

| Component | Purpose |
|---|---|
| Nordic nRF51822 | Main processor and Bluetooth |
| Macronix MX25V8035F (U7) | External 1 MB flash memory |
| Likely TI BQ24725A | Battery charging controller |
| SWD test pads | Processor programming and debugging |
| TP14 | Suspected serial communication point |

We initially attempted to capture diagnostic output using a CP2102 USB-to-serial adapter. We tested multiple baud rates but received nothing useful.

## 4. We extracted the original firmware

**December 3–4**

You connected a CH341A programmer and SOIC clip directly to the U7 flash chip.

We dumped its contents twice and verified that the copies were identical.

Inside, we discovered:

- A complete copy of Ember's application firmware.
- Firmware version 406.
- 104,720 bytes of executable application code.
- Six stored telemetry records.
- Three battery-related records.

Both firmware checksums passed.

This was the breakthrough that made recovery possible.

## 5. We discovered the suspicious battery history

The three battery records contained the following values.

| Record | Pack voltage | Battery reported | History fields |
|---|---:|---:|---:|
| 1 | 6.741 V | 6% | 369 / 238 |
| 2 | 5.898 V | 6% | 369 / 238 |
| 3 | 6.769 V | 6% | 369 / 238 |

Every record contained the same four trailing bytes.

`01 71 00 EE`

We decoded those into two numbers, **369 and 238**.

We then started tracing where the firmware used them.

## 6. We found the actual three-color warning logic

We disassembled the ARM firmware and traced its charging routines.

Inside the application, we discovered a condition that effectively behaved like this:

```text
Read stored charging history

If upper history value is between 236 and 240:
    Display yellow
    Display green
    Display red
    Skip normal charger configuration
    Return

Otherwise:
    Request charging voltage
    Request charging current
```

Your recorded value was **238**, directly inside that range.

That matched your exact symptoms.

## 7. We proved it through firmware emulation

Before programming anything, we ran the recovered Ember application in a Unicorn ARM emulator on your Mac.

We supplied different charging-history values and observed what the original firmware requested.

| History value | Yellow/green/red | Charging requests |
|---|---|---|
| Blank | No | Yes |
| 0 | No | Yes |
| 124 | No | Yes |
| 235 | No | Yes |
| 236 | Yes | No |
| 237 | Yes | No |
| **238** | **Yes** | **No** |
| 239 | Yes | No |
| 240 | Yes | No |
| 241 | No | Yes |

We reproduced the failure using Ember's own code.

We also established that the three-color sequence could occur while the processor continued running normally. A continuous reboot loop wasn't necessary to produce it.

## 8. We connected directly to the processor

**December 13–23**

You purchased the SEGGER J-Link EDU Mini and soldered leads onto the circuit board's SWD connections.

We established communication with the Nordic processor and confirmed approximately 3.3 V at the debug interface.

Unfortunately, the original processor had readback protection enabled.

That prevented us from backing up the internal firmware, factory bootloader, settings and live charging journal.

We therefore had to reconstruct the software environment using the application recovered from U7.

## 9. We rebuilt the firmware

The external flash contained Ember's application, but several other components were required for it to run.

We worked out the expected memory layout and assembled a reconstructed 256 KB firmware image.

```text
0x00000   Nordic master boot record
0x01000   Nordic S110 Bluetooth stack
0x18000   Original Ember firmware 406
0x31C00   Blank charging history
0x32000   Configuration storage
```

We used Nordic's standard S110 version 8.0.0 Bluetooth stack. The original factory stack version remains unknown.

**We did not modify a single byte of Ember's application code.**

## 10. We programmed the mug

**December 23**

We erased the protected internal processor memory and programmed the reconstructed image through the J-Link.

We then read it back twice and verified it against the image we had built.

During bench testing, we encountered an additional startup issue because the body ribbon cable was disconnected. Reconnecting it restored communication with an internal peripheral.

The mug started up and connected.

**You saw 8%.**

That was the first confirmed reading above the previous 6% ceiling.

## 11. We restored its model identity

Initially, the app identified your Sandstone mug as a white mug.

We discovered that the erased configuration caused the firmware to select a fallback battery profile.

Fortunately, we had previously captured its original Bluetooth identity.

We restored the model byte `0xCD`.

| Setting | Before correction | After correction |
|---|---|---|
| Mug identity | White fallback | Sandstone |
| Battery profile | 2400 | 3050 |
| Simulated current request at 25°C | `0x0480` | `0x0600` |

This established that the model identification also affects charging behavior.

## 12. The mug worked again

You subsequently confirmed that it:

- Charged to an indicated 100%.
- Paired with your Pixel.
- Heated coffee.
- Maintained temperature.
- Operated away from the charging coaster.
- Stopped displaying the original three-color warning.

## 13. We investigated why it happened

**December 24–27**

We continued reverse engineering the charging-history calculations.

Our best interpretation is:

- **369** counts qualifying charging-history updates. One charging session can increment it more than once.
- **238** appears to represent the longest adjusted charging duration, potentially measured in minutes.

We simulated prolonged charging sessions and successfully generated a value of 238 from an initially blank history.

More importantly, we discovered that the firmware retains the higher qualifying historical value.

Once it reaches 238, an ordinary shorter charge doesn't lower it.

That creates the possibility of a persistent charging lockout.

## 14. We reconnected the debugger to verify the repair

On December 27, we took two fresh backups of the working mug.

Its new charging history contained:

| Entry | History value |
|---|---:|
| 1 | 2 |
| 2 | 2 |
| 3 | 2 |
| 4 | 51 |
| 5 | 124 |
| 6 | 124 |
| 7 | 124 |
| 8 | 124 |

The latest value was **124**, comfortably outside the warning range.

We also confirmed that the application remained byte-for-byte identical to the original Ember application recovered from U7.

---

# So what actually fixed it?

My best assessment is that there were two overlapping problems.

**First, the original battery had likely deteriorated during prolonged storage.** Replacing it restored normal startup and Bluetooth functionality.

**Second, the stored charging history was consistent with a persistent firmware warning that prevented normal charging requests.** Rebuilding the processor's software with a blank charging journal eliminated that condition.

Because we replaced several software components simultaneously, we cannot prove that clearing the journal alone would have fixed everything.

## Was it planned obsolescence?

We found a genuine firmware mechanism capable of persistently disabling normal charging behavior.

We demonstrated that mechanism experimentally.

We haven't established whether Ember intended it as a battery safety precaution, an engineering oversight, or deliberate product retirement. We also haven't established exactly how your original mug reached 238.

## What's still unresolved?

- The original factory bootloader was lost.
- Some serial number and firmware version metadata are missing.
- Factory reset and future over-the-air updates remain unverified.
- Actual charging current, cell balance and thermal protection haven't been independently validated.

**The remarkable part is that we recovered a functioning mug using its own original application software, without needing Ember's source code or a replacement motherboard.**

All our detailed findings are preserved locally in the [full evidence review](</Users/bcodd/ember_analysis/Ember_Mug_2_Evidence_Review.md>) and [firmware recovery documentation](</Users/bcodd/ember_analysis/ember-mug-2-docs/RECOVERY.md>).
