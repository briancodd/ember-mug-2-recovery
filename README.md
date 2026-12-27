# Ember Mug 2 Resurrection
## tldr - soldered leads to ember pcb and codex figured out how to create/upload the firmware without the "dont charge" flag set in memory
## everything after this summary is basically ai slop generated documentation, but there is great info! 

## summary: 

  -Ember mug 2 sat unused/uncharged for over a year. 
  -It wouldn't charge on the coaster or show any signs of life. no button press combo would wake it up or reset it (just cycled yellow - green - red)
  -Tried a known good coaster and no change.
  
  -Opened the mug with wrench straps and tore down everything i could
  -got a replacement battery pack to try, put everything back together
  -it would charge on the coaster briefly, and even pair, but it would not charge above 6%. it would glow red showing that it was charging, until it 6%, and the yellow -> green -> red sequence would resume (and stuck at 6%)
  
  -took it apart again
  -brought Codex into the mix and began deeper investigation
  -connected clip to u7 and dumped the flash to analyze 
  -found the original untouched firmware and 6 telemetry records
  -codex started emulating the mug using the circuit board's public data sheets and playing with the firmware until it figured out how the yellow - green - red sequence gets triggered and how to clear it
  -then it made a firmware image with that part of the memory cleared out, and it loaded the new firmware it created onto the mug
  -this fixed pairing and charging, but it showed a white mug (not the ceramic)
  -codex realized it used the base default model number in the firmware instead of my model number and created a new firmware. This worked!!
  -it charges and pairs and works in the app now!
  
  notes:
  -there are some screwy things that warrant more investigation. for example, long pressing the button doesn't get to factory reset anymore. 

  




# the rest of the docs are all AI generated/written - ignore any weirdness

## Ember Mug 2 charging failure and firmware analysis

My 14 oz Sandstone Ember Mug 2 was practically new. I’d used it a few dozen times and then left it uncharged for over a year. A dead battery would’ve made sense. What I couldn’t explain was why it still flashed yellow, green, red with a brand-new battery and a known-good coaster.

Ember support called it a firmware loop and offered to replace it. I wanted to know what was actually failing. This is what I found on board `PCBA-1000077` running firmware 406.

## What happened

With the original battery, the lights started cycling **as soon as I put it on the charger**. I left it there overnight. Same thing in the morning. It never became discoverable, and holding down the button on the bottom never got me through a factory reset.

I couldn’t get it into pairing mode until I replaced the battery. Once it paired, the app showed 6% and it wouldn’t go any higher.

I pulled the Ember application off the external flash chip (U7) and rebuilt the controller image around it. It got to 8% before I even corrected the model setting. The app eventually showed 100% and the mug heats coffee again.

I still have to forget it and re-pair it fairly often, usually when I take it off the charger. A long press goes blue, then my custom color, then dark. It never gets to blinking red.

## What triggered the three colors in firmware 406

Three battery records on U7 ended in the same four bytes, `01 71 00 EE`. The firmware stores two values there, 369 and 238. I ran the original application in an emulator and changed one value at a time.

| Lower field | Upper field | Voltage request | Current request | Yellow → green → red |
| ---: | ---: | --- | --- | --- |
| 0 | 0 | `0x2060` | `0x0600` | No |
| 369 | 0 | `0x2000` | `0x0600` | No |
| 0 | 238 | Skipped | Skipped | Yes |
| 369 | 238 | Skipped | Skipped | Yes |

**238 was enough to reproduce it.** The charging routine requests all three colors and returns before it sends the usual voltage and current settings. In all 12 simulated boots the application entered its main function once and ran through the loop 48 times.

The part I’d like Ember to explain is how the mug is supposed to recover. Values 236 through 240 trigger the warning. The code that updates this field keeps the highest valid value it’s seen, and the highest value it accepts is 240. Once it gets into that range, I haven’t found a way for a normal charge to get it back out.

[Charger register traces](EMULATION.md) · [All 12 simulated boots](data/emulation-runs.csv)

## Is there a cutoff after so many uses?

I got the warning on the first recorded charge in the emulator with an empty history. The upper number appears to track the longest adjusted charge time. The lower number can increment once during a charge and again when you take the mug off the coaster.

I still have no good explanation for 369 on a mug I’d barely used. I also don’t know when it recorded 238. The lights were already cycling before I left it on the charger overnight.

I can’t make a case for planned obsolescence from one mug. I would like to know what that limit is protecting against and whether Ember has a service procedure for it.

[What increments the count, what survives a restart and what I tried to rule out](HISTORY.md)

## What changed during recovery

The Ember application I put back matches the copy on U7 byte for byte. The Nordic controller was read-protected, so I couldn’t save the original internal flash. I changed the system software and started with blank charge history at the same time. I can’t isolate which change got it past 6%.

> [!WARNING]
> Erasing the controller cost me the factory bootloader and configuration data. The serial and version now display incorrectly. The model setting and charge history both affect what the firmware asks the charger to do. I haven’t verified actual current, cell balance, charge termination or thermal protection. The 100% reading came from the app.

[Board, memory map and recovery](RECOVERY.md) · [Bluetooth disconnects and factory reset](BLUETOOTH.md)

## Comparing other mugs

If yours sat unused for a long time, I’d like to know what it did the first time you put it back on the charger. A working Mug 2 of the same revision would be just as useful for comparison. If yours drops Bluetooth when you pick it up, does it keep heating?

[Open an issue](https://github.com/briancodd/ember-mug-2-reverse-engineering/issues/new?template=mug-observation.md) with what you’ve already observed. You don’t need to take anything apart. Please keep serial numbers, Bluetooth addresses, raw logs and firmware out of the issue.

## Test data

Run `python3 check_results.py` to check the comparisons against the [published CSVs](data/README.md). If you already have the matching application, you can [replay four experiments](replay/README.md). I’ve left the firmware, recovery image and raw dumps out of the repo.
