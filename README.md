# How I got my Ember Mug 2 past 6%

My 14 oz Sandstone Ember Mug 2 paired with my phone just fine. But every time I put it on the coaster, the LED looped through **yellow → green → red** and the battery would get to 6% and stop.

I factory reset it more times than I care to admit. Then I put in a brand-new battery. **Same 6%.**

I ended up pulling a copy of the Ember application off a little flash chip on the board, running it in an emulator, and rebuilding the firmware around it. I got the mug back to **100%** and had my coffee. I didn’t change a single byte of Ember’s application.

I figured out how to make firmware 406 play those three colors on demand. I still don’t know why the app landed on exactly 6%, or how my mug got into that state in the first place.

[How I ran the emulator](EMULATION.md) · [Results from all 12 boots](emulation-runs.csv)

> [!WARNING]
> I did this on one board (`PCBA-1000077`). A full erase wipes the original internal flash and user configuration. Keep the lithium-ion pack at J1 disconnected during programming and initial bring-up. I couldn’t verify the factory calibration, the charge-sense resistor, the pack’s permitted charge current, or when the charger actually cut off. Seeing 100% in the app doesn’t tell me whether it’s safe to charge.

## What I found on U7

The Nordic chip was read-protected, but the board also had a separate Macronix SPI flash chip labeled U7. I dumped all 1 MiB twice, checked that the two dumps matched, and set one aside as a read-only backup.

Ten bytes into my working copy, I found a valid Cortex-M0 vector table. The first four bytes of the header told me exactly how much to pull out. All 104,720 bytes of the application were sitting there in the clear, uncompressed.

| U7 offset, inclusive | Finding |
| --- | --- |
| `0x000000–0x000009` | Header `10 99 01 00 A0 1C 96 01 7C 80`. The first four bytes encode 104,720 in little-endian order. The next two match CRC-16 `0x1CA0` with initial value `0xFFFF`. The pair `96 01` agrees with version 406. |
| `0x00000A–0x019919` | Raw application. Initial stack pointer `0x20003F7C`, reset vector `0x0002FE51`. |
| `0x01991A–0x01FFFF` | Erased padding. |
| `0x020000–0x020065` | Six records. Each starts with one length byte, followed by 8, 24, 24, 8, 8 or 24 bytes respectively. |
| `0x020066–0x0FFFFF` | All bytes read `FF`. |

The part that caught my eye was at the end of the three longer records. All three ended in the same four bytes, `01 71 00 EE`.

I read those as two numbers, 369 and 238. Putting 238 in the upper 16 bits and 369 in the lower 16 gave me **`0x00EE0171`** to try in the internal flash journal. That’s my reconstruction from U7. Read protection meant I couldn’t check it against the original journal before the erase.

## Could I get the same three colors without rebooting the mug?

### Running the firmware on my computer

I used Capstone to follow the Thumb instructions and Python with Unicorn to run them in Cortex-M0 mode. I put the Nordic MBR and S110 stack below `0x18000`, loaded the original Ember application at `0x18000`, and started at the reset vector. For each boot I gave it fresh RAM and a journal word to try. I held simulated P0.30 high because I suspected that’s how the mug knew it was on the coaster.

I simulated clocks, interrupts, ADC readings, flash operations, and bus responses. I also shortened delays and handled one write to address zero separately. That let me follow the decisions the firmware made. I couldn’t use this setup to measure real timing or test the charger, battery, or radio.

| Checkpoint | What I traced |
| --- | --- |
| `0x23B20` and `0x23B66` | Application entry and main-loop visits |
| `0x2F7A4` | Reads the journal through the pointer at `0x20003408`. Treats an erased word as zero. |
| `0x1CB18` | Selects a voltage target from the lower halfword |
| `0x2F978` and `0x1CB64` | Read and test the upper halfword before this routine’s temperature checks |
| `0x1ADF0` | LED requests, identified by the color table pointers |
| `0x1BCA0` | SMBus destination, register and requested 16-bit word |

### What happens if I split the two numbers up?

I tried **369 by itself**, then **238 by itself**. I kept the model byte at `0xCD` and left the other inputs alone. Here’s what the firmware asked the charger to do on the first call in each test.

| Journal word | Upper | Lower | Voltage register `0x15` | Current register `0x14` | LED sequence |
| --- | ---: | ---: | --- | --- | --- |
| `0xFFFFFFFF` | 0 | 0 | `0x2060` | `0x0600` | No |
| `0x00000000` | 0 | 0 | `0x2060` | `0x0600` | No |
| `0x00000171` | 0 | 369 | `0x2000` | `0x0600` | No |
| `0x00EE0000` | 238 | 0 | Skipped | Skipped | Yellow → green → red |
| `0x00EE0171` | 238 | 369 | Skipped | Skipped | Yellow → green → red |

With 369 alone, the voltage request changed. With 238 alone, I got all three colors and both requests disappeared. A blank journal behaved just like zero because that’s what the reader returned for `0xFFFFFFFF`. The flash itself stayed blank.

I left 369 in the lower half and tried every upper value from 235 through 241. The surprising part was that **241 worked again**. Only **236, 237, 238, 239, and 240** triggered the sequence in that range. At both 235 and 241 I saw the usual voltage and current requests. The three LED calls pointed to `0x316F8`, `0x316F0`, and `0x316F4`, in that order.

I counted how often the firmware entered `main()`. In all 12 boots it entered once, then kept coming back around the main loop. I stopped each run after 48 visits. The first journal word never changed. So yes, the firmware can play that sequence without rebooting. I can’t rule out a separate reset issue on the physical board.

### What I mean by “lockout”

