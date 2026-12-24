## Offline emulation of the Ember Mug 2 charging fault

**Firmware 406 can produce the yellow → green → red sequence without rebooting.** In an emulated boot, changing just the upper 16 bits of one journal entry was enough to trigger the sequence and skip the usual charger voltage and current requests. The application then returned to its main loop.

### Reconstructing the test case

Three records in the external U7 dump ended in `01 71 00 EE`. We interpreted those bytes as two fields, 369 and 238. Placing 238 in the upper half and 369 in the lower half gives the candidate internal word `0x00EE0171`. Read protection prevented us from reading the original internal journal before recovery. The experiment tests whether that reconstruction explains the symptoms.

We used Python and Unicorn 2.1.4 to execute the recovered ARM Thumb instructions in Cortex-M0 mode. Capstone helped identify the routines to trace. Every run started from a fresh memory image.

| Emulated region | Initial contents |
| --- | --- |
| `0x00000–0x17FFF` | Nordic MBR and S110 Bluetooth stack |
| `0x18000–0x3190F` | Original 104,720-byte Ember application |
| `0x31C00–0x31FFF` | Erased journal page, with the test word at the start |
| `0x20000000–0x20003FFF` | 16 KiB of RAM prefilled with `0xA5` before startup |
| `0x100010D2` | Model byte `0xCD` or erased `0xFF` for the fallback test |

We loaded the stack pointer and reset vector from addresses zero and four. The original factory bootloader was absent. The harness supplied clock events, timers, interrupt delivery, flash completion events, synthetic ADC samples and bus responses. It held P0.30 high to exercise the suspected coaster-present path. It also shortened delays. Loop counts describe execution progress, not elapsed time.

An early run stopped at `0x18380` on a byte store to address zero. The harness skipped that instruction when the target and data were zero and the flash controller was in read-only mode. In a separate debugger test on the board, the instruction completed without a HardFault or a change to flash. We left the application binary intact.

### Separating the two journal fields

We traced the first call to the charger routine at `0x1CB64`. The table shows raw words passed to the SMBus helper at `0x1BCA0` for the charger at address `0x09`. A dash means the firmware made no request to that register during the call.

| Journal word | What changed | Voltage `0x15` | Current `0x14` | Three-color sequence |
| --- | --- | --- | --- | --- |
| `0xFFFFFFFF` | Erased, reader returns zero | `0x2060` | `0x0600` | No |
| `0x00000000` | Explicit zero | `0x2060` | `0x0600` | No |
| `0x00000171` | Lower field 369 only | `0x2000` | `0x0600` | No |
| `0x00EE0000` | Upper field 238 only | — | — | Yes |
| `0x00EE0171` | Both fields from telemetry | — | — | Yes |

With the lower field fixed at 369, we tested every upper value from 235 through 241. **236, 237, 238, 239 and 240** triggered the sequence. Both adjacent values, 235 and 241, permitted the normal requests. The LED routine received the color table addresses `0x316F8`, `0x316F0` and `0x316F4` in that order.

All 12 runs entered `main()` at `0x23B20` once and reached the loop checkpoint at `0x23B66` 48 times, our stopping condition. The first journal word stayed unchanged. The code region matched its initial bytes after every run.

### What the emulator could and could not establish

- **Charger behavior.** Both paths sent setup words to registers `0x12` and `0x3F`. Skipping `0x15` and `0x14` does not establish that physical current fell to zero. The [TI charger datasheet](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23) describes charge inhibition separately.
- **Model selection.** With erased history, the fallback identity selected profile 2400 and requested `0x0480`. The original `0xCD` identity selected profile 3050 and requested `0x0600`. Both requested `0x2060` for voltage.
- **Temperature.** A separate routine-level test supplied fixed temperatures and simulated successful SMBus writes. At 20°C both profiles requested `0x0200`. At 25°C their initial requests differed as above. The boot tests used synthetic ADC samples, so these temperatures apply only to the separate test.
- **External flash.** All 12 runs emitted `D8 02 00 00` on simulated SPI. The [Macronix command table](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17) identifies a 64 KiB erase request covering the telemetry block at `0x020000`. The emulator recorded the command without changing the U7 dump. This trace cannot establish whether a physical erase completed.
- **Remaining questions.** The experiment explains the LED branch. It does not establish what originally produced 238, prove a battery cycle count, explain the separate 6% display rule, or validate real charging, cutoff or thermal safety.

[Download the 12-run results](emulation-runs.csv). Blank register fields indicate omitted requests. The LED column lists table pointers. The final column records whether the U7 erase command appeared anywhere during that run.

Application SHA-256 for firmware 406  
`d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`
