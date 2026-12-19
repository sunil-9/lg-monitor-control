"""Talks to the monitor over DDC/CI by running ddcutil.

The monitor now and then drops a command, so every write is read back and
repeated if it did not take effect.
"""
import re
import subprocess
import threading
import time
from collections import OrderedDict

BRIGHTNESS, CONTRAST, SHARPNESS = 0x10, 0x12, 0x87
VOLUME, MUTE = 0x62, 0x8D
INPUT, COLOR_PRESET = 0x60, 0x14
RED, GREEN, BLUE = 0x16, 0x18, 0x1A
# LG's own controls, not part of the DDC/CI standard. The monitor reports FreeSync
# but ignores attempts to change it.
PICTURE_MODE, RESPONSE_TIME, FREESYNC, BLACK_STABILIZER = 0x15, 0xF7, 0xF8, 0xF9
LG_CONTROLS = {PICTURE_MODE, RESPONSE_TIME, BLACK_STABILIZER}

MUTED, UNMUTED = 1, 2
# The values this monitor (LG UltraGear, model WK95U) lists in its capabilities.
INPUTS = [(0x0F, "DisplayPort 1"), (0x10, "DisplayPort 2"), (0x11, "HDMI 1"), (0x12, "HDMI 2")]
PICTURE_MODES = [(0x2D, "Gamer 1"), (0x2E, "Gamer 2"), (0x1E, "FPS"), (0x1F, "RTS"),
                 (0x31, "Vivid"), (0x01, "Reader"), (0x27, "HDR Effect"), (0x0F, "sRGB")]
RESPONSE_TIMES = [(0, "Off"), (3, "Normal"), (2, "Fast"), (1, "Faster")]
COLOR_PRESETS = [(0x05, "6500 K (warm)"), (0x08, "9300 K (cool)"), (0x0B, "Custom")]

ATTEMPTS = 3
BLACK_STEP = 5  # black stabilizer reads as 0-100 but is written as 0-20

RETRY_DELAY = 0.15
MODE_DELAY = 1.0  # a new picture mode takes the monitor about a second


class DdcError(Exception):
    pass


def _ddcutil(*args):
    try:
        done = subprocess.run(["ddcutil", *args], capture_output=True, text=True, timeout=15)
    except FileNotFoundError:
        raise DdcError("ddcutil is not installed. Run: sudo apt install ddcutil")
    except subprocess.TimeoutExpired:
        raise DdcError("The monitor did not answer in time.")
    return done.returncode, done.stdout, (done.stderr or done.stdout).strip()


def write_options(version_text, code):
    """Return the options this ddcutil version needs to set a control."""
    major = re.search(r"ddcutil (\d+)", version_text)
    modern = bool(major) and int(major[1]) >= 2
    # We read every value back ourselves. Version 2 rejects --noverify.
    options = [] if modern else ["--noverify"]
    if code in LG_CONTROLS:  # ddcutil does not know these
        options.append("--permit-unknown-feature" if modern else "--force")
    return options


def parse_detect(text):
    """Return [(bus, maker, model)] for each usable display in `ddcutil detect --terse`."""
    found = []
    for block in re.split(r"\n\s*\n", text):
        bus = re.search(r"/dev/i2c-(\d+)", block)
        name = re.search(r"Monitor:\s*([^:\n]*):([^:\n]*)", block)
        if block.lstrip().startswith("Display") and bus:
            maker, model = (name[1].strip(), name[2].strip()) if name else ("", "Monitor")
            found.append((int(bus[1]), maker, model))
    return found


def parse_getvcp(text):
    """Return (value, maximum) from a `getvcp --terse` line; maximum is None for choices."""
    for line in text.splitlines():
        part = line.split()
        if len(part) >= 4 and part[0] == "VCP" and part[2] in ("C", "SNC", "CNC"):
            if part[2] == "C":
                return int(part[3]), int(part[4])
            return int(part[-1].lstrip("x"), 16), None
    return None


