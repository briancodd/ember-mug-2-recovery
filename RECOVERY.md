# Ember Mug 2 board and firmware recovery

[Overview](README.md) · [Charger tests](EMULATION.md) · [Bluetooth and reset](BLUETOOTH.md)

I got the mug past 6% without changing a byte of Ember’s application. I did replace the Nordic system software and start with an empty charge history. I made both changes in the same rebuild, so I can’t separate their effects.

The part I couldn’t recover was the original internal flash. The nRF51822 was read-protected. U7 had a complete copy of the application, but it didn’t have the factory bootloader, the live charge history or all the factory settings.

## Hardware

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

I checked the pin assignments against [Nordic’s QFN48 pinout](https://cdn.sparkfun.com/datasheets/Wireless/Bluetooth/nRF51822_PS%20v3.1.pdf#page=11). I haven’t verified every connection on the board, particularly the analog inputs.

| Signal | GPIO or function | QFN48 pin | Evidence |
| --- | --- | ---: | --- |
| ACOK candidate | P0.30 | 3 | GPIO read at `0x1D2AC`. Driving the simulated input high reached the charging path. |
| BATT_TEMP candidate | P0.27 / AIN1 | 46 | ADC table at `0x308D4` and temperature calculation at `0x1B804` |
| Battery voltage | P0.03 / AIN4 | 7 | ADC table and voltage calculation at `0x1B840` |
| SCL | P0.23 | 42 | Pin selection at `0x30C94`, register write at `0x235F4` |
| SDA | P0.22 | 41 | Pin selection at `0x30C98`, register write at `0x235F8` |
| SWDIO | SWDIO / nRESET | 23 | Verified through the debugger |
| SWCLK | SWDCLK | 24 | Verified through the debugger |

The bus descriptor at `0x30CA4` selects TWI1 at `0x40004000`. The frequency word `0x01980000` at `0x30C9C` selects 100 kHz.

## External flash before recovery

I read U7 twice and compared the dumps. They matched. CRC-16 with polynomial `0x1021` and initial value `0xFFFF` gave `0x807C` for the first eight header bytes and `0x1CA0` for the application.

| U7 offset, inclusive | Finding |
| --- | --- |
| `0x000000–0x000009` | Header `10 99 01 00 A0 1C 96 01 7C 80`. The first four bytes encode 104,720 in little-endian order. The next two match CRC-16 `0x1CA0` with initial value `0xFFFF`. The pair `96 01` agrees with version 406. |
| `0x00000A–0x019919` | Raw application. Initial stack pointer `0x20003F7C`, reset vector `0x0002FE51`. |
| `0x01991A–0x01FFFF` | Erased padding. |
| `0x020000–0x020065` | Six records. Each starts with one length byte, followed by 8, 24, 24, 8, 8 or 24 bytes respectively. |
| `0x020066–0x0FFFFF` | All bytes read `FF`. |

The three 24-byte records contain the [charge history values](HISTORY.md). The SHA-256 of the application alone, starting at offset ten, is `d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`.

## Reconstructed internal flash

Before erasing anything, I tried reading the journal over Bluetooth. The request using selector `0x1B` came back with ATT error `0x03` (Write Not Permitted). I never established whether the request was complete or whether the journal could be read or cleared over Bluetooth.

| Internal address, inclusive | Contents before first boot |
| --- | --- |
| `0x00000–0x00FFF` | Nordic master boot record (MBR) |
| `0x01000–0x17FFF` | Nordic S110 8.0.0 SoftDevice in the recovery image, FWID `0x0064` |
| `0x18000–0x3190F` | Original Ember v406 application, 104,720 bytes |
| `0x31910–0x31BFF` | Erased padding |
| `0x31C00–0x31FFF` | Erased 1 KiB charge-history journal |
| `0x32000–0x333FF` | Erased |
| `0x33400–0x34BFF` | Configuration area. Only the page at `0x34400` contained initial data. |
| `0x34C00–0x3FFFF` | Erased |

Both initial readbacks matched this image. The application populated additional pages after boot. The user information configuration registers (UICR) are in a separate address space. I don’t know which Nordic stack shipped on this board.

## The model setting also changes the charging current request

I had the body ribbon disconnected on the bench. Once I reconnected it, the device at I²C address `0x48` responded again. The app showed a white mug at 8%. Mine is Sandstone.

The order matters here. The mug had already passed 6% before I touched the model byte.

The erased model field selected `0x02`. My pre-erase Bluetooth advertisement contained `0xCD`. Comparing the readbacks around the correction showed a single byte changed at `0x100010D2`, from `FF` to `CD`. All 256 KiB of internal flash matched, as did the other 255 bytes of UICR. I compared the two profiles with the same empty history and temperature.

| Model in the application | Profile | Current request at 25°C | Voltage request with empty history |
| --- | ---: | --- | --- |
| Fallback `0x02` | 2400 | `0x0480` | `0x2060` |
| Sandstone `0xCD` | 3050 | `0x0600` | `0x2060` |

I kept the raw register words because I couldn’t verify the current sense resistance or measure actual pack current. The apparent chip marking and register layout fit the [TI BQ24725A datasheet](https://www.ti.com/lit/ds/symlink/bq24725a.pdf). That identification is provisional.

## Missing factory data

- **Firmware version.** The original Bluetooth value was 406. The recovered code reads a version field at `0x3FC18`. The readback contains `0xFFFF` there, consistent with the new display of 65535 even though the application bytes match. The separate −1 suffix appeared before recovery too. Its meaning remains unclear.
- **Serial display.** The application copies 12 bytes from a factory field at `0x100010A4`. Those bytes were erased, consistent with repeated ÿ characters. A pre-erase capture has a plausible value, but I haven't verified it against the physical label.
- **Charge history.** The page was erased in the recovery image and still read blank at the last bench check with the battery disconnected. I have no corresponding read of the original page or of its current contents.

I haven’t verified factory calibration or future firmware updates without the original bootloader. I also haven’t measured cell balance, charge termination or thermal protection on this rebuild. I wouldn’t flash this image onto another mug.