I saw the same two setup writes every time, `0x3920` to register `0x12` and `0x0834` to `0x3F`. On the three-color branch the firmware skipped the voltage and current requests that usually came next.

**I couldn’t tell from those missing writes whether current actually stopped flowing.** I did find a separate temperature check that calls `0x1BCF8` and explicitly asks the charger to stop by writing `0x3921` to `0x12`.

Temperature also mattered when I tested the lower field. At 20°C, both a blank journal and a lower field of 369 gave me 8.192 V. At 25°C, I got 8.288 V with a blank journal and 8.192 V with 369. That 96 mV difference only showed up on the warmer branch when the upper field allowed the write.

### Two things I ran into during startup

- **A write to address zero.** During watchdog setup at `0x18380`, `strb r6, [r4]` tried to store zero at address zero. I had the emulator skip that instruction under those conditions with flash writes disabled. When I checked on my board with the debugger, execution continued without a HardFault or any change to flash. I couldn’t pin down the SDK revision or the original C function name.
- **The mug tried to erase the logs.** On all 12 simulated boots I saw `D8 02 00 00`, a [64 KiB block erase request](https://www.macronix.com/Lists/DataSheet/Attachments/8978/MX25V8035F%2C%202.5V%2C%208Mb%2C%20v1.1.pdf#page=17) covering the U7 log area beginning at `0x020000`. I logged the command and left my dump alone. I don’t know whether the chip on my board actually completed that erase.

## Getting my mug running again

Before I erased anything, I tried to read the journal over Bluetooth. My request for selector `0x1B` came back with ATT `0x03` (Write Not Permitted). That didn’t tell me why the write failed, and I couldn’t confirm that any Bluetooth command would clear the journal.

When I hooked up the J-Link, `RBPCONF` blocked me from backing up the nRF51822. Getting debug access meant erasing the chip. I had the Ember application from U7, so I rebuilt the image around it with a compatible Nordic stack. I never recovered the original factory bootloader or all the provisioning data, and I couldn’t verify whether factory updates would still work.

### What I put in the 256 KiB flash image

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

This is how the image looked before the first boot. The application wrote to other data pages once it started. User information configuration registers (UICR) have their own address space.

### Why was my mug white in the app?

With the ribbon to the mug body disconnected, I couldn’t get a response from the I²C device at `0x48`. I reconnected the ribbon, got the mug paired, and saw a white mug in the app. **Mine is Sandstone.**

The erase had wiped the model byte, so the firmware fell back to `0x02`. That byte also picks the charging profile.

Luckily I’d saved a Bluetooth advertisement from before the erase. It showed `0xCD` for the model. I tried that value in RAM first, then changed one byte in the aligned UICR word at `0x100010D0`. I compared dumps from immediately before and after that update. Only `0x100010D2` changed, from `FF` to `CD`. The other 255 UICR bytes and all 256 KiB of internal flash matched.

| Identity | Firmware profile | Initial current word at 25°C | Assuming 10 mΩ | Assuming 20 mΩ | Voltage with blank history |
| --- | ---: | --- | ---: | ---: | ---: |
| Default `0x02` | 2400 | `0x0480` | 1.152 A | 0.576 A | 8.288 V |
| Sandstone `0xCD` | 3050 | `0x0600` | 1.536 A | 0.768 A | 8.288 V |

2400 and 3050 are the profile numbers I saw in the firmware. I calculated the current targets using the [BQ24725A register definitions](https://www.ti.com/lit/ds/symlink/bq24725a.pdf#page=23). I included both columns because I haven’t measured the sense resistance, the hardware limits, or the actual current going into my pack.

## My board and parts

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

### How I hooked up the J-Link

I powered the board from a separate bench supply. On the SWD breakout I connected the board’s 3V4 pad to VTref, GND to GND, SWDIO to SWIO, and SWCLK to CLK.

I checked the firmware settings against the [Nordic QFN48 pinout](https://docs-be.nordicsemi.com/bundle/nRF51-Series/raw/resource/enus/nRF51822_PS_v3.4.pdf?save_local=true#page=12) and [nRF51 register definitions](https://docs-be.nordicsemi.com/bundle/nRF51-Series/raw/resource/enus/nRF51_RM_v2.1.pdf). I verified SWD with the debugger, but I haven’t checked continuity on every signal.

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

## Did it actually charge?

Before I put everything back together, I checked that the application in internal flash matched the copy from U7 byte for byte. After a reset my mug advertised as **Ember Ceramic Mug** with manufacturer bytes `C1 03 CD`, and I could see profile 3050 in RAM.

The last time I checked the journal on the bench, I still had the battery disconnected. The journal pointer held `0x31C00`, and every byte on that 1 KiB page was still `FF`.

Seeing **8%** in the app was a big deal after staring at 6% through two battery packs. But the real test was whether it would keep going. I paired the mug with the Ember app on my Pixel 10, charged it all the way to **100%**, and finally got to drink my coffee out of it again.

That’s as far as I tested it. I haven’t measured usable capacity, cell balance, charge termination, or long-term thermal behavior. I also still don’t know what put 238 in those records or whether it counts battery cycles.

## Checksums

I’m including the SHA-256 hashes so you can compare your own files. I’ve left the firmware, raw dumps, Bluetooth addresses, and serial numbers out of the repo.

| Input | SHA-256 |
| --- | --- |
| U7 dump | `348190ab2684b40425c4d11adde4f1f5087b3bf80b942f44ab7ba241c7632dd9` |
| Ember application | `d6065c282d46c4685bdf6142dea78514eee15d7fd49a7bd8726ca8553380e873` |
