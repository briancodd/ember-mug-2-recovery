"""Offline Ember 406 investigation. The public version omits private dump parsing.
uv run --no-project --python 3.12 --with unicorn==2.1.4 --with capstone==5.0.7 python journal_investigation.py
Prints CSV. No device access. Sensor, radio, power, and flash hardware are simulated.
"""

from firmware import load_application
import csv, sys, struct
from collections import Counter
import capstone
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
# Aligned direct Thumb BL search, not a proof about all indirect dispatch.
md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB | capstone.CS_MODE_MCLASS)
calls = []
for i in range(0, len(code) - 3, 2):
    if code[i + 1] & 0xF8 == 0xF0:
        ins = next(md.disasm(code[i : i + 4], 0x18000 + i), None)
        if ins and ins.mnemonic == "bl" and ins.op_str == "#0x2f864":
            calls.append(ins.address)
assert calls == [0x1FA68, 0x1FA78, 0x1FAA6]
J = 0x31C00
CUR = 0x20003408
ERASED = b"\xff" * 1024
OBS = 238 << 16 | 369
END = 0x31A00


def word(x):
    return x.to_bytes(4, "little")


class Model:
    """Real journal scanner, reader, append, flash wrappers, monitor, state machine and warning branch."""

    def __init__(self):
        c = self.c = u.Uc(u.UC_ARCH_ARM, u.UC_MODE_THUMB | u.UC_MODE_MCLASS)
        for addr, n in [
            (0x18000, 0x1A000),
            (0x20000000, 0x4000),
            (0x10000000, 4096),
            (0xE000E000, 4096),
        ]:
            c.mem_map(addr, n)
        c.mem_write(0x18000, code)
        c.mem_write(0x10000010, word(1024))
        self.cnt = Counter()
        self.history = []
        self.led = []
        self.pending = False
        self.temp = 25
        self.on = 0
        self.setup_ok = True
        self.current = 600
        # Stub SVC boundaries and physical inputs. Application instructions stay unchanged.
        for addr in [
            0x2F728,
            0x2F72C,
            0x1F8FC,
            0x1F900,
            0x1F774,
            0x1F778,
            0x1F77C,
            0x1D90C,
            0x1BE24,
            0x1BC14,
            0x1CAE4,
            0x1B6B0,
            0x1D124,
            0x1BCA0,
            0x1ADF0,
            0x1AE70,
            0x2AC64,
            0x294E4,
        ]:
            c.hook_add(u.UC_HOOK_CODE, self.stub, begin=addr, end=addr)
        self.boot(ERASED)

    def put(self, addr, v, n=4):
        self.c.mem_write(addr, v.to_bytes(n, "little"))

    def get(self, addr, n=4):
        return int.from_bytes(self.c.mem_read(addr, n), "little")

    def stub(self, c, addr, size, user):
        val = 0
        if addr == 0x294E4:
            raise RuntimeError("App error at " + hex(c.reg_read(LR)))
        if addr == 0x1F778:  # sd_flash_page_erase
            assert c.reg_read(R0) * 1024 == J
            c.mem_write(J, ERASED)
            self.cnt["erase"] += 1
            self.pending = True
        elif addr == 0x1F774:  # sd_flash_write, assume immediate successful program
            dest, src, n = map(c.reg_read, (R0, R1, R2))
            assert (
                J <= dest < J + 1024
                and dest % 4 == 0
                and n == 1
                and self.get(dest) == 0xFFFFFFFF
            )
            self.history.append((dest, self.get(src)))
            self.put(dest, self.get(src))
            self.pending = True
        elif addr == 0x1F77C:  # simulate completion event in the pending operation slot
            assert self.pending and self.get(0x2000214B, 1) == 1
            self.put(0x2000214B, 3, 1)
            self.pending = False
        elif addr == 0x1D90C:
            val = self.on  # qualified adapter input
        elif addr == 0x1BE24:
            val = self.temp << 16
        elif addr == 0x1BC14:
            val = self.current
        elif addr == 0x1CAE4:
            val = 6  # unrelated percent callback
        elif addr == 0x1D124:
            val = c.reg_read(R0)  # no thermal derating
        elif addr == 0x1BCA0:
            self.cnt[c.reg_read(R1)] += 1
            val = int(self.setup_ok)
        elif addr == 0x1ADF0:
            self.led.append(c.reg_read(R1))
        c.reg_write(R0, val)
        c.reg_write(PC, c.reg_read(LR))

    def call(self, addr, end=END):
        c = self.c
        c.reg_write(SP, 0x20003F00)
        c.reg_write(LR, END | 1)
        c.reg_write(R0, 0)
        c.emu_start(addr | 1, end, count=30000)
        assert c.reg_read(PC) == end, hex(c.reg_read(PC))
        return c.reg_read(R0)

    def boot(self, page=None):
        if page is not None:
            assert len(page) <= 1024
            self.c.mem_write(J, page.ljust(1024, b"\xff"))
        self.c.mem_write(0x20000000, bytes(0x4000))
        self.c.mem_write(0x200020C0, bytes(self.c.mem_read(0x317CC, 76)))
        self.c.mem_write(0x20002144, bytes([0, 0, 1, 0, 2, 0, 3, 0]))
        self.put(0x20002458, 3, 1)  # idle
        self.put(0x20002124, 160, 2)
        self.put(0x20002420, 3050, 2)
        self.put(0x20002434, 1)  # already initialized
        self.call(0x2F758)
        return self.read()

    def read(self):
        return self.call(0x2F7A4)

    def step(self, on, raw):
        self.on = int(on)
        self.put(0x200023DC, raw)  # actual firmware voltage conversion and cache
        self.call(0x1F904)

    def append(self, metric):
        # Isolate rollover by calling the writer with a supplied duration.
        self.put(0x20002454, metric)
        self.call(0x2F864)

    def serialize(self):
        self.call(0x1859E, 0x18622)
        return bytes(self.c.mem_read(0x20003F00 + 8 + 20, 4)).hex()


