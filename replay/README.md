# Running the firmware tests offline

[Overview](../README.md) · [Results and column meanings](../data/README.md)

These four scripts run ARM routines in Unicorn without a mug. Keep the [firmware 406 application](../RECOVERY.md#external-flash-before-recovery) outside the repo. The loader checks its size and SHA-256. Leave Python assertions enabled.

From the repo root on macOS or Linux, set the path to your application file and run with `uv`.

```sh
export EMBER_APPLICATION=/absolute/path/to/application.bin
out=$(mktemp -d)
replay_table() {
    uv run --no-project --python 3.12 --with unicorn==2.1.4 --with capstone==5.0.7 \
        python "replay/$1.py" > "$out/$2.csv" &&
        diff -u "data/$2.csv" "$out/$2.csv"
}
replay_table storage_history_test storage_history_results
replay_table history_count_check history_count_results
replay_table journal_investigation journal_investigation
replay_table button_check button_check
```

A matching table produces no diff. The storage experiment prints a separate status message on standard error. The count experiment imports it and runs its checks again.

| Script | What it tests |
| --- | --- |
| [Storage](storage_history_test.py) | Synthetic voltage ramps, temperatures and correction values. Captures the candidate history word before storage. |
| [Counts](history_count_check.py) | Same model. Assumes successful persistence between timeout and removal. |
| [Journal](journal_investigation.py) | Runs the scanner, writer, serializer and charger decisions. Simulates flash completion and sensor readings. Excludes the private U7 dump. |
| [Button](button_check.py) | Supplies input edges and timer expirations. Stops at restart requests and records requests to the LED and pairing routines. |

The [boot](../EMULATION.md), reset and coaster tests require additional device data. You can check all seven [result tables](../data/README.md) with `python3 check_results.py` without firmware.
