# Optional offline replay

[Case study](../README.md) · [Results and column meanings](../data/README.md)

For a quick review without any device files, run `python3 check_results.py` at the repository root.

The scripts here run selected ARM routines using Unicorn. They have no hardware interface. If you already have a matching local Ember application, you can reproduce four CSVs. Keep that file outside the repository. The loader checks the 104,720-byte size and [exact application hash](../RECOVERY.md) before using any hard-coded addresses. The scripts require Python assertions.

From the repository root on macOS or Linux, with Python 3.12 available through `uv`, set the path to your own file and run the following commands.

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

| Script | Boundaries |
| --- | --- |
| [Storage](storage_history_test.py) | Synthetic voltage ramps, temperatures and correction values. Captures the candidate history word before storage. |
| [Counts](history_count_check.py) | Same model. Assumes successful persistence between timeout and removal. |
| [Journal](journal_investigation.py) | Runs the scanner, writer, serializer and charger decisions. Simulates flash completion and sensor readings. The private U7 dump parsing step has been removed. |
| [Button](button_check.py) | Supplies input edges and timer expirations. Stops at restart requests and records requests to the LED and pairing routines. |

These experiments cannot establish actual pack current, battery chemistry, radio behavior or precise elapsed time. The [boot experiment](../EMULATION.md) and [Bluetooth follow-ups](../BLUETOOTH.md) include additional firmware and state dependencies. Only their results and methods are included here.
