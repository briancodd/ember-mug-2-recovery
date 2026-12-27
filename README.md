# Why my Ember Mug 2 flashed yellow → green → red

**14 oz Sandstone · PCBA-1000077 · Firmware 406 · One mug**

I’d used this mug a few dozen times, then left it uncharged for over a year. The moment I put it back on the coaster, the light started cycling yellow, green, red. It kept doing that overnight. My phone couldn’t find it, and holding the button never got me through a factory reset.

A new battery got me back into pairing mode. That’s when the app first showed **6%**. It never got past that number with the battery swap alone. The same three colors kept repeating, even on a known-good coaster.

**I got the mug back to an indicated 100% and used it for coffee.** Bluetooth is still unreliable and the factory reset sequence still fails.

The most revealing experiment happened on my computer. I recovered the mug’s application from a second flash chip and got it to request those exact colors. The clue was four bytes at the end of three battery records.

[The 12 boot tests](EMULATION.md) · [How the history works](HISTORY.md) · [What the recovery changed](RECOVERY.md) · [Bluetooth and reset](BLUETOOTH.md)

## The four bytes

Each battery record ended in `01 71 00 EE`. The code that writes those records helped me decode two numbers, **369** and **238**. I tested each separately in an emulator. I kept the mug model and the simulated sensor readings the same.

| Lower field | Upper field | What the application requested in the emulator |
| ---: | ---: | --- |
| 0 | 0 | Voltage and current settings |
| 369 | 0 | A lower voltage setting and the same current setting |
| 0 | 238 | Yellow → green → red. Both settings skipped |
| 369 | 238 | Yellow → green → red. Both settings skipped |

**238 alone reproduced the warning.** The firmware kept running through its main loop in all 12 simulated boots. That matters because Ember support had described a firmware loop and offered a replacement. The lights alone can’t tell us whether the processor was restarting.

I then tried each upper value from 235 through 241. The pattern appeared at **236–240**. At 241 the ordinary requests returned. The writer I traced accepts new values only up to 240 and keeps the larger valid value. That could explain why a shorter charge or a battery swap wouldn’t make the warning go away. [Inspect the register requests for all 12 boots](data/emulation-runs.csv).

## What happened to the mug

| Stage | What I observed |
| --- | --- |
| Original battery after storage | Immediate flashing, no discovery, no confirmed reset. I couldn’t verify a battery percentage at this point. |
| Replacement battery | Pairing became possible. The app and Bluetooth readings showed 6%. A red blink during one hold didn’t establish a complete reset. |
| After rebuilding the internal firmware image | The app showed **8%** before I restored the model setting. It pictured a white mug. |
| After restoring the Sandstone model byte | I paired it with my Pixel 10, saw **100%** and used it for coffee. |
| Since then | I often have to forget and re-pair the mug, especially after lifting it off the coaster. A long press goes blue → my custom color → dark. The serial and version displays are wrong. |

The Ember application matched the external copy byte for byte. **The rest of the device changed.** Read protection prevented a backup of the original internal flash. The recovery replaced the Nordic system software, started with blank charge history and lost the factory bootloader and some device data. I can’t isolate which change got the mug past 6%.

> [!WARNING]
> This is a case study. Erasing the controller permanently cost me factory data. The model and history fields affect the charging requests. I haven’t verified actual current, cell balance, charge termination or thermal protection on the rebuilt mug. The 100% display establishes only what the app reported.

## Was this planned obsolescence?

I found no evidence of a cutoff after a fixed number of uses. The strongest clue is that **a simulated long charge produced the warning on the first recorded event**. The upper field behaves like the longest adjusted charge duration seen so far. The lower field can advance twice during a single placement. I still can’t reconcile 369 with the mug’s light use.

The warning started immediately, so that night’s long charge couldn’t have caused the first flashes. I don’t know when the recorded 238 was written, whether the original internal history still matched the records, or why Ember chose that range. [See the storage tests and alternative explanations](HISTORY.md).

## Help compare another mug

I’m looking for reports from **both working and affected Mug 2 owners**, especially after long storage. Did the colors start immediately? Could your phone find the mug? If it disconnected when lifted, did it keep heating, and did putting it back restore the connection?

[Use the observation template](.github/ISSUE_TEMPLATE/mug-observation.md) to open an issue. Ordinary observations are useful. No need to open the mug, reset it or deliberately drain the battery. Please leave out serial numbers, Bluetooth addresses, raw logs and firmware.

## Check the evidence

Run `python3 check_results.py` from this directory to check the comparisons against the [seven CSV files](data/README.md). This uses the Python standard library and needs no mug or firmware. The [optional offline experiments](replay/README.md) can rerun four tables with a matching, independently obtained application image.

This independent investigation covers one board and one application version. The repository contains no firmware, recovery image, device credentials or raw memory dumps.
