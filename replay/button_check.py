"""Offline v406 routine tests. See replay/README.md.
uv run --no-project --python 3.12 --with unicorn==2.1.4 python button_check.py
No device I/O. The host supplies timer expirations and dispatches scheduled events.
"""

from firmware import load_application
import csv, sys
import unicorn as u
from unicorn.arm_const import (
    UC_ARM_REG_PC as PC,
    UC_ARM_REG_LR as LR,
    UC_ARM_REG_SP as SP,
)
from unicorn.arm_const import (
    UC_ARM_REG_R0 as R0,
    UC_ARM_REG_R1 as R1,
    UC_ARM_REG_R2 as R2,
)

code = load_application()
APP = 0x18000
END = 0x31A00
J = 0x31C00
MACHINE = 0x20002850
FLAGS = 0x2000248C
GPIO = 0x50000510
EVENT = 0x20003D00
KEY = 0x20002468
DEBOUNCE = 0x200024B8
UI = 0x20002B78
ACTIVE = 0x20002194
POWER = 0x2000218C
PAIR = 0x200021BC
STORED = 0x00EE0171
BLANK = 0xFFFFFFFF


class Simulation:
    def __init__(self, history, coaster, raw, pct, profile=3050):
        self.c = c = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        for addr, size in [
            (APP, 0x1A000),
            (0x20000000, 0x4000),
            (0xE000E000, 4096),
            (0x10000000, 4096),
            (0x40000000, 4096),
            (0x50000000, 4096),
        ]:
            c.mem_map(addr, size)
        c.mem_write(APP, code)
        c.mem_write(0x20002000, code[0x3170C - APP : 0x31910 - APP])
        c.mem_write(J, b"\xff" * 1024)
        self.put(J, history)
        self.put(0x10000010, 1024)
        self.put(0x200023DC, raw)
        self.put(0x20002611, pct, 1)
        self.put(0x20002610, 16 if profile == 3050 else 0, 1)
        self.put(0x20002420, profile, 2)
        self.put(0x20002434, 1)
        self.put(0x20002128, 0x24C15)
        self.put(MACHINE, ACTIVE)
        self.put(FLAGS, 4 * int(coaster), 1)
        self.put(GPIO, (int(coaster) << 30) | (1 << 15))
        self.events = []
        self.queued = []
        self.timer = {}
        self.trace = []
        self.seen = []
        self.reset = None
        self.retained = 0
        self.pair = False
        self.t = 0
        # Hardware/OS and out-of-scope subsystem boundaries. Journal reads,
        # threshold logic, GPIO reads, routing and application transitions run in ARM.
        services = [
            0x2F728,
            0x2F72C,
            0x23B84,
            0x23B88,
            0x1F8FC,
            0x1F900,
            0x2499C,
            0x24998,
            0x1D1B0,
            0x2AB30,
            0x2ABD0,
            0x2086C,
            0x1EEEC,
            0x1ADF0,
            0x1AE70,
            0x1AFDC,
            0x1B168,
            0x1E290,
            0x1E2CC,
            0x1DC18,
            0x1B5FC,
            0x1BD0C,
            0x266FC,
            0x26548,
            0x24124,
            0x2415C,
            0x1F174,
            0x1B300,
            0x1D854,
            0x26990,
            0x1D7D8,
            0x2F23C,
            0x2F26C,
            0x2F1E4,
            0x20BDC,
            0x1F1CC,
            0x1F1A0,
            0x1F1F8,
            0x1F624,
            0x261B4,
            0x2F494,
            0x2F44C,
            0x1BE24,
            0x1D124,
            0x1BCA0,
            0x2AC64,
            0x294E4,
            0x1F7D0,
            0x1F854,
            0x1D934,
            0x1D95C,
            0x22CB8,
        ]
        for addr in services:
            c.hook_add(u.UC_HOOK_CODE, self.hook, begin=addr, end=addr)
        for addr in (0x2F7A4, 0x1D920, 0x1D948, 0x2F864, 0x1D970, 0x1FE2C, 0x1CB90):
            c.hook_add(u.UC_HOOK_CODE, self.watch, begin=addr, end=addr)
        self.call(0x2F758)
        assert self.call(0x2F7A4) == (0 if history == BLANK else history)
        assert self.call(0x1D90C) == int(coaster)
        self.mv = self.call(0x1BDF8)
        self.threshold = self.call(0x1FE2C)
        self.seen.clear()

    def put(self, addr, v, n=4):
        self.c.mem_write(addr, v.to_bytes(n, "little"))

    def get(self, addr, n=4):
        return int.from_bytes(self.c.mem_read(addr, n), "little")

    def watch(self, c, a, size, data):
        self.seen.append(a)

    def hook(self, c, a, size, data):
        x, y, z = map(c.reg_read, (R0, R1, R2))
        rc = 0
        if a in (0x294E4, 0x1F7D0, 0x1F854):
            raise AssertionError((hex(a), hex(c.reg_read(LR))))
        if a in (0x1D934, 0x1D95C):
            assert self.get(0xE000ED0C) == 0x5FA0004
            self.reset = hex(self.get(0x4000051C))
            c.emu_stop()
            return
        if a == 0x2499C:
            self.put(x, self.retained)
        if a == 0x2AB30:
            assert x in (KEY, DEBOUNCE, UI, 0x20002BA0), hex(x)
            self.timer[x] = self.t + y
        if a == 0x2ABD0:
            self.timer.pop(x, None)
        if a == 0x2086C:
            assert y == 2 and z == 0x23CED
            self.queued.append(self.get(x, 2))
        if a == 0x1EEEC:
            rc = 0x443322  # synthetic custom color
        if a == 0x1ADF0:
            self.trace.append((self.t, bytes(c.mem_read(y, 3)).hex() if y else "reuse"))
        if a == 0x1AE70:
            self.trace.append((self.t, "clear"))
        if a == 0x1E290:
            self.pair = True
        if a == 0x1BE24:
            rc = 25 << 16
        if a == 0x1D124:
            rc = x
        if a == 0x1BCA0:
            rc = 1
        c.reg_write(R0, rc)
        c.reg_write(PC, c.reg_read(LR))

    def call(self, addr, x=0, y=0):
        c = self.c
        c.reg_write(SP, 0x20003F00)
        c.reg_write(LR, END | 1)
        c.reg_write(R0, x)
        c.reg_write(R1, y)
        try:
            c.emu_start(addr | 1, END, count=30000)
        except u.UcError:
            print("PC, LR", hex(c.reg_read(PC)), hex(c.reg_read(LR)), file=sys.stderr)
            raise
        assert self.reset or c.reg_read(PC) == END, hex(c.reg_read(PC))
        return c.reg_read(R0)

    def drain(self):
        while self.queued and not self.reset:
            e = self.queued.pop(0)
            self.events.append(e)
            assert len(self.events) < 40
            self.put(EVENT, e, 2)
            self.call(0x23CEC, EVENT)

    def advance(self, ticks):
        while self.timer and min(self.timer.values()) <= ticks and not self.reset:
            slot = min(self.timer, key=self.timer.get)
            self.t = self.timer.pop(slot)
            self.call({KEY: 0x1DB48, DEBOUNCE: 0x1DBC0, UI: 0x25A00}[slot])
            self.drain()
        self.t = ticks

    def press(self):
        self.put(GPIO, self.get(GPIO) & ~(1 << 15))
        self.call(0x1D238)
        self.drain()

    def verify(self, history):
        assert (
            bytes(self.c.mem_read(J, 1024))
            == history.to_bytes(4, "little") + b"\xff" * 1020
        )
        assert bytes(self.c.mem_read(APP, len(code))) == code
        return self.get(MACHINE)


