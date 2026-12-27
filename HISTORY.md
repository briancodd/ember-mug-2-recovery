# Charge history and the 6% reading

[Overview](README.md) · [Charger tests](EMULATION.md) · [Results](data/README.md)

I had a hard time buying 369 charge cycles on a mug I’d used a few dozen times. So I traced what actually increments that number.

## What was on the board

U7 held six records. Three were battery records. In the order they appeared on the chip, these were the readings.

| Battery record | Estimated pack voltage | Reported charge | Last four bytes |
| --- | ---: | ---: | --- |
| 1 | 6.741 V | 6% | `01 71 00 EE` |
| 2 | 5.898 V | 6% | `01 71 00 EE` |
| 3 | 6.769 V | 6% | `01 71 00 EE` |

I don’t have dates or a reliable way to tell which pack was installed for each reading. There’s no reason to assume the 5.898 V and 6.769 V readings were the start and end of the same charge.

The code at `0x1859E` writes the two fields in big-endian order. `01 71` is 369 and `00 EE` is 238. In the internal journal layout that works out to `(238 << 16) | 369`, or `0x00EE0171`. Running that word back through the serializer reproduced the four bytes on U7. Read protection kept me from comparing it with the original journal.

## What increments 369

When the mug detects the coaster, it saves the pack voltage. I found three direct calls to the history writer at `0x2F864`.

| Call site | Condition |
| --- | --- |
| `0x1FA68` | Removed above 8.120 V with a gain greater than 400 mV |
| `0x1FA78` | Removed at or below 8.120 V with a gain greater than 700 mV |
| `0x1FAA6` | Charge state 2, session marker 1 and a gain greater than 400 mV |

The state 2 update leaves the removal check active. I got two increments out of one simulated charge, one when it reached state 2 and another when I took it off the coaster. A large enough change in the voltage readings also counted when I forced charger setup to fail.

That rules out a simple one-to-one relationship with charge cycles. Even if every charge counted twice, I still can’t account for 369.

## What sets 238

The code near `0x1CDE0` multiplies a count by five and divides by sixty. The helper at `0x1CFBC` applies a correction and accepts values from 1 through 240. The writer keeps the larger of the previous valid value and the new one.

My read is that this tracks the longest adjusted charging time in minutes. The math fits a five-second update interval. I haven’t verified that interval on the hardware.

| Simulated input | Result |
| --- | --- |
| 20,000 updates off the coaster | Timer stayed at zero |
| 5.9 to 7.6 V over 720 active updates | 59, no warning |
| Same voltage change over 2,857 active updates | 238, warning |
| Same long test starting at 6.75 V | 238, warning |
| Timeout at update 2,881 with zero correction | 240, warning |
| Timeout with the first 36 calls at 20°C and the rest at 25°C | Firmware calculated the correction and recorded 238 |
| Shorter charge after 238 | Still 238 |

I started with an empty history and got 238 on the first qualifying charge. Starting the lower count at 24, 36 or 368 made no difference to the warning.

[Storage tests](data/storage_history_results.csv) · [Starting counts](data/history_count_results.csv) · [Journal tests](data/journal_investigation.csv)

## Could a year off the charger explain it?

[Ember says an unused mug can discharge over several months](https://support.ember.com/en-US/ember-mug-will-the-battery-discharge-when-in-sleep-mode-1757538). A depleted pack would make sense given how long mine sat. The timer I traced stayed at zero off the coaster, even with low voltage. The simulation only covers the firmware. It says nothing about what happened to the cells over that year.

The timing is what bothers me. The mug started flashing the second I put it back on the charger. If this history check caused those first flashes, the value had to be there already.

## Other explanations I tested

| Test | Result |
| --- | --- |
| 300 warning calls, then a separate test of 500 reconnects with small voltage changes | Neither increased the count. |
| Invalid first sample followed by a valid reading on removal | One increment with an empty cache, zero with a valid cached reading. |
| 369 forced journal writes | The 1 KiB page filled at 256 entries. Update 257 erased the page and carried the count forward normally. |
| 0, 36 or 367 forced voltage swings followed by the same timeout and removal | Final values of 2/238, 38/238 and 369/238. All three triggered the warning. |

The scanner at `0x2F758` walks consecutive entries starting at `0x31C00`. The reader at `0x2F7A4` treats an erased word as zero. I couldn’t find a check that each count was one higher than the last.

I deliberately left three selected bits high in a copy of an entry that should have read 49/110. After a simulated restart the reader accepted 369/238 and the serializer wrote the same four bytes I found on U7. I picked those bits to get that result. I have no evidence of an interrupted write on my mug.

What I’d like to see from another board is the sequence of entries leading up to the warning. A jump from 48 to 369 would tell us something a final reading of 369 can’t.

## Why 6%?

There’s a separate branch at `0x1C9E2` that explicitly sets the percentage to 6. In a separate estimator test I left 238 in place and got 39% at 7.259 V and 90% at 8.166 V. That test isn’t in the CSVs.

The warning can explain the missing charger requests. It doesn’t pin the display to 6%. I didn’t capture which estimator branch ran on the original mug.
