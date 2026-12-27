"""Offline routine tests for Ember 406. No hardware I/O.
uv run --no-project --python 3.12 --with unicorn==2.1.4 python storage_history_test.py
This does not model a battery, clock, flash writes, or full boot. Each step
is a manually invoked firmware update. Reported minutes assume 5 s per step.
"""

import csv, sys
from firmware import load_application
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_R0 as R0,
    UC_ARM_REG_SP as SP,
    UC_ARM_REG_LR as LR,
    UC_ARM_REG_PC as PC,
)

app = load_application()
cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
cpu.mem_map(0x18000, 0x1A000)
cpu.mem_write(0x18000, app)
cpu.mem_map(0x20000000, 0x4000)


def put(addr, v, n=4):
    cpu.mem_write(addr, v.to_bytes(n, "little"))


def read(addr, n=4):
    return int.from_bytes(cpu.mem_read(addr, n), "little")


def callback(slot, value):
    # Synthetic callbacks in emulated RAM. LDR R0,[PC,#0] then BX LR.
    p = 0x20000800 + slot * 2
    cpu.mem_write(p, bytes.fromhex("00487047"))
    put(p + 4, value)
    put(0x200020C0 + slot, p + 1)


def stop(c, addr, size, data):
    c.emu_stop()


def journal(c, addr, size, data):
    c.reg_write(R0, prior)
    c.reg_write(PC, c.reg_read(LR))


cpu.hook_add(UC_HOOK_CODE, journal, begin=0x2F7A4, end=0x2F7A4)
for pc in [0x2F894, 0x1CB90, 0x1CBCE]:
    cpu.hook_add(UC_HOOK_CODE, stop, begin=pc, end=pc)


def run(start, end=0x31000, arg=0):
    cpu.reg_write(SP, 0x20003F00)
    cpu.reg_write(LR, end | 1)
    cpu.reg_write(R0, arg)
    cpu.emu_start(start | 1, end, count=2000)
    pc = cpu.reg_read(PC)
    assert pc in (end, 0x2F894, 0x1CB90, 0x1CBCE), hex(pc)
    return pc


def warning(word):
    global prior
    prior = word
    return run(0x1CB86) == 0x1CB90


def setup(old):
    global prior
    prior = old
    cpu.mem_write(0x20000000, bytes(0x4000))
    put(0x20002458, 3, 1)  # idle
    put(0x20002124, 160, 2)
    # Successful setup and charge request, no-op stop, 25 C, 7.6 V,
    # synthetic current above termination, no disqualification/correction.
    for slot, value in [
        (0x30, 1),
        (8, 1),
        (12, 1),
        (0x1C, 25 << 16),
        (0x20, 7600),
        (0x34, 600),
        (0x40, 0),
        (0x48, 0),
    ]:
        callback(slot, value)


def step(on, mv):
    put(0x2000263C, mv, 2)
    put(0x20002610, on << 1, 1)
    callback(0x20, mv)
    assert run(0x1CF4C, arg=on) == 0x31000
    pc = run(0x1FA1A, 0x1FAB0)
    if pc == 0x2F894:  # new journal word computed, before any storage operation
        return read(cpu.reg_read(SP) + 4)


def trial(label, start, finish, ticks, old=0, off=0, correction=0):
    setup(old)
    callback(0x48, correction)
    for _ in range(off):
        assert step(0, start) is None
    assert read(0x2000245C, 2) == read(0x20002454) == 0
    word = None
    if ticks:
        assert step(1, start) is None
        for i in range(1, ticks + 1):
            word = step(1, start + (finish - start) * i // ticks)
            if word is not None:
                assert i == ticks
                break
        if word is None:
            word = step(0, finish)
    state = read(0x20002458, 1)
    result = old if word is None else word
    return [
        label,
        off,
        start,
        finish,
        ticks,
        correction,
        old & 65535,
        old >> 16,
        state,
        int(word is not None),
        result & 65535,
        result >> 16,
        int(warning(result)),
    ]


rows = [
    trial("off only low voltage", 5900, 5900, 0, off=20000),
    trial("low start short", 5900, 7600, 720),
    trial("off then short", 5900, 7600, 720, off=20000),
    trial("off then long", 5900, 7600, 2857, off=20000),
    trial("gain 700", 6900, 7600, 2857),
    trial("gain 701", 6899, 7600, 2857),
    trial("low start long", 5900, 7600, 2857),
    trial("higher start long", 6750, 7600, 2857),
    trial("long insufficient gain", 7000, 7600, 2857),
    trial("long with correction", 5900, 7600, 2857, correction=3),
    trial("timeout", 5900, 7600, 2881),
    trial("timeout with correction", 5900, 7600, 2881, correction=2),
    trial("prior 368 events", 5900, 7600, 2857, old=368),
]
assert [(x[-3], x[-2], x[-1]) for x in rows] == [
    (0, 0, 0),
    (1, 59, 0),
    (1, 59, 0),
    (1, 238, 1),
    (0, 0, 0),
    (1, 238, 1),
    (1, 238, 1),
    (1, 238, 1),
    (0, 0, 0),
    (1, 235, 0),
    (1, 240, 1),
    (1, 238, 1),
    (369, 238, 1),
]
# Isolate the arithmetic of qualifying updates, without replaying full sessions.
word = 0
for _ in range(1000):
    setup(word)
    put(0x20002454, 60)
    assert run(0x2F864) == 0x2F894
    word = read(cpu.reg_read(SP) + 4)
assert word == 60 << 16 | 1000 and not warning(word)
for old in [238 << 16 | 369, 240 << 16 | 369]:
    setup(old)
    put(0x20002454, 60)
    assert run(0x2F864) == 0x2F894
    new = read(cpu.reg_read(SP) + 4)
    assert new == old + 1 and warning(new)
assert bytes(cpu.mem_read(0x18000, len(app))) == app
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(
    "trial off_steps start_mV end_mV active_steps correction prior_count prior_high end_state append count high warning".split()
)
out.writerows(rows)
print(
    "1000 qualifying updates of 60 -> count 1000 / max 60 / no warning. Later short updates retain 238 and 240.",
    file=sys.stderr,
)
