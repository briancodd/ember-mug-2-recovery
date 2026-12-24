# Ember Mug 2 (PCBA-1000077) — Charging lockout and firmware recovery

Our 14 oz Sandstone Ember Mug 2 paired with a phone but stopped at 6% battery and cycled **yellow → green → red** on the coaster. A replacement battery and repeated factory resets left the symptoms unchanged.

**Recovery result.** The owner paired the mug with the Ember app on a Pixel 10, charged it to **100%** and used it for coffee. The previous 6% ceiling did not recur during that charge.

We reproduced the LED sequence in firmware 406 by changing one field in an emulated flash journal. The application recovered from external flash matched the installed application byte for byte.

The experiment identifies the software branch that produces the colors. What originally set the journal value, why the app reported 6%, and whether the rebuilt mug can charge safely remain open questions.

[Emulation method and limitations](EMULATION.md) · [12-run results](emulation-runs.csv)

> [!WARNING]
> This is a case study of one board. A full erase destroys the original internal flash and user configuration. Keep the lithium-ion pack at J1 disconnected during programming and initial bring-up. We could not verify the factory calibration, the charge-sense resistor, the pack’s permitted charge current or physical charge termination. Successful pairing and a supervised first charge cannot establish safe operation.

## The evidence in external flash

We compared two independent 1 MiB dumps of the Macronix flash at U7, retained a read-only backup and analyzed a working copy. The ten-byte header and valid Cortex-M0 vector table gave us a way to extract the application without decompression or decryption.

| U7 offset, inclusive | Finding |
| --- | --- |
| `0x000000–0x000009` | Header `10 99 01 00 A0 1C 96 01 7C 80`. The first four bytes encode 104,720 in little-endian order. The next two match CRC-16 `0x1CA0` with initial value `0xFFFF`. The pair `96 01` agrees with version 406. |
| `0x00000A–0x019919` | Raw application. Initial stack pointer `0x20003F7C`, reset vector `0x0002FE51`. |
| `0x01991A–0x01FFFF` | Erased padding. |
| `0x020000–0x020065` | Six records. Each starts with one length byte, followed by 8, 24, 24, 8, 8 or 24 bytes respectively. |
| `0x020066–0x0FFFFF` | All bytes read `FF`. |

All three long records ended in `01 71 00 EE`. We interpreted the two fields as 369 and 238. Placing 238 in the upper halfword and 369 in the lower gives the **candidate internal word `0x00EE0171`**. The original processor was read-protected, so we could not independently read that word from internal flash before erasing it.

## Reproducing the fault offline

### From reset to the charger routine

We used Capstone to trace Thumb instructions and Python with Unicorn to execute them in Cortex-M0 mode. We loaded a Nordic MBR and S110 stack below `0x18000`, placed the unchanged Ember application at `0x18000` and started from the reset vector. Each run used fresh RAM, simulated hardware events and a selected journal word. We held simulated P0.30 high to exercise the suspected coaster-present path.

The test harness supplied clock, interrupt, ADC, flash and bus behavior. It shortened delays and handled a store to address zero separately. Those choices let us test control flow. The emulator did not reproduce a physical charger, battery, radio or wall-clock timing.

| Checkpoint | What we traced |
| --- | --- |
| `0x23B20` and `0x23B66` | Application entry and main-loop visits |
| `0x2F7A4` | Reads the journal through the pointer at `0x20003408`. Treats an erased word as zero. |
| `0x1CB18` | Selects a voltage target from the lower halfword |
| `0x2F978` and `0x1CB64` | Read and test the upper halfword before this routine’s temperature checks |
| `0x1ADF0` | LED requests, identified by the color table pointers |
| `0x1BCA0` | SMBus destination, register and requested 16-bit word |

### Isolating the two fields

The most useful comparison was between **238 alone** and **369 alone**. We kept the model byte at `0xCD` and held the simulated inputs constant. The table shows the first charger decision in each run.

