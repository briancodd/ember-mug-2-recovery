"""Check selected published comparisons using only the Python standard library."""

import csv
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def require(condition, message):
    if not condition:
        raise SystemExit("Check failed — " + message)


def table(name, count):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == count, name + " row count")
    require(
        all(None not in r and None not in r.values() for r in rows), name + " fields"
    )
    return rows


def main():
    boots = table("emulation-runs", 12)
    sweep = {}
    for r in boots:
        require((r["main_entries"], r["loop_visits"]) == ("1", "48"), "boot counters")
        word = int(r["journal_word"], 16)
        if word == 0xFFFFFFFF:
            word = 0
        high, low = divmod(word, 65536)
        require(high == int(r["upper_read"]), "history decoding")
        if low == 369 and high:
            sweep[high] = r["led_pointers"]
        warning = 236 <= high <= 240
        expected = "0x316f8 0x316f0 0x316f4" if warning else ""
        require(r["led_pointers"] == expected, "LED order")
        voltage = "0x2000" if low == 369 else "0x2060"
        current = "0x0600" if r["uicr_model"] == "0xCD" else "0x0480"
        require(
            (r["reg_15"], r["reg_14"]) == (("", "") if warning else (voltage, current)),
            "charger requests",
        )
    require(set(sweep) == set(range(235, 242)), "boundary sweep")
    print("12 boots — one main entry each, warning at 236 through 240")

    storage = {r["trial"]: r for r in table("storage_history_results", 13)}
    for trial, high in [
        ("off only low voltage", 0),
        ("low start short", 59),
        ("off then short", 59),
        ("off then long", 238),
        ("low start long", 238),
        ("timeout", 240),
    ]:
        require(int(storage[trial]["high"]) == high, trial)
    counts = table("history_count_results", 4)
    require(
        {int(r["starting_low"]) for r in counts} == {0, 24, 36, 368}, "starting counts"
    )
    for r in counts:
        n = int(r["starting_low"])
        require((r["long_high"], r["long_warning"]) == ("238", "1"), "long ramp")
        require(
            [int(r[k]) for k in ("timeout_low", "disconnect_low")] == [n + 1, n + 2],
            "two updates",
        )
    journal = {r["case"]: r for r in table("journal_investigation", 37)}
    for name, count, upper in [
        ("direct writer 257", 257, 60),
        ("500 reconnects during warning", 369, 238),
        ("0 forced swings then one timeout", 2, 238),
        ("367 forced swings then one timeout", 369, 238),
    ]:
        r = journal[name]
        require((int(r["count"]), int(r["upper"])) == (count, upper), name)
    print("54 history rows — long and short ramps, double updates and page reuse")

    buttons = table("button_check", 132)
    groups = {}
    for history in ("0xffffffff", "0xee0171"):
        groups[history] = Counter(
            tuple(v for k, v in r.items() if k != "history")
            for r in buttons
            if r["history"] == history
        )
    require(
        groups["0xffffffff"] == groups["0xee0171"]
        and sum(groups["0xffffffff"].values()) == 66,
        "button comparisons",
    )
    reset = table("reset_bluetooth", 542)
    startup = [r for r in reset if r["case"] == "startup"]
    require(
        len(startup) == 512
        and {(int(r["coaster"]), int(r["input_marker"], 16)) for r in startup}
        == {(c, i) for c in (0, 1) for i in range(256)},
        "startup coverage",
    )
    for r in startup:
        if int(r["input_marker"], 16) in (0, 0x74, 0x75):
            require(
                (r["startup_reason"], r["state"]) == ("0xd", "0x2000217c"),
                "restart path",
            )
    for r in reset:
        if r["case"] == "hold":
            require(
                r["radio_requests"]
                == ("adv0" if r["snapshot"] == "initial" else "adv2 adv0"),
                "pair mode",
            )
    print("674 button and reset rows — 66 matched pairs and 512 startup decisions")

    lifts = table("coaster_bluetooth", 66)
    require(
        Counter(r["restart_tick"] for r in lifts) == {"0": 18, "10": 6, "": 42},
        "lift timing",
    )
    for r in lifts:
        mv, pct = int(r["pack_mV"]), int(r["lift_pct"])
        expected = (
            "0"
            if mv // 2 <= 2990 or pct <= 1
            else ("10" if pct <= 5 and r["mode"] == "0" else "")
        )
        require(r["restart_tick"] == expected, "lift decision")
        action = "disconnect_13" if r["link"] == "1" else "stop_adv"
        require(r["radio_actions"] == (action if expected else ""), "lift radio action")
        followup = "adv2" if not expected and r["link"] == "1" else ""
        require(r["after_injected_link_loss"] == followup, "advertising follow-up")
    print("66 lifts — 18 immediate restarts, 6 later and 42 with no restart")
    print("Selected comparisons passed. No firmware or device used.")


if __name__ == "__main__":
    main()