def tests():
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "test",
            "history",
            "profile",
            "coaster_flag",
            "pack_mV",
            "reported_percent",
            "battery_check",
            "button_events_hex",
            "pairing_call",
            "reset_marker",
            "LED_requests",
            "history_reads_in_test",
        ]
    )
    results = {}

    def record(name, s, history):
        s.verify(history)
        assert 0x2F864 not in s.seen
        result = (
            s.threshold,
            " ".join(f"{x:02x}" for x in s.events),
            int(s.pair),
            s.reset or "-",
            " ".join(f"{t}:{rgb}" for t, rgb in s.trace),
            s.seen.count(0x2F7A4),
        )
        key = (name, profile, on, raw, pct)
        if history == BLANK:
            results[key] = result
        else:
            assert results[key] == result
        out.writerow([name, hex(history), profile, on, s.mv, pct, *result])

    for history in (BLANK, STORED):
        profile = 3050
        for on in (0, 1):
            for raw, pct in [(743, 6), (746, 6), (724, 6), (900, 100)]:
                for ui_first in (0, 1):
                    s = Simulation(history, on, raw, pct)
                    if on:
                        s.call(0x1CB64)
                        colors = [x for t, x in s.trace if x != "clear"]
                        assert colors == (
                            ["ffff00", "00ff00", "ff0000"] if history == STORED else []
                        )
                        s.trace.clear()
                        s.seen.clear()
                    s.press()
                    s.advance(655)
                    if ui_first:
                        s.timer = dict(reversed(list(s.timer.items())))
                    s.advance(20 * 32768)
                    assert s.pair == bool(not on) and not s.reset
                    assert not s.seen.count(0x2F7A4)
                    assert not on or (not s.events and not s.trace)
                    assert on or s.get(MACHINE) == PAIR
                    record(
                        "held UI first" if ui_first else "held key first", s, history
                    )
        # Evaluate startup decision separately from simulation of an already awake mug.
        for profile in (3050, 2400):
            for on in (0, 1):
                for raw, pct in [
                    (650, 6),
                    (743, 6),
                    (746, 6),
                    (724, 6),
                    (659, 6),
                    (660, 6),
                    (672, 6),
                    (673, 6),
                    (743, 1),
                    (743, 2),
                    (900, 100),
                ]:
                    s = Simulation(history, on, raw, pct, profile)
                    assert s.threshold == int(
                        pct <= 1 or s.mv // 2 <= (2990 if profile == 3050 else 3050)
                    )
                    result = s.call(0x249AC, MACHINE, 0x309F2)
                    if s.threshold and not on:
                        assert result == POWER and s.get(0x20002854, 1) == 0x11
                        s.put(MACHINE, result)
                        s.call(0x24C90, MACHINE, 0x309F2)
                        assert s.timer[UI] == 3 * 32768 and s.trace == [(0, "ff0000")]
                        s.advance(4 * 32768)
                        assert s.reset == "0x75"
                    else:
                        assert result == 0x2000217C and s.get(0x20002854, 1) == 0xD
                    record("startup decision", s, history)
        profile, on, raw, pct = 3050, 0, 743, 6
        s = Simulation(history, on, raw, pct)
        for seconds in (1, 3, 5, 15):
            s = Simulation(history, 0, raw, pct)
            s.press()
            s.advance(seconds * 32768)
            s.put(GPIO, s.get(GPIO) | (1 << 15))
            s.call(0x1D238)
            s.drain()
            s.advance(20 * 32768)
            assert s.pair == (seconds >= 5)
            assert s.reset == ("0x75" if seconds == 3 else None)
            record(f"release at {seconds}s", s, history)
        s = Simulation(history, 0, raw, pct)
        # Control only. Explicitly supply 0x22, never infer it from a long press.
        s.put(EVENT, 0x22, 2)
        result = s.call(0x249AC, MACHINE, EVENT)
        assert result == POWER
        s.put(MACHINE, result)
        s.call(0x24C90, MACHINE, 0x309F2)
        s.drain()
        assert s.reset == "0x74"
        record("injected event 0x22 control", s, history)
        s = Simulation(history, on, raw, pct)
        s.press()
        s.advance(5 * 32768)
        assert s.pair
        s.queued.append(0x17)
        s.drain()
        assert s.get(MACHINE) == ACTIVE and not s.reset
        record("injected event 0x17 after blue", s, history)


if __name__ == "__main__":
    tests()