| Journal word | Upper | Lower | Voltage register `0x15` | Current register `0x14` | LED sequence |
| --- | ---: | ---: | --- | --- | --- |
| `0xFFFFFFFF` | 0 | 0 | `0x2060` | `0x0600` | No |
| `0x00000000` | 0 | 0 | `0x2060` | `0x0600` | No |
| `0x00000171` | 0 | 369 | `0x2000` | `0x0600` | No |
| `0x00EE0000` | 238 | 0 | Skipped | Skipped | Yellow → green → red |
| `0x00EE0171` | 238 | 369 | Skipped | Skipped | Yellow → green → red |

For the erased word, the reader returned zero. The emulated flash word remained erased.

We then fixed the lower field at 369 and tested every upper value from 235 through 241. **236, 237, 238, 239 and 240** triggered the sequence. Both 235 and 241 allowed the normal requests. The three LED calls used `0x316F8`, `0x316F0` and `0x316F4` in that order.

Across all 12 boots, the application entered `main()` once per run and reached the loop checkpoint 48 times per run. We deliberately stopped there. The first journal word remained unchanged. The sequence can therefore occur without the MCU rebooting. The traces do not rule out unrelated resets on the physical board.

### What “lockout” means here

The firmware sent setup words `0x3920` to register `0x12` and `0x0834` to register `0x3F` in both cases. The fault branch skipped the later voltage and current requests. **A skipped write does not prove that an already-running charger stopped.** A separate temperature-monitoring path calls `0x1BCF8` to request explicit inhibition with `0x3921` in register `0x12`.

The voltage logic caps both cases at 8.192 V at 20°C. At 25°C, blank history selects 8.288 V and a lower field of 369 selects 8.192 V. The 96 mV difference applies to the warmer branch when the upper field permits the write.

### Two startup observations

- **Watchdog initialization.** At `0x18380`, the instruction `strb r6, [r4]` attempted to store zero at address zero. The emulator skipped that instruction under those conditions with flash writes disabled. On this board, the debugger showed that execution continued without a HardFault or a change to flash. The precise SDK revision and C function name are unconfirmed.
- **U7 telemetry.** All 12 simulated boots emitted `D8 02 00 00`, a [64 KiB block erase request](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17) covering the U7 log area beginning at `0x020000`. We recorded the request without changing the dump. Whether the physical flash completed an erase during startup remains unknown.

## Recovery on the physical board

The attempted Bluetooth query for selector `0x1B` returned ATT `0x03` (Write Not Permitted). That response alone does not establish why the request failed. We found no verified Bluetooth command to clear the journal.

The nRF51822’s original `RBPCONF` setting blocked a full internal backup. Restoring debug access on this unit involved a destructive erase. We rebuilt the surrounding firmware from the recovered application and a compatible Nordic stack. We did not recover the original factory bootloader, all provisioning fields or a verified factory update path.

### Initial 256 KiB flash image

