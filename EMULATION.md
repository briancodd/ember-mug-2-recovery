# Firmware 406 charger tests

[Overview](README.md) · [Charge history](HISTORY.md) · [Boot results](data/emulation-runs.csv)

Ember support described a firmware loop. I wanted to separate two things that look the same from outside the mug. The processor could be restarting, or the charging routine could be requesting the same three colors each time it runs.

I counted entries into `main()` at `0x23B20` and passes through the loop at `0x23B66`. Each of the 12 runs entered `main()` once and reached the loop 48 times, where I stopped the test. That includes every run that produced the warning. I don’t have a reset trace from the original board.

## Charger requests

I reconstructed `0x00EE0171` from the [three battery records on U7](HISTORY.md). The original internal journal was read-protected, so I tested the reconstructed word, each half separately, zero and an erased page.

I held the model at `0xCD` and logged the first call to `0x1CB64`. These are the raw words passed to the SMBus helper at `0x1BCA0` for device `0x09`. A dash means the routine returned without requesting that register.

| Journal word | Input | Voltage `0x15` | Current `0x14` | Yellow → green → red |
| --- | --- | --- | --- | --- |
| `0xFFFFFFFF` | Erased, reads as zero | `0x2060` | `0x0600` | No |
| `0x00000000` | Zero | `0x2060` | `0x0600` | No |
| `0x00000171` | Lower 369 | `0x2000` | `0x0600` | No |
| `0x00EE0000` | Upper 238 | — | — | Yes |
| `0x00EE0171` | Both | — | — | Yes |

With the lower field fixed at 369, I varied the upper field from 235 through 241. Both requests went through at 235 and 241. At 236 through 240 the LED routine received `0x316F8`, `0x316F0` and `0x316F4` in that order.

I supplied 241 manually. The [history writer](HISTORY.md) limits new values to 240. That distinction matters if you’re trying to work out whether another charge could clear the warning.

### Setup writes and charge inhibit

The application requested `0x3920` at register `0x12` and `0x0834` at `0x3F` on both paths. The warning skipped the next two requests. A separate temperature check explicitly sets charge inhibit by requesting `0x3921` at `0x12`. See the [TI BQ24725A register definitions](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23) for the suspected charger.

I traced calls to the bus helper in software. I didn’t capture traffic on the physical bus or measure current at the battery.

### Model and temperature

With an empty journal, the fallback model selected profile 2400 and requested `0x0480`. Sandstone selected profile 3050 and requested `0x0600`. Both requested `0x2060` for voltage.

I ran the charging routine separately with fixed temperatures and successful simulated bus writes. At 20°C both profiles requested `0x0200` for current. At 25°C they gave the two different values above. The full boots used simulated ADC samples.

## Emulator setup

I used Capstone for disassembly and Python with Unicorn 2.1.4 to run the Cortex-M0 Thumb code. Each run started with a fresh copy of the reconstructed image, the stack pointer from address zero and the reset vector from address four. The factory bootloader was missing.

| Address | Initial contents |
| --- | --- |
| `0x00000–0x17FFF` | Nordic MBR and S110 Bluetooth stack |
| `0x18000–0x3190F` | Original 104,720-byte Ember application |
| `0x31C00–0x31FFF` | Erased journal page with the test word in the first slot |
| `0x20000000–0x20003FFF` | 16 KiB RAM filled with `0xA5` |
| `0x100010D2` | `0xCD` for Sandstone or `0xFF` for the fallback test |

I held P0.30 high to simulate the coaster and supplied clock events, timers, interrupts, flash completions, ADC samples and bus responses. I shortened delays, so the traces can’t establish the timing of the flashes. The application bytes and first journal word stayed unchanged in all 12 runs.

Two details matter if you’re comparing traces.

- At `0x18380` the firmware tried to write a zero byte to address zero. On the board the instruction completed without a HardFault or a change to flash. The emulator skipped that instruction only with both address and value zero and the flash controller in read-only mode.
- Every boot issued `D8 02 00 00` on the simulated SPI bus. That’s a [64 KiB block erase](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17) starting at `0x020000`, where the six records were stored. I logged the request. I can’t confirm whether the physical chip completed an erase.

## Files

The [CSV](data/emulation-runs.csv) lists the register requests, LED pointers and loop counts. A 1 in the last column means the emulator saw the U7 erase command. The full boot test depends on the reconstructed system image. The [offline scripts](replay/README.md) run selected routines separately.

Application SHA-256

`d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`
