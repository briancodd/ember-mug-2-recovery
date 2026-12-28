# Firmware 406 test results

[Overview](../README.md) · [Replay four experiments](../replay/README.md)

Run `python3 check_results.py` from the repo root to check selected comparisons. The 806 rows cover simulations from one mug. Each row can represent multiple calls.

| File | Rows | What to look for |
| --- | ---: | --- |
| [Boots](emulation-runs.csv) | 12 | Compare 235 and 241 with the five values between them. Blank register fields mean no request in the observed call. The LED pointers are in call order. |
| [Storage and charging](storage_history_results.csv) | 13 | Compare short and long ramps with and without 20,000 off-coaster steps. The last two fields show the retained upper value and warning flag. |
| [Starting counts](history_count_results.csv) | 4 | Each row compares short, long and timeout trials. The last two count columns track the same timeout session before and after removal. |
| [History writer](journal_investigation.csv) | 37 | Request and LED columns are counts. I supplied the voltage changes and deliberately altered some entries to test the reader. |
| [Button and startup](button_check.csv) | 132 | Compare the two histories for each scenario. LED requests use timer ticks followed by RGB bytes or a driver action. A pairing call is an application request. |
| [Reset and Bluetooth](reset_bluetooth.csv) | 542 | 24 Bluetooth cases, 6 input cases, 512 startup decisions. The last group tests every byte with the coaster flag off and on. |
| [Coaster removal](coaster_bluetooth.csv) | 66 | 11 voltage and gauge combinations × 2 modes × 3 link conditions. Blank restart tick means no restart, 0 means immediate, 10 means after ten timer callbacks. |

Across tables, `adv0` means open connection requests and `adv2` means filtered connections. `disconnect_13` is a requested disconnect with reason `0x13`. `0x74` and `0x75` are retained restart markers. Neither proves a factory reset. Modes 0 and 4 are numeric application states. Their physical meanings remain uncertain.

The boot, reset and coaster tests used system images or device readbacks that aren’t included.
