# Board notes and what changed during recovery

[Back to the case study](README.md) · [Emulation](EMULATION.md) · [Remaining faults](BLUETOOTH.md)

The most important limitation is that I changed several things at once. I recovered the Ember application from external storage. I never got a complete copy of the factory system. These notes describe the evidence I kept and the data I lost.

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

I compared the application and debugger observations with [Nordic’s QFN48 pinout](https://cdn.sparkfun.com/datasheets/Wireless/Bluetooth/nRF51822_PS%20v3.1.pdf#page=11). I haven’t traced every PCB connection. The analog assignments remain provisional.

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

Two reads of U7 matched. I worked on a copy. CRC-16 with polynomial `0x1021` and initial value `0xFFFF` gave `0x807C` for the first eight header bytes and `0x1CA0` for the application.

| U7 offset, inclusive | Finding |
| --- | --- |
| `0x000000–0x000009` | Header `10 99 01 00 A0 1C 96 01 7C 80`. The first four bytes encode 104,720 in little-endian order. The next two match CRC-16 `0x1CA0` with initial value `0xFFFF`. The pair `96 01` agrees with version 406. |
| `0x00000A–0x019919` | Raw application. Initial stack pointer `0x20003F7C`, reset vector `0x0002FE51`. |
| `0x01991A–0x01FFFF` | Erased padding. |
| `0x020000–0x020065` | Six records. Each starts with one length byte, followed by 8, 24, 24, 8, 8 or 24 bytes respectively. |
| `0x020066–0x0FFFFF` | All bytes read `FF`. |

The longer records are the source of the [two history fields](HISTORY.md). The image starts ten bytes into the chip. Its SHA-256 is `d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`.

## Internal flash after the erase

Read protection blocked the internal backup. I tried a Bluetooth request with selector `0x1B` and received ATT error `0x03`. I never confirmed a way to read or clear the journal over Bluetooth. When I erased the controller, I lost the original journal, bootloader and factory configuration.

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

This is how the image looked before the first boot. The application wrote to other data pages once it started. User information configuration registers (UICR) have their own address space.

The readbacks matched the reconstructed image. The original system stack version is unknown. The missing factory bootloader leaves future firmware updates unverified.

## Why the app showed a white mug

Reconnecting the body ribbon restored a response from the device at I²C address `0x48`. That solved a bench startup problem. I then saw 8% in the app while the model was still wrong.

The erased model field selected `0x02`. My pre-erase Bluetooth advertisement contained `0xCD`. Comparing the readbacks around the correction showed a single byte changed at `0x100010D2`, from `FF` to `CD`. All 256 KiB of internal flash matched, as did the other 255 bytes of UICR. The model changes the charge profile as well as the mug picture.

| Model in the application | Profile | Current request at 25°C | Voltage request with empty history |
| --- | ---: | --- | --- |
| Fallback `0x02` | 2400 | `0x0480` | `0x2060` |
| Sandstone `0xCD` | 3050 | `0x0600` | `0x2060` |

I kept the raw register words because I couldn’t verify the current sense resistance or measure actual pack current. The apparent chip marking and register layout fit the [TI BQ24725A datasheet](https://www.ti.com/lit/ds/symlink/bq24725a.pdf). That identification is provisional.

## What the erase left behind

- **Firmware version.** The original Bluetooth value was 406. The recovered code reads a version field at `0x3FC18`. The readback contains `0xFFFF` there, consistent with the new display of 65535 even though the application bytes match. The separate −1 suffix appeared before recovery too. Its meaning remains unclear.
- **Serial display.** The application copies 12 bytes from a factory field at `0x100010A4`. Those bytes were erased, consistent with repeated ÿ characters. A pre-erase capture has a plausible value, but I haven't verified it against the physical label.
- **Charge history.** The page was erased in the recovery image and still read blank at the last bench check with the battery disconnected. I have no corresponding read of the original page or of its current contents.

I wouldn’t use this image as a repair recipe for a second mug. Even a successful boot leaves important questions about calibration, charging behavior, device identity and future updates.
