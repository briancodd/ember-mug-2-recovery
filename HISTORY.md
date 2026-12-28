# Charge history and the 6% reading

[Overview](README.md) · [Charger tests](EMULATION.md) · [Results](data/README.md)

## Battery records on U7

Three of the six records on U7 contained battery readings. The table follows flash order. Dates and pack identity are unknown.

| Record | Estimated pack voltage | Reported charge | Last four bytes |
| --- | ---: | ---: | --- |
| 1 | 6.741 V | 6% | `01 71 00 EE` |
| 2 | 5.898 V | 6% | `01 71 00 EE` |
| 3 | 6.769 V | 6% | `01 71 00 EE` |

The serializer at `0x1859E` writes two big-endian fields. The lower field is 369 (`01 71`) and the upper field is 238 (`00 EE`). The reconstructed journal word `0x00EE0171` reproduced those bytes. Read protection prevented a direct comparison with the original journal.

## Lower field (369)

The mug saves pack voltage when it detects the coaster. Three call sites increment the count via `0x2F864`.

| Call site | Condition |
| --- | --- |
| `0x1FA68` | Removed above 8.120 V with a gain greater than 400 mV |
| `0x1FA78` | Removed at or below 8.120 V with a gain greater than 700 mV |
| `0x1FAA6` | Charge state 2, session marker 1 and a gain greater than 400 mV |

One simulated charge counted twice, once in state 2 and again on removal. A large voltage change counted even when charger setup failed. The count of 369 remains unexplained.

## Upper field (238)

This appears to track the longest adjusted charge time in minutes. Code near `0x1CDE0` multiplies an update count by five and divides by sixty. The five-second interval is unverified on hardware. The helper at `0x1CFBC` applies a correction and accepts 1–240. The writer keeps the higher valid value.

| Simulated input | Result |
| --- | --- |
| 20,000 updates off the coaster at low voltage | Timer stayed at zero |
| 5.9 to 7.6 V over 720 active updates | 59, no warning |
| Same voltage change over 2,857 active updates | 238, warning |
| Same long test starting at 6.75 V | 238, warning |
| Timeout at update 2,881 with zero correction | 240, warning |
| Timeout with the first 36 calls at 20°C and the rest at 25°C | 238 after temperature correction |
| Shorter charge after 238 | Still 238 |

The first long charge triggered the warning with starting counts of 0, 24, 36 and 368. The real mug flashed immediately on the coaster. If this check caused those flashes, the value was already stored.

[Storage tests](data/storage_history_results.csv) · [Starting counts](data/history_count_results.csv)

## Journal tests

The scanner at `0x2F758` walks consecutive entries from `0x31C00`. The reader at `0x2F7A4` treats an erased word as zero.

| Simulated input | Result |
| --- | --- |
| 300 warning calls or 500 reconnects with small voltage changes | No increment |
| Invalid first sample, valid reading on removal | One increment with an empty cache, zero with a valid cached reading |
| 369 forced writes | Update 257 erased the full 1 KiB page and carried the count forward |
| 0, 36 or 367 forced voltage swings followed by a timeout and removal | 2/238, 38/238 and 369/238. All triggered the warning. |

In a [simulated write fault](data/journal_investigation.csv), I deliberately left three bits high in a 49/110 entry to produce 369/238. After restart the reader accepted it and the serializer reproduced the U7 bytes. I have no evidence this happened on the mug.

## Why 6%?

A separate branch at `0x1C9E2` sets the display to 6%. With 238 still stored, an estimator test returned 39% at 7.259 V and 90% at 8.166 V. That test isn’t in the CSVs. I couldn’t determine which branch ran on the mug.
