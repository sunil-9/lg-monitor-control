import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
import cli
import ddc

DETECT = """Display 1
   I2C bus:  /dev/i2c-8
   Monitor:             GSM:LG ULTRAGEAR:000TEST00000

"""


class FakeMonitor:
    """Stands in for ddcutil. `drop` writes and `fail` reads are lost first."""

    def __init__(self, drop=0, fail=0):
        self.values, self.drop, self.fail, self.writes = {0x10: 25, 0x8D: 2, 0x15: 0x2D, 0xF7: 1, 0xF8: 1, 0xF9: 45}, drop, fail, []

    def __call__(self, *args):
        if args[0] == "detect":
            return 0, DETECT, ""
        if args[0] == "--version":
            return 0, "ddcutil 1.2.2\n", ""
        if "setvcp" in args:
            if int(args[-2], 16) in ddc.LG_CONTROLS and "--force" not in args:
                return 1, "", "Unrecognized VCP feature code"
            code, value = int(args[-2], 16), int(args[-1])
            self.writes.append((code, value))
            if self.drop:
                self.drop -= 1
            elif code != 0xF9:
                self.values[code] = value
            elif value <= 20:  # the real monitor ignores anything higher
                self.values[code] = value * 5
            return 0, "", ""
        if self.fail:
            self.fail -= 1
            return 1, "VCP 10 ERR\n", "DDC communication failed"
        code = int(args[-2], 16)
        if code in (0x15, 0xF7, 0xF8, 0xF9):
            return 0, f"VCP {code:02X} CNC x00 xff x00 x{self.values[code]:02x}\n", ""
        if code == 0x8D:
            return 0, f"VCP 8D SNC x{self.values[code]:02x}\n", ""
        return 0, f"VCP {code:02X} C {self.values[code]} 100\n", ""


@pytest.fixture
def fake(monkeypatch):
    def install(**kwargs):
        monitor = FakeMonitor(**kwargs)
        monkeypatch.setattr(ddc, "_ddcutil", monitor)
        monkeypatch.setattr(ddc, "RETRY_DELAY", 0)
        monkeypatch.setattr(ddc, "MODE_DELAY", 0)
        return monitor
    return install


def test_parsing():
    assert ddc.parse_detect(DETECT) == [(8, "GSM", "LG ULTRAGEAR")]
    assert ddc.parse_detect("Invalid display\n   I2C bus:  /dev/i2c-3\n") == []
    assert ddc.parse_getvcp("VCP 10 C 25 100\n") == (25, 100)
    assert ddc.parse_getvcp("VCP 60 SNC x0f\n") == (15, None)
    assert ddc.parse_getvcp("VCP F4 CNC xff xff x00 x06\n") == (6, None)
    assert ddc.parse_getvcp("VCP DC ERR\n") is None


def test_dropped_write_is_repeated(fake):
    monitor = fake(drop=1)
    assert ddc.Monitor.find().set(0x10, 60) == 60
    assert monitor.values[0x10] == 60 and len(monitor.writes) == 2


def test_failed_read_is_repeated(fake):
    fake(fail=2)
    assert ddc.Monitor.find().read(0x10) == (25, 100)


def test_refused_write_is_reported(fake):
    fake(drop=99)
    with pytest.raises(ddc.DdcError, match="kept 25"):
        ddc.Monitor.find().set(0x10, 60)


def test_worker_skips_stale_slider_values(fake):
    monitor = fake()
    done = threading.Event()
    worker = ddc.Worker(lambda *_: done.set(), lambda *a: pytest.fail(str(a)), lambda _: None)
    for value in range(30, 81):
        worker.set(0x10, value)
    worker.start()
    worker.refresh([0x10])
    assert done.wait(5)
    assert monitor.writes == [(0x10, 80)]


@pytest.mark.parametrize("text, expected", [("40", 40), ("+10", 35), ("-10", 15), ("-90", 0), ("+90", 100)])
def test_cli_levels(fake, capsys, text, expected):
    monitor = fake()
    assert cli.main(["brightness", text]) == 0
    assert monitor.values[0x10] == expected
    assert capsys.readouterr().out == f"{expected}\n"


def test_cli_mute_and_bad_value(fake):
    monitor = fake()
    assert cli.main(["mute", "toggle"]) == 0 and monitor.values[0x8D] == ddc.MUTED
    assert cli.main(["mute", "toggle"]) == 0 and monitor.values[0x8D] == ddc.UNMUTED
    assert cli.main(["brightness", "loud"]) == 1


@pytest.mark.parametrize("text, value", [("FPS", 0x1E), ("gamer2", 0x2E), ("hdr effect", 0x27), ("sRGB", 0x0F)])
def test_cli_picture_mode(fake, text, value):
    monitor = fake()
    assert cli.main(["mode", text]) == 0
    assert monitor.values[0x15] == value


def test_cli_unknown_picture_mode_changes_nothing(fake, capsys):
    monitor = fake()
    assert cli.main(["mode", "Cinema"]) == 1
    assert monitor.writes == [] and "Gamer 1" in capsys.readouterr().err


def test_write_options_follow_the_ddcutil_version():
    old, new = "ddcutil 1.4.1\n", "ddcutil 2.2.0-dev\n"
    assert ddc.write_options(old, ddc.BRIGHTNESS) == ["--noverify"]
    assert ddc.write_options(old, ddc.PICTURE_MODE) == ["--noverify", "--force"]
    assert ddc.write_options(new, ddc.BRIGHTNESS) == []
    assert ddc.write_options(new, ddc.PICTURE_MODE) == ["--permit-unknown-feature"]


@pytest.mark.parametrize("text, sent, level", [("60", 12, 60), ("+5", 10, 50), ("48", 10, 50), ("100", 20, 100)])
def test_black_stabilizer_is_written_in_steps_of_five(fake, text, sent, level):
    monitor = fake()
    assert cli.main(["black-stabilizer", text]) == 0
    assert monitor.writes == [(0xF9, sent)] and monitor.values[0xF9] == level


def test_response_time_uses_lg_order(fake):
    monitor = fake()
    assert cli.main(["response-time", "normal"]) == 0
    assert monitor.values[0xF7] == 3
