# Reproducing yellow → green → red in firmware 406

[Back to the case study](README.md) · [Charge history](HISTORY.md) · [Results index](data/README.md)

I wanted to know if my mug was rebooting every time the colors repeated. Could firmware 406 play all three colors, skip the usual charge requests, and go right back to its main loop?

**It could.** Changing just the upper 16 bits of a simulated history entry produced all three LED requests without another entry into the main function.

## Where I got the test values

Three records in my U7 dump ended in `01 71 00 EE`. The [record layout](HISTORY.md) gives two numbers, 369 and 238. With 238 in the upper half and 369 in the lower half, I had a word to try at the start of the journal, `0x00EE0171`.

I couldn’t read the original journal because the nRF51822 was read-protected. The best I could do was put that word into a fresh copy of the image and see if I got the same symptoms.

## How I set up each boot

I used Capstone to find the routines I wanted to watch, then ran the recovered Thumb code in Cortex-M0 mode with Python and Unicorn 2.1.4. I started each run with a fresh image.

| Emulated region | Initial contents |
| --- | --- |
| `0x00000–0x17FFF` | Nordic MBR and S110 Bluetooth stack |
| `0x18000–0x3190F` | Original 104,720-byte Ember application |
| `0x31C00–0x31FFF` | Erased journal page, with the test word at the start |
| `0x20000000–0x20003FFF` | 16 KiB of RAM prefilled with `0xA5` before startup |
| `0x100010D2` | Model byte `0xCD` or erased `0xFF` for the fallback test |

I loaded the stack pointer from address zero and the reset vector from address four. I didn’t have the factory bootloader. My Python code supplied clock events, timers, interrupts, flash completion events, ADC samples, and bus responses. I held P0.30 high to simulate what I think is the coaster signal.

I shortened the delays so I could get through the tests faster. That’s why I counted trips through the main loop instead of timing the LED flashes.

### The first snag was a write to address zero

One of my early runs stopped at `0x18380`. The firmware was trying to write a zero byte to address zero. I checked that instruction on my board with the debugger. It ran without a HardFault and the flash contents stayed the same.

I let the emulator skip that one instruction only when the address and value were both zero and the flash controller was in read-only mode. I left the application binary alone.

## Trying each half of the journal word on its own

For my first comparison I kept the model at `0xCD`. I followed the first call to `0x1CB64` and logged the raw words it passed to the SMBus helper at `0x1BCA0` for charger address `0x09`. A dash means I saw no request to that register during the call.

| Journal word | What changed | Voltage `0x15` | Current `0x14` | Three-color sequence |
| --- | --- | --- | --- | --- |
| `0xFFFFFFFF` | Erased, reader returns zero | `0x2060` | `0x0600` | No |
| `0x00000000` | Explicit zero | `0x2060` | `0x0600` | No |
| `0x00000171` | Lower field 369 only | `0x2000` | `0x0600` | No |
| `0x00EE0000` | Upper field 238 only | — | — | Yes |
| `0x00EE0171` | Both fields from telemetry | — | — | Yes |

369 by itself changed the voltage request. With 238 by itself, I got the colors and lost both requests. So I left 369 in the lower half and walked the upper half from 235 through 241.

At 235 I saw both writes. At **236, 237, 238, 239, and 240**, the LED routine got `0x316F8`, `0x316F0`, and `0x316F4` in order, and the writes disappeared. At **241** both writes came back.

## How I checked for reboots

I counted entries into `main()` at `0x23B20` and visits to `0x23B66` inside the loop. I stopped each run on the 48th visit. **All 12 runs entered `main()` exactly once**, including the runs that played the three colors. I checked the code and the first journal word afterward. Both still matched the bytes I started with in every run.

## What else I found

### Skipping a write and turning off the charger are different things

I saw writes to `0x12` and `0x3F` on both paths. When the requests to `0x15` and `0x14` disappeared, I still had no way to tell how much current would flow on the real board. The [datasheet for the suspected TI charger](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23) describes a separate control for charge inhibition.

### The model byte changed the current request

I compared the two blank-journal runs. With the model byte erased, the firmware picked profile 2400 and requested `0x0480`. With my mug’s original `0xCD`, it picked profile 3050 and requested `0x0600`. Both sent `0x2060` to the voltage register.

I also tested the charger routine on its own with fixed temperatures and simulated successful SMBus writes. At 20°C both profiles sent `0x0200` to the current register. At 25°C I got the two different requests above. I kept that test separate because the 12 full boots used synthetic ADC samples.

### The firmware tried to erase the same logs I’d used

I saw `D8 02 00 00` on the simulated SPI bus during every boot. I looked it up in the [Macronix command table](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17). It asks U7 to erase 64 KiB starting at `0x020000`, right where I found those six records. I logged the command and kept my dump intact. I couldn’t tell from the trace whether the physical chip ever completed that erase.

## What I still don’t know

I can explain how the firmware picked the three colors. I can’t say what put 238 in my logs, whether it counts battery cycles, or why the app showed exactly 6%. I also couldn’t test actual charging, cutoff, or thermal safety in the emulator.

## My test data

[All 12 runs are in this CSV](data/emulation-runs.csv). The full boot harness depends on the reconstructed system image and is outside this release. I left the register field blank whenever the firmware skipped a request. The LED column lists the color table pointers. A `1` in the last column means I saw the U7 erase command at least once during that boot.

SHA-256 of my copy of the Ember 406 application

`d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`
