import os

import pytest

import ddc
import panel
from test_ddc import fake  # noqa: F401


@pytest.fixture
def pipe():
    read, write = os.pipe()
    yield read, write
    os.close(read)


def send(pipe, text):
    os.write(pipe[1], text)


def test_says_what_the_monitor_has(fake, pipe):  # noqa: F811
    monitor, answers = fake(), []
    os.close(pipe[1])
    panel.serve(pipe[0], answers.append)
    assert answers == [{"name": "LG ULTRAGEAR", "value": 25, "maximum": 100}]
    assert monitor.writes == []


def test_sends_only_the_newest_value_and_finishes_after_the_menu_closes(fake, pipe):  # noqa: F811
    monitor, answers = fake(drop=1), []
    send(pipe, b"30\n31\n")
    send(pipe, b"42\n")
    os.close(pipe[1])
    panel.serve(pipe[0], answers.append)
    assert monitor.writes == [(0x10, 42), (0x10, 42)]  # the first one was dropped
    assert [a["value"] for a in answers] == [42]


def test_a_value_sent_during_a_change_replaces_it(fake, pipe, monkeypatch):  # noqa: F811
    monitor, answers = fake(), []
    write = ddc.Monitor.write

    def write_while_dragging(self, code, value):
        write(self, code, value)
        if value == 30:
            send(pipe, b"35\n")
            os.close(pipe[1])
    monkeypatch.setattr(ddc.Monitor, "write", write_while_dragging)
    send(pipe, b"30\n")
    panel.serve(pipe[0], answers.append)
    assert monitor.values[0x10] == 35
    assert [a["value"] for a in answers] == [35]


def test_shows_the_real_value_when_the_monitor_refuses(fake, pipe):  # noqa: F811
    fake(drop=99)
    answers = []
    send(pipe, b"80\n")
    os.close(pipe[1])
    panel.serve(pipe[0], answers.append)
    assert [a["value"] for a in answers] == [25]


def test_says_when_the_monitor_cannot_be_reached(pipe, monkeypatch):
    monkeypatch.setattr(ddc, "_ddcutil", lambda *_: (0, "", ""))
    answers = []
    panel.serve(pipe[0], answers.append)
    os.close(pipe[1])
    assert answers == [{"value": None}]
