# How a charge warning can persist

[Back to the case study](README.md) · [Boot experiment](EMULATION.md) · [Results index](data/README.md)

The most useful distinction is between **the number of history updates** and **the largest value saved during those updates**. The first changes the requested voltage in some conditions. The second can select the three-color warning.

## From the records to the journal

The external flash chip U7 held six records. The three battery records each ended in the same two big-endian fields. Here’s what the voltage estimates and percentages looked like in record order.

| Battery record | Estimated pack voltage | Reported charge | Last four bytes |
| --- | ---: | ---: | --- |
| 1 | 6.741 V | 6% | `01 71 00 EE` |
| 2 | 5.898 V | 6% | `01 71 00 EE` |
| 3 | 6.769 V | 6% | `01 71 00 EE` |

I couldn’t assign these to a particular battery or date. The first and last voltage readings of a single charge are unknown. The three records came from the same board.

The serializer beginning at `0x1859E` reproduces those four bytes for lower field 369 and upper field 238. Putting the two fields in the internal layout gives `(238 << 16) | 369`, or `0x00EE0171`. This is a reconstruction. The original internal page was inaccessible.

## When the lower field goes up

The application tracks the pack reading when it detects the coaster. I found three direct calls to the journal writer at `0x2F864`.

| Call site | When it can record an entry |
| --- | --- |
| `0x1FA68` | Removed above 8.120 V with a gain greater than 400 mV |
| `0x1FA78` | Removed at or below 8.120 V with a gain greater than 700 mV |
| `0x1FAA6` | Charge state 2, session marker 1 and gain greater than 400 mV |

These are comparisons of software readings. The removal check can remain armed after the state 2 update. A single placement produced two entries in the emulator. In another test, a large simulated voltage increase qualified even when charger setup failed. Calling 369 a count of full cycles, drinks or button presses would be misleading.

The scanner at `0x2F758` walks consecutive entries on the 1 KiB page at `0x31C00`. The reader at `0x2F7A4` treats an erased word as zero. In a test of 369 forced writes, update 257 erased the full page and carried the count forward normally.

## Why the upper field looks like time

The code near `0x1CDE0` multiplies a count by five and divides by sixty. The helper at `0x1CFBC` applies a correction and accepts candidates from 1 to 240. The writer retains the larger valid value. A duration in minutes fits the arithmetic. I haven’t verified the real update interval.

| Controlled experiment | Result |
| --- | --- |
| 20,000 updates with no adapter | Timer stayed at zero |
| 5.9 to 7.6 V over 720 active updates | 59, no warning |
| Same endpoints over 2,857 active updates | 238, warning |
| Same long test starting at 6.75 V | 238, warning |
| Timeout at update 2,881 with zero correction | 240, warning |
| Timeout with 36 cooler calls and the firmware calculating its own correction | 238, warning |
| A later short update starting at 238 | 238 retained |

The emulator supplied voltage ramps and temperature inputs. It didn’t age a battery. [Ember says an unused mug can run down over several months](https://support.ember.com/en-US/ember-mug-will-the-battery-discharge-when-in-sleep-mode-1757538). That makes depletion plausible after a year. It leaves open when the warning value appeared.

[Storage trials](data/storage_history_results.csv) · [Different starting counts](data/history_count_results.csv) · [Journal experiments](data/journal_investigation.csv)

## Could the value be wrong?

I tested a few alternatives with synthetic history pages.

- **Repeated warnings.** 300 consecutive warning calls and 500 reconnects with small voltage changes left the count unchanged.
- **A bad initial sample.** An invalid reading with an empty cache followed by a valid removal reading produced one increment. With a previously cached valid reading, the same trial produced none.
- **An incomplete write.** I deliberately changed three selected bits in a copy of a 49/110 entry. On restart the reader accepted 369/238 and the serializer produced the same four bytes as U7. This only shows what the reader accepts. I have no evidence that such a write occurred.
- **Repeated large changes.** With an empty page, 0, 36 or 367 forced voltage swings followed by the same timeout and removal produced 2/238, 38/238 or 369/238. All three showed the warning. The repeated swings were artificial.

The best missing evidence is a sequence of earlier history entries from a comparable board. A sudden jump and hundreds of small increments could leave the same final word.

## Why exactly 6%?

A separate estimator branch sets 6 at `0x1C9E2`. With 238 still present, other inputs produced 39% and 90% in a separate estimator sweep. The warning and the displayed percentage can vary independently. The exact path that produced my mug’s 6% was never captured. That separate simulation isn’t included in the seven CSVs.