out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(
    [
        "case",
        "count",
        "upper",
        "writes",
        "erases",
        "yellow_green_red",
        "voltage_requests",
        "current_requests",
        "detail",
    ]
)


def report(label, m, expected, writes, detail=""):
    value = m.read()
    assert value == expected, (label, hex(value), hex(expected))
    assert len(m.history) == writes, (label, len(m.history))
    assert m.serialize() == struct.pack(">HH", value & 65535, value >> 16).hex()
    assert m.led == [0x316F8, 0x316F0, 0x316F4] * (len(m.led) // 3)
    assert bytes(m.c.mem_read(0x18000, len(code))) == code
    assert m.boot() == value
    out.writerow(
        [
            label,
            value & 65535,
            value >> 16,
            writes,
            m.cnt["erase"],
            len(m.led) // 3,
            m.cnt[21],
            m.cnt[20],
            detail,
        ]
    )


m = Model()
assert m.read() == 0 and m.get(J) == 0xFFFFFFFF
report("empty page", m, 0, 0)
m = Model()
for _ in range(1000):
    m.step(0, 650)
report("1000 off-coaster monitor calls", m, 0, 0)
m = Model()
for _ in range(500):
    m.step(1, 743)
    m.step(0, 743)
report("500 placements constant voltage", m, 0, 0)


def pair_test(label, old, cycles, first, last, n, setup=True, detail=""):
    m = Model()
    if old:
        m.boot(word(old))
    m.setup_ok = setup
    for _ in range(cycles):
        m.step(1, first)
        mv1 = m.get(0x2000263C, 2)
        m.step(0, last)
        mv2 = m.get(0x2000263C, 2)
    report(label, m, old + n, n, f"{mv1} to {mv2} mV. " + detail)
    return m


pair_test("500 small swings", 0, 500, 743, 746, 0)
pair_test("500 failed setup attempts", 0, 500, 743, 746, 0, False)
pair_test("500 reconnects during warning", OBS, 500, 743, 746, 0)
pair_test("large swing while setup fails", 0, 1, 650, 746, 1, False)
pair_test("large swing during warning", OBS, 1, 650, 746, 1)
pair_test(
    "same swing repeated 369 times",
    0,
    369,
    650,
    746,
    369,
    False,
    "Synthetic repetition. No real charging modeled.",
)
pair_test("invalid initial sample with empty cache", 0, 1, 0, 746, 1)
m = Model()
m.step(0, 743)
m.step(1, 0)
assert m.get(0x2000263C, 2) == 6741
m.step(0, 746)
report("invalid initial sample with valid cache", m, 0, 0)
m = Model()
m.boot(word(OBS))
for _ in range(300):
    m.step(1, 743)
report("300 consecutive warning calls", m, OBS, 0)
m = Model()
for _ in range(100):
    m.boot()
    m.step(1, 743)
report("100 simulated restarts with adapter present", m, 0, 0)
# A short current-taper scenario gets both writes without a timeout.
m = Model()
m.step(1, 743)
m.current = 100
for _ in range(4):
    m.step(1, 900)
assert len(m.history) == 1 and m.get(0x20002458, 1) == 2
m.step(0, 900)
report(
    "one connection reaching state 2 then removal",
    m,
    2,
    2,
    "Synthetic current and voltage",
)
m = Model()
for n in range(1, 370):
    m.append(60)
    if n in (1, 255, 256, 257, 369):
        assert m.boot() == (60 << 16 | n)
        report(
            f"direct writer {n}", m, 60 << 16 | n, n, "Forced writer calls, not uses"
        )
assert m.cnt["erase"] == 1
# Independently exercise real correction, state transitions, write wrappers and next warning.
for cool, upper in [(0, 240), (36, 238)]:
    m = Model()
    for i in range(2882):
        m.temp = 20 if i < cool else 25
        m.step(1, 743 + 95 * i // 2881)
    assert m.get(0x20002458, 1) == 2 and len(m.history) == 1
    assert m.read() == (upper << 16 | 1)
    m.step(0, 838)
    assert m.read() == (upper << 16 | 2)
    m.step(1, 838)
    assert len(m.led) == 3
    report(
        f"timeout with {cool} cooler calls then removal and reconnect",
        m,
        upper << 16 | 2,
        2,
    )
# Test readback of synthetic pages, not electrical failure probabilities.
prior = 110 << 16 | 48
wanted = prior + 1
assert wanted | OBS == OBS and (wanted ^ OBS).bit_count() == 3
for label, page, expected, warning in [
    ("interruption before append", word(prior), prior, False),
    ("completed append", word(prior) + word(wanted), wanted, False),
    (
        "erased gap before supplied word",
        word(prior) + word(0xFFFFFFFF) + word(OBS),
        prior,
        False,
    ),
    ("partly populated last slot", word(prior) + word(0xFFFF0031), 0xFFFF0031, False),
    (
        "constructed incomplete write",
        word(prior) + word(wanted | 0x00800140),
        OBS,
        True,
    ),
    ("interruption after whole page erase", ERASED, 0, False),
    ("one nonzero first slot", word(OBS), OBS, True),
]:
    m = Model()
    assert m.boot(page) == expected
    m.step(1, 743)
    assert bool(m.led) == warning
    report(label, m, expected, 0, "Synthetic initial page")
# Confirm that leaving a single intended zero unprogrammed can move a normal
# example into the alert range, but cannot explain both fields from a low count.
assert all((OBS ^ (1 << bit)) & 65535 > 60 for bit in range(32))
m = Model()
m.boot(word(110 << 16 | 368) + word((110 << 16 | 369) | (1 << 23)))
m.step(1, 743)
assert len(m.led) == 3
report("one-bit change to upper only", m, OBS, 0, "Requires count 369 already")
# Direct boundary checks on the off-coaster branch after sampling. Inputs here
# are exact synthetic millivolt values so ADC quantization cannot hide a boundary.
for final, limit in [(8120, 700), (8121, 400)]:
    for gain in [limit, limit + 1]:
        m = Model()
        m.put(0x2000260C, 1, 1)
        m.put(0x2000214E, final - gain, 2)
        m.put(0x2000263C, final, 2)
        m.call(0x1FA1A, 0x1FAB0)
        increment = int(gain > limit)
        report(
            f"removal {final} mV gain {gain} mV",
            m,
            increment,
            increment,
            "After sampling",
        )
# Count 48 is for illustration only. Use the actual writer to generate the
# intended next entry, then inject three chosen stuck-at-one bits in a copy.
m = Model()
for i in range(49):
    m.append(110)
assert m.history[-1] == (J + 48 * 4, wanted)
testpage = bytearray(m.c.mem_read(J, 1024))
testpage[192:196] = word(wanted | 0x00800140)
m = Model()
assert m.boot(bytes(testpage)) == OBS
m.step(1, 743)
assert len(m.led) == 3 and m.serialize() == "017100ee"
report(
    "49th slot with three selected bits left high",
    m,
    OBS,
    0,
    "Deliberate synthetic injection. No probability implied.",
)
assert word(OBS) not in code and bytes.fromhex("017100ee") not in code
# Same synthetic timeout after different numbers of qualifying adapter transitions.
# No supplied journal word, no direct writer calls, no injected bit errors.
for n in (0, 36, 367):
    m = Model()
    m.setup_ok = False
    for i in range(n):
        m.step(1, 650)
        m.step(0, 746)
    assert m.read() == n
    m.setup_ok = True
    for i in range(2882):
        m.temp = 20 if i < 36 else 25
        m.step(1, 743 + 95 * i // 2881)
    m.step(0, 838)
    assert m.boot() == (238 << 16 | (n + 2))
    m.step(1, 838)
    assert len(m.led) == 3
    report(
        f"{n} forced swings then one timeout",
        m,
        238 << 16 | (n + 2),
        n + 2,
        "Empty initial journal. Synthetic inputs.",
    )
