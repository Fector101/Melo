"""The Kivy sound controller: stopping is not the same thing as finishing.

Kivy 3 dispatches ``on_stop`` for every stop *and* restart, and
``Sound.play()`` on a sound that is not stopped stops it first. Only
``on_eos`` means the track reached its end. These tests pin that down so a
duplicate play command (notification button, double tap) cannot skip a track.
"""

import pytest

from repositories import playback_repository as playback_module
from repositories.playback_repository import KivySoundController


class FakeSound:
    """A Sound with the Kivy 3 play/pause/eos semantics the controller uses."""

    def __init__(self, length=10.0):
        self.source = "/music/song.mp3"
        self.length = length
        self.loop = False
        self.state = "stop"
        self._pos = 0.0
        self._handlers = {}
        self.calls = []

    # --- event plumbing -----------------------------------------------------
    def bind(self, **handlers):
        for name in handlers:
            if name != "on_eos":
                raise ValueError(f"unknown event {name}")
        self._handlers.update(handlers)

    def unbind(self, **handlers):
        for name in handlers:
            self._handlers.pop(name, None)

    def _dispatch(self, name):
        handler = self._handlers.get(name)
        if handler is not None:
            handler(self)

    # --- playback -----------------------------------------------------------
    def _stop(self):
        if self.state == "stop":
            return
        self.state = "stop"
        self._pos = 0.0
        self._dispatch("on_stop")

    def play(self):
        self.calls.append("play")
        if self.state != "stop":  # Kivy: restarting dispatches on_stop
            self._stop()
        self.state = "play"

    def pause(self):
        self.calls.append("pause")
        if self.state != "play":
            return
        self.state = "pause"

    def resume(self):
        self.calls.append("resume")
        if self.state == "pause":
            self.state = "play"

    def stop(self):
        self._stop()

    def unload(self):
        self.calls.append("unload")

    def seek(self, position):
        self._pos = position

    def get_pos(self):
        return 0.0 if self.state == "stop" else self._pos

    def end_of_stream(self):
        """What the provider does at a real end: stop, then on_eos/on_stop."""
        self._stop()
        self._dispatch("on_eos")
        self._dispatch("on_stop")


@pytest.fixture
def sound(monkeypatch):
    fake = FakeSound()
    monkeypatch.setattr(playback_module, "_load_kivy_sound", lambda path: fake)
    return fake


@pytest.fixture
def controller(sound):
    controller = KivySoundController()
    controller.ended = []
    controller.set_on_track_end(lambda: controller.ended.append("end"))
    controller.load("/music/song.mp3")
    return controller


def test_a_duplicate_play_does_not_restart_or_finish_the_track(controller,
                                                                sound):
    controller.play()

    controller.play()  # notification play while already playing

    assert sound.calls == ["play"]
    assert controller.ended == []
    assert controller.state == "play"


def test_pause_then_play_resumes_where_it_was(controller, sound):
    controller.play()
    controller.pause()

    controller.play()

    assert sound.calls == ["play", "pause", "resume"]
    assert controller.ended == []
    assert controller.state == "play"


def test_the_end_of_stream_advances_once(controller, sound):
    controller.play()

    sound.end_of_stream()

    assert controller.ended == ["end"]
    assert controller.state == "stop"


def test_stopping_playback_is_not_a_track_end(controller, sound):
    controller.play()

    controller.stop_playback()

    assert controller.ended == []


def test_play_after_the_end_of_the_playlist_actually_starts(controller,
                                                             sound):
    controller.play()
    sound.end_of_stream()
    controller.pause()  # what the view model does at the end of the list

    controller.play()

    # The sound is already stopped: a stale "paused" flag must not turn this
    # into a resume() that does nothing.
    assert sound.calls[-1] == "play"
    assert controller.state == "play"
    assert controller.ended == ["end"]
