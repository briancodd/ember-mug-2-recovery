# Running the firmware tests offline

[Overview](../README.md) · [Results and column meanings](../data/README.md)

To check the numbers in the CSVs, run `python3 check_results.py` from the repo root. That only requires Python.

To rerun the four experiments below, you’ll need the same Ember application I used. The scripts run selected ARM routines in Unicorn without connecting to a mug. Keep the application file outside the repo. The loader checks the 104,720-byte size and [exact application hash](../RECOVERY.md) before using any hard-coded addresses. The scripts require Python assertions.

I used Python 3.12 and `uv`. From the repo root on macOS or Linux, replace the example path with the path to your file.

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
| [Journal](journal_investigation.py) | Runs the scanner, writer, serializer and charger decisions. Simulates flash completion and sensor readings. I left out the step that reads my private U7 dump. |
| [Button](button_check.py) | Supplies input edges and timer expirations. Stops at restart requests and records requests to the LED and pairing routines. |

These tests cover software decisions. They don’t measure pack current, cell behavior, radio traffic or elapsed time on the board. The [boot experiment](../EMULATION.md) and [Bluetooth follow-ups](../BLUETOOTH.md) include additional firmware and state dependencies. Only their results and methods are included here.
