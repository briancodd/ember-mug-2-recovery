# Firmware 406 charger tests

[Overview](README.md) · [Charge history](HISTORY.md) · [Boot results](data/emulation-runs.csv)

All [12 simulated boots](data/emulation-runs.csv) entered `main()` at `0x23B20` once and reached the loop at `0x23B66` 48 times before the test stopped. The warning appeared without a reboot. I have no reset trace from the original board.

## Charger requests

For model `0xCD`, I varied the [journal word](HISTORY.md) and traced the first call to `0x1CB64`. The table shows raw requests to the SMBus helper at `0x1BCA0` for device `0x09`. A dash means no request.

| Journal word | Input | Voltage `0x15` | Current `0x14` | Yellow → green → red |
| --- | --- | --- | --- | --- |
| `0xFFFFFFFF` | Erased, reads as zero | `0x2060` | `0x0600` | No |
| `0x00000000` | Zero | `0x2060` | `0x0600` | No |
| `0x00000171` | Lower 369 | `0x2000` | `0x0600` | No |
| `0x00EE0000` | Upper 238 | — | — | Yes |
| `0x00EE0171` | Both | — | — | Yes |

With the lower field at 369, upper values **236–240** triggered yellow → green → red (LED pointers `0x316F8`, `0x316F0`, `0x316F4`) and skipped both requests. Values 235 and 241 allowed both. I supplied 241 manually because the history writer stops at 240.

Both paths requested `0x3920` at register `0x12` and `0x0834` at `0x3F`. A separate temperature check requested `0x3921` at `0x12`, setting charge inhibit on the suspected [TI BQ24725A](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23). The traces only cover software calls. I didn’t measure bus traffic or pack current.

In separate tests with an empty journal and successful simulated writes, both [model profiles](RECOVERY.md#model-setting) requested `0x0200` at 20°C. At 25°C the fallback profile requested `0x0480` and Sandstone requested `0x0600`.

## Emulator setup

I disassembled the application with Capstone and ran the Cortex-M0 Thumb code in Unicorn 2.1.4. Each boot used a fresh image without the factory bootloader, loading the stack pointer from address zero and the reset vector from address four.

| Address | Initial contents |
| --- | --- |
| `0x00000–0x17FFF` | Nordic MBR and S110 Bluetooth stack |
| `0x18000–0x3190F` | Original 104,720-byte Ember application |
| `0x31C00–0x31FFF` | Erased journal page with the test word in the first slot |
| `0x20000000–0x20003FFF` | 16 KiB RAM filled with `0xA5` |
| `0x100010D2` | `0xCD` for Sandstone or `0xFF` for the fallback test |

I held P0.30 high to simulate the coaster and supplied clock events, timers, interrupts, flash completions, ADC samples and bus responses. I shortened delays, so the traces can’t establish the timing of the flashes. The application bytes and first journal word stayed unchanged in all 12 runs.

- At `0x18380` the firmware tried to write a zero byte to address zero. On the board the instruction completed without a HardFault or a change to flash. The emulator skipped that instruction only with both address and value zero and the flash controller in read-only mode.
- Every boot issued `D8 02 00 00` on the simulated SPI bus. That’s a [64 KiB block erase](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17) starting at `0x020000`, where the six records were stored. I logged the request. I can’t confirm whether the physical chip completed an erase.

The last CSV column flags the U7 erase request. The [offline scripts](replay/README.md) run selected routines. Full boots require the reconstructed system image.
