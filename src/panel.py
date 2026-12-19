"""Serves the top bar menu, which runs this while it is open.

Takes brightness values on standard input, one per line. Answers with JSON lines
that say what the monitor has; the value is null if it can't be reached. Ends when
the input closes, after finishing the last change.
"""
import fcntl
import json
import os
import select

import ddc


class Requests:
    """The numbers arriving on a pipe. Only the newest one matters."""

    def __init__(self, pipe):
        self.pipe, self.newest, self.open = pipe, None, True

    def arrived(self, wait=False):
        """Take in what was sent and say whether a number is waiting."""
        while self.open:
            timeout = None if wait and self.newest is None else 0
            if not select.select([self.pipe], [], [], timeout)[0]:
                break
            numbers = os.read(self.pipe, 65536).split()
            if numbers:
                self.newest = int(numbers[-1])
            else:
                self.open = False
        return self.newest is not None

    def take(self):
        value, self.newest = self.newest, None
        return value


def serve(pipe, answer):
    requests = Requests(pipe)
    monitor, maximum = None, 100

    def report(value):
        if not requests.arrived():  # else the slider has moved on already
            answer({"name": monitor.model, "value": value, "maximum": maximum})

    try:
        monitor = ddc.Monitor.find()
        value, maximum = monitor.read(ddc.BRIGHTNESS)
        report(value)
        while requests.arrived(wait=True):
            try:
                value = monitor.set(ddc.BRIGHTNESS, requests.take(), requests.arrived)
            except ddc.DdcError:
                value = monitor.read(ddc.BRIGHTNESS)[0]
            report(value)
    except ddc.DdcError:
        answer({"value": None})


def main():
    # If the menu is closed and opened quickly, wait for the last change to finish.
    with open(__file__) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        serve(0, lambda message: print(json.dumps(message), flush=True))