class Monitor:
    def __init__(self, bus, model):
        self.bus, self.model = bus, model
        self._version = None

    @classmethod
    def find(cls):
        _, out, err = _ddcutil("detect", "--terse")
        displays = parse_detect(out)
        if not displays:
            raise DdcError(
                "No monitor answered. Check that DDC/CI is on in the monitor's own menu and "
                "that your user is in the i2c group." + (f"\n\n{err}" if err else ""))
        # GSM is LG's maker code.
        bus, _, model = next((d for d in displays if d[1] == "GSM"), displays[0])
        return cls(bus, model)

    def read(self, code):
        error = ""
        for attempt in range(ATTEMPTS):
            if attempt:
                time.sleep(RETRY_DELAY)
            _, out, error = _ddcutil("--bus", str(self.bus), "getvcp", f"{code:02x}", "--terse")
            result = parse_getvcp(out)
            if result:
                return (result[0], 100) if code == BLACK_STABILIZER else result
        raise DdcError(f"Could not read control {code:02X}. {error}".strip())

    def write(self, code, value):
        if code == BLACK_STABILIZER:
            value //= BLACK_STEP
        if self._version is None:
            self._version = _ddcutil("--version")[1]
        status, _, error = _ddcutil("--bus", str(self.bus), *write_options(self._version, code),
                                    "setvcp", f"{code:02x}", str(value))
        if status:
            raise DdcError(f"Could not change control {code:02X}. {error}".strip())

    def set(self, code, value, superseded=lambda: False):
        """Write, read back, and repeat if needed. Return the value the monitor reports.

        Stops early when `superseded()` says a newer value is waiting.
        """
        if code == BLACK_STABILIZER:
            value = round(value / BLACK_STEP) * BLACK_STEP
        actual, error = None, None
        for attempt in range(ATTEMPTS):
            if attempt:
                time.sleep(RETRY_DELAY)
            try:
                self.write(code, value)
                if code == PICTURE_MODE:
                    time.sleep(MODE_DELAY)
                if superseded():
                    return value
                actual = self.read(code)[0]
            except DdcError as exc:
                error = exc
                continue
            if actual == value:
                return value
        if actual is None:
            raise error
        raise DdcError(f"The monitor kept {actual} instead of changing to {value}.")


class Worker(threading.Thread):
    """Runs monitor commands one at a time, off the UI thread.

    While a slider is dragged only its newest value is kept, so the monitor is
    never more than one command behind.
    """

    def __init__(self, on_value, on_error, on_ready):
        super().__init__(daemon=True)
        self.on_value, self.on_error, self.on_ready = on_value, on_error, on_ready
        self.monitor = None
        self._writes, self._reads = OrderedDict(), OrderedDict()
        self._wake = threading.Condition()

    def set(self, code, value):
        with self._wake:
            self._writes[code] = value
            self._wake.notify()

    def refresh(self, codes):
        with self._wake:
            self._reads.update((code, None) for code in codes)
            self._wake.notify()

    def _superseded(self, code):
        with self._wake:
            return code in self._writes

    def run(self):
        while True:
            with self._wake:
                while not (self._writes or self._reads):
                    self._wake.wait()
                writing = bool(self._writes)
                code, value = (self._writes if writing else self._reads).popitem(last=False)
            try:
                if self.monitor is None:
                    self.monitor = Monitor.find()
                    self.on_ready(self.monitor)
                if writing:
                    self.monitor.set(code, value, lambda: self._superseded(code))
                else:
                    current, maximum = self.monitor.read(code)
                    if not self._superseded(code):
                        self.on_value(code, current, maximum)
            except DdcError as exc:
                if self.monitor is None:
                    with self._wake:
                        self._writes.clear()
                        self._reads.clear()
                self.on_error(code, str(exc), self.monitor is not None)
                if writing and self.monitor is not None:
                    self.refresh([code])  # show what the monitor really has