| Internal address, inclusive | Contents before first boot |
| --- | --- |
| `0x00000–0x00FFF` | Nordic master boot record (MBR) |
| `0x01000–0x17FFF` | Nordic S110 8.0.0 SoftDevice in the recovery image, [FWID 0x0064](https://devzone.nordicsemi.com/f/nordic-q-a/6427/resolving-nrf-softdevice-version-vs-internal-version-s-fwid) |
| `0x18000–0x3190F` | Original Ember v406 application, 104,720 bytes |
| `0x31910–0x31BFF` | Erased padding |
| `0x31C00–0x31FFF` | Erased 1 KiB charge-history journal |
| `0x32000–0x333FF` | Erased |
| `0x33400–0x34BFF` | Configuration area. Only the page at `0x34400` contained initial data. |
| `0x34C00–0x3FFFF` | Erased |

These ranges describe the initial image. The application wrote other data pages after startup. The user information configuration registers (UICR) occupy a separate address space.

### Restoring the Sandstone model

With the mug-body ribbon disconnected we saw an I²C device at `0x48` fail to respond. After reconnecting the ribbon, the mug paired and the app showed a white model. The erased model byte selected the default identity `0x02`.

A pre-recovery Bluetooth advertisement recorded `0xCD`. We tested that identity in RAM first. The permanent update changed one byte of the aligned UICR word at `0x100010D0`. The byte at `0x100010D2` went from `FF` to `CD`. The other 255 UICR bytes and all 256 KiB of internal flash matched immediately before and after this separate identity update.

| Identity | Firmware profile | Initial current word at 25°C | Assuming 10 mΩ | Assuming 20 mΩ | Voltage with blank history |
| --- | ---: | --- | ---: | ---: | ---: |
| Default `0x02` | 2400 | `0x0480` | 1.152 A | 0.576 A | 8.288 V |
| Sandstone `0xCD` | 3050 | `0x0600` | 1.536 A | 0.768 A | 8.288 V |

The profile numbers are internal values. The currents are calculated setpoints using the [BQ24725A register definitions](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23). The actual sense resistance, hardware limits and current into the pack remain unmeasured.

## Hardware reference

| Component | Identification |
| --- | --- |
| Mainboard | `PCBA-1000077`, PCB marking `PCB-1000981-J` |
| MCU | Nordic nRF51822, QFN48 |
| External flash | U7, Macronix MX25V8035F, 1 MiB |
| Battery connector | J1, black six-pin connector on the component side |
| Charger | Likely TI BQ24725A. The apparent `BQ25A` marking and command set agree. Seven-bit SMBus address `0x09`. |
| Sense resistor | R10 is a candidate. Its routing and value need electrical verification. |
| Replacement pack | Cameron Sino CS-EMB200SL, 2S1P, 7.4 V nominal, 3,500 mAh, 25.90 Wh |
| Debugger | SEGGER J-Link EDU Mini and Adafruit SWD breakout |

### Firmware-derived pinout and verified SWD connections

We compared firmware configuration with the [Nordic QFN48 pinout](https://docs-be.nordicsemi.com/bundle/nRF51-Series/raw/resource/enus/nRF51822_PS_v3.4.pdf?save_local=true#page=12) and [nRF51 register definitions](https://docs-be.nordicsemi.com/bundle/nRF51-Series/raw/resource/enus/nRF51_RM_v2.1.pdf). We did not continuity-test every board net.

| Signal | GPIO or function | QFN48 pin | Evidence |
| --- | --- | ---: | --- |
| ACOK candidate | P0.30 | 3 | GPIO read at `0x1D2AC`. Driving the simulated input high reached the charging path. |
| BATT_TEMP candidate | P0.27 / AIN1 | 46 | ADC table at `0x308D4` and temperature calculation at `0x1B804` |
| Battery voltage | P0.03 / AIN4 | 7 | ADC table and voltage calculation at `0x1B840` |
| SCL | P0.23 | 42 | Pin selection at `0x30C94`, register write at `0x235F4` |
| SDA | P0.22 | 41 | Pin selection at `0x30C98`, register write at `0x235F8` |
| SWDIO | SWDIO / nRESET | 23 | Verified through the debugger |
| SWCLK | SWDCLK | 24 | Verified through the debugger |

The bus descriptor at `0x30CA4` selects TWI1 at `0x40004000`. The frequency word `0x01980000` at `0x30C9C` selects 100 kHz. The SWD breakout used the board’s labeled 3V4 pad for VTref, GND for ground, SWDIO for SWIO and SWCLK for CLK. The board had its own bench supply.

## What we verified

- [x] The application extracted from U7 matched the recovered internal application byte for byte.
- [x] After reset, the board advertised as **Ember Ceramic Mug** with manufacturer bytes `C1 03 CD`. RAM held profile 3050.
- [x] At the last battery-disconnected bench check, the live pointer selected `0x31C00` and the entire 1 KiB page still read `FF`.
- [x] The owner paired the recovered mug with the Ember app on a Pixel 10.
- [x] The owner confirmed that the mug charged to **100%** and worked for coffee.

The 8% reading came from an earlier test. The later full charge confirms that this unit charged past 6%. We did not independently measure usable capacity, cell balance, charge termination or long-term thermal behavior. The original cause and meaning of the stored value 238 remain unresolved.

## File integrity

These SHA-256 digests identify the inputs. This documentation package contains no firmware binaries, raw dumps, Bluetooth addresses or serial numbers.

| Input | SHA-256 |
| --- | --- |
| U7 dump | `348190ab2684b40425c4d11adde4f1f5087b3bf80b942f44ab7ba241c7632dd9` |
| Ember application | `d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873` |
