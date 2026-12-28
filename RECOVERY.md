# Ember Mug 2 board and firmware recovery

[Overview](README.md) · [Charger tests](EMULATION.md) · [Charge history](HISTORY.md)

U7 held the complete Ember application. Read protection on the nRF51822 prevented me from backing up the factory bootloader, live journal and settings. I replaced the Nordic software and cleared the journal in the same rebuild. The Ember application stayed byte-for-byte identical.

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

Pin numbers follow [Nordic’s QFN48 pinout](https://cdn.sparkfun.com/datasheets/Wireless/Bluetooth/nRF51822_PS%20v3.1.pdf#page=11). Analog connections remain unverified.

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

Two U7 dumps matched. CRC-16 (polynomial `0x1021`, initial value `0xFFFF`) gave `0x807C` for the first eight header bytes and `0x1CA0` for the application.

| U7 offset, inclusive | Finding |
| --- | --- |
| `0x000000–0x000009` | Header `10 99 01 00 A0 1C 96 01 7C 80`. Little-endian fields encode length 104,720, application CRC, version 406 and header CRC. |
| `0x00000A–0x019919` | Raw application. Initial stack pointer `0x20003F7C`, reset vector `0x0002FE51`. |
| `0x01991A–0x01FFFF` | Erased padding. |
| `0x020000–0x020065` | Six records. Each starts with one length byte, followed by 8, 24, 24, 8, 8 or 24 bytes respectively. |
| `0x020066–0x0FFFFF` | All bytes read `FF`. |

The three 24-byte records contain the [charge history values](HISTORY.md). The SHA-256 of the application alone, starting at offset ten, is `d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873`.

## Reconstructed internal flash

Before erasure, a Bluetooth request for the journal with selector `0x1B` returned ATT error `0x03` (Write Not Permitted). Bluetooth access to the journal remains unconfirmed.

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

Both initial readbacks matched the image. The application populated additional pages after boot. The original Nordic stack version is unknown.

## Model setting

Reconnecting the body ribbon restored the I²C response at `0x48`. The app showed a white mug at **8%**, already past 6% before the model correction.

The erased model byte selected the fallback profile. I restored `0xCD` from the original Bluetooth advertisement. Only the model byte at `0x100010D2` changed (`FF` → `CD`). The other 255 bytes of the user information configuration registers (UICR) and all 256 KiB of internal flash matched.

| Model in the application | Profile | Current request at 25°C | Voltage request with empty history |
| --- | ---: | --- | --- |
| Fallback `0x02` | 2400 | `0x0480` | `0x2060` |
| Sandstone `0xCD` | 3050 | `0x0600` | `0x2060` |

These are [simulated register requests](EMULATION.md). The [charger identification](https://www.ti.com/lit/ds/symlink/bq24725a.pdf) and sense resistance remain unverified.

## Missing factory data

- **Version** changed from 406 to 65535. The field at `0x3FC18` reads `0xFFFF`. The unexplained −1 suffix predates recovery.
- **Serial number** displays repeated ÿ characters. The 12 bytes at `0x100010A4` were erased. A possible original value remains unverified.
- **Charge history** was blank at the last bench check with the battery disconnected. Original and current contents are unknown.

Factory calibration, future updates without the bootloader, cell balance, charge termination and thermal protection remain unverified. I wouldn’t flash this image onto another mug.
