"""Offline follow-up to storage_history_test.py. Reuse its simulator and assertions.
uv run --no-project --python 3.12 --with unicorn==2.1.4 python history_count_check.py
"""

import csv, io, sys
from contextlib import redirect_stdout

with redirect_stdout(io.StringIO()):
    import storage_history_test as t

out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(
    [
        "starting_low",
        "short_low",
        "short_high",
        "short_warning",
        "long_low",
        "long_high",
        "long_warning",
        "timeout_low",
        "disconnect_low",
        "disconnect_high",
    ]
)
for start in (0, 24, 36, 368):
    short = t.trial("short", 5900, 7600, 720, old=start)
    long = t.trial("long", 5900, 7600, 2857, old=start)
    assert short[-3:] == [start + 1, 59, 0] and long[-3:] == [start + 1, 238, 1]
    # Separate case. Follow one adapter connection through timeout and removal.
    t.setup(start)
    assert t.step(1, 6750) is None
    for k in range(1, 2882):
        word = t.step(1, 6750 + (850 * k) // 2881)
        if word is not None:
            break
    assert k == 2881 and word == (240 << 16 | start + 1)
    # Emulate successful journal persistence and return from the call at 0x1FAA6.
    # The helper resets the CPU stack for each snippet. RAM state is retained.
    t.prior = word
    t.run(0x1FAAA, 0x1FAB0)
    w = t.step(0, 7600)
    assert w == (240 << 16 | start + 2)
    out.writerow([start, *short[-3:], *long[-3:], word & 65535, w & 65535, w >> 16])
