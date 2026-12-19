"""Command line use, meant for keyboard shortcuts."""
import argparse
import re
import sys

import ddc

LEVELS = {"brightness": ddc.BRIGHTNESS, "contrast": ddc.CONTRAST,
          "sharpness": ddc.SHARPNESS, "volume": ddc.VOLUME}


def mode_value(text):
    """Find a picture mode by name, ignoring case and spaces."""
    wanted = text.replace(" ", "").lower()
    for value, name in ddc.PICTURE_MODES:
        if name.replace(" ", "").lower() == wanted:
            return value
    names = ", ".join(name for _, name in ddc.PICTURE_MODES)
    raise ddc.DdcError(f'There is no picture mode "{text}". Use one of: {names}.')


def mode_name(value):
    return dict(ddc.PICTURE_MODES).get(value, f"other ({value})")


def target(text, current, maximum):
    """Turn "40", "+10" or "-10" into a value between 0 and maximum."""
    if not re.fullmatch(r"[+-]?\d+", text):
        raise ddc.DdcError(f'"{text}" is not a number. Use for example 40, +10 or -10.')
    value = int(text) + (current if text[0] in "+-" else 0)
    return max(0, min(maximum, value))


def main(argv):
    parser = argparse.ArgumentParser(
        prog="lg-monitor-control",
        description="Control the monitor. With no arguments, opens the window.",
        epilog="examples: lg-monitor-control brightness +10 | volume 40 | mute toggle | "
               "mode FPS | status")
    parser.add_argument("control", choices=[*LEVELS, "mute", "mode", "status"])
    parser.add_argument("value", nargs="?", 
                        help="a number, +N, -N, on/off/toggle for mute, or a picture mode")
    # "-10" must reach us as a value and not be taken for an option.
    if len(argv) == 2 and re.fullmatch(r"-\d+", argv[1]):
        argv = [argv[0], "--", argv[1]]
    args = parser.parse_args(argv)
    try:
        monitor = ddc.Monitor.find()
        if args.control == "status":
            print(f"{monitor.model} (i2c-{monitor.bus})")
            print("mode:", mode_name(monitor.read(ddc.PICTURE_MODE)[0]))
            for name, code in LEVELS.items():
                print(f"{name}: {monitor.read(code)[0]}")
            print("mute:", "on" if monitor.read(ddc.MUTE)[0] == ddc.MUTED else "off")
        elif args.control == "mode":
            if args.value is None:
                print(mode_name(monitor.read(ddc.PICTURE_MODE)[0]))
            else:
                print(mode_name(monitor.set(ddc.PICTURE_MODE, mode_value(args.value))))
        elif args.control == "mute":
            muted = monitor.read(ddc.MUTE)[0] == ddc.MUTED
            if args.value not in (None, "on", "off", "toggle"):
                raise ddc.DdcError("Use: mute on, mute off or mute toggle.")
            if args.value is not None:
                muted = {"on": True, "off": False, "toggle": not muted}[args.value]
                monitor.set(ddc.MUTE, ddc.MUTED if muted else ddc.UNMUTED)
            print("on" if muted else "off")
        else:
            code = LEVELS[args.control]
            current, maximum = monitor.read(code)
            if args.value is not None:
                current = monitor.set(code, target(args.value, current, maximum))
            print(current)
    except ddc.DdcError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0
