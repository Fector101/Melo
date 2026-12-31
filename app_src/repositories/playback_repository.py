"""The audio engine and the media notification behind one small API.

This is the only module that knows about Kivy's ``Sound`` and about
``android_notify``'s ``MediaNotification``. Everything above it works with
tracks and commands.

Why Kivy's own ``SoundLoader``:

- It plays *file paths* only, so tracks are resolved from MediaStore
  ``_data`` instead of ``content://`` URIs. ``_data`` is filtered on Android
  10+ unless the app holds All Files Access, The scan is tested on Android 15 so it's also safe for newer versions.
- Kivy 3 dispatches ``on_eos`` when playback reaches the end and ``on_stop``
  for every stop *or restart*, so auto-advance listens to ``on_eos`` only
  (see ``KivySoundController``).
"""

import logging

from kivy._version import __version__  # type: ignore

from android_notify.config import on_android_platform
from utils.service_tools.core_helper import ServiceHelper, \
    set_off_polling_thread_to_wait_for_service_to_enter_running_state, start_service_in_thread
from ui.widgets.spinner import show_spinner
from utils.service_tools.service_bridge import BroadcastSender, BroadcastReceiverCustom, get_value_from_dict

logger = logging.getLogger("melo.playback")

bc_sender = BroadcastSender()
_MediaNotification = None

def on_kivy_3():
    """Return True if the Kivy version is 3.x"""
    # guard for older versions of kivy like on pyroid3
    return __version__ in ["3.0.0.dev0", "3.0.0"]

def _media_notification():
    """The notification class, imported only when a track starts playing.

    ``android_notify.media`` (version 1.62.0 below) loads a dozen Java classes and registers JNI
    proxies when it is imported. Nothing needs a notification until the first
    ``set_now_playing()``, so keep that cost off the startup path.
    """
    global _MediaNotification
    if _MediaNotification is None:
        from android_notify.media import MediaNotification

        _MediaNotification = MediaNotification
    return _MediaNotification


_KivySoundLoader = None


def _sound_loader():
    """The Kivy sound loader, imported only when a track is played.

    Importing ``kivy.core.audio_output`` registers Kivy's audio providers;
    on Android that imports ``audio_android``, which autoclasses MediaPlayer,
    AudioManager and friends and defines a JNI proxy at module level. Nothing
    needs a sound loader while the library screen is being built, so keep that
    cost off the first-frame path (same pattern as ``_media_notification``).
    """
    global _KivySoundLoader
    if _KivySoundLoader:
        return _KivySoundLoader

    if on_kivy_3():
        from kivy.core.audio_output import SoundLoader # type: ignore
        _KivySoundLoader = SoundLoader
    else:
        if on_android_platform():
            from kivy.core.audio.audio_android import SoundAndroidPlayer
            _KivySoundLoader = SoundAndroidPlayer
        else:
            from kivy.core.audio import SoundLoader
            _KivySoundLoader = SoundLoader
    return _KivySoundLoader


def _load_kivy_sound(path):
    """Load ``path`` through an audio provider that outlives the activity.

    Kivy's provider priority (``PROVIDER_CONFIGS['audio_output']``) is
    ``gstplayer, ffpyplayer, sdl3, avplayer, android``, and
    ``fallback_load()`` takes the first one that supports the extension. With
    the sdl3 bootstrap that means SDL owns playback, and SDL suspends its
    Android audio device as soon as the activity pauses - which happens both
    when the app is left and when the screen turns off. The ``android``
    provider is a framework ``MediaPlayer`` that keeps playing in the
    background, so ask for it explicitly. Kivy falls back to its default
    order on its own if the provider is unavailable or fails to load the
    file, and desktop just uses the default.
    """
    loader = _sound_loader()
    if on_android_platform():
        if on_kivy_3():
            return loader.load(path, audio_output_provider="android")  # type: ignore
        else:
            return loader(source=path) # SoundAndroidPlayer
    else:
        return loader.load(path) # not on android


def _keep_cpu_awake(sound):
    """Let the framework player keep decoding while the screen is off.

    ``MediaPlayer`` does not hold a wake lock by itself; without one a deep
    sleep can stall playback. Best-effort only - desktop sounds have no
    player.
    """
    player = getattr(sound, "_mediaplayer", None)
    if player is None:
        return
    try:
        from android_notify.config import get_python_activity_context
        from android_notify.internal.java_classes import _LazyJavaClass  # type: ignore

        PowerManager = _LazyJavaClass("PowerManager", "android.os.PowerManager")
        player.setWakeMode(get_python_activity_context(), PowerManager.PARTIAL_WAKE_LOCK)
    except Exception as error:
        logger.debug("setWakeMode unavailable: %s", error)


class KivySoundController:
    """Minimal ``IMediaController`` adapter around a Kivy ``Sound`` (no events).

    A plain object on purpose: it has no ``bind`` / ``dispatch`` / ``events``,
    so ``MediaNotification`` treats it as a controller that cannot drive the
    notification through events - the app must call ``syncPlaybackState()``.

    One instance is reused for every track via :meth:`load`, so the
    ``MediaNotification`` built around it stays valid across track changes.
    """

    def __init__(self):
        self._sound = None
        self._length = 0.0
        self._pos = 0.0
        self._playing = False
        self._paused = False
        self._loop = False
        self._on_track_end = None
        self._on_playing_state_changed = None

    def set_on_track_end(self, callback):
        self._on_track_end = callback

    def set_on_playing_state_change(self, callback):
        self._on_playing_state_changed = callback

    def load(self, path):
        """Drop the current sound and load a new one. Returns True on success."""
        self.stop_playback()
        self._sound = _load_kivy_sound(path)
        self._length = float(self._sound.length or 0) if self._sound else 0.0
        self._pos = 0.0
        if self._sound is not None:
            try:
                self._sound.bind(on_eos=self._on_sound_ended)
            except Exception as error:
                # Kivy < 3 has no on_eos; only auto-advance is lost.
                logger.debug("sound has no on_eos: %s", error)
                self._sound.bind(on_stop=self._on_sound_ended) # for Kivy < 3
                logger.debug("using on_stop.")
            self._sound.loop = self._loop
            _keep_cpu_awake(self._sound)
        return self._sound is not None
    
    def _on_sound_ended(self, *_):
        # on_eos, unlike on_stop, means playback reached the end. on_stop also
        # fires when the sound is stopped or restarted (Sound.play() on a
        # sound that is already playing), which is not the end of the track.
        logger.debug("sound reached the end: has_cb=%s", self._on_track_end is not None)
        self._playing = False
        if self._on_track_end is None:
            return
        try:
            self._on_track_end()
        except Exception as error:
            logger.debug("end cb failed: %s", error)
        
    def stop_playback(self):
        if self._sound is not None:
            try:
                try:
                    self._sound.unbind(on_eos=self._on_sound_ended)
                except Exception as error_unbinding_on_eos:
                    print(f"error_unbinding_on_eos:{error_unbinding_on_eos}")
                self._sound.stop()
                self._sound.unload()
            except Exception as error:
                logger.warning("sound cleanup error: %s", error)
            self._sound = None
        self._pos = 0.0
        self._playing = False
        self._paused = False
        self._send_playing_state_to_viewmodel(False)

    def _send_playing_state_to_viewmodel(self, playing):
        if self._on_playing_state_changed is None:
            return
        try:
            self._on_playing_state_changed(playing)
        except Exception as error:
            logger.debug("playing state callback failed: %s", error)
            
    # Loop is app-managed (Kivy's own loop would never report the end of a
    # pass), so the sound must be told not to loop and on_eos drives repeats.
    @property
    def loop(self):
        return self._loop

    @loop.setter
    def loop(self, value):
        self._loop = bool(value)
        if self._sound is not None:
            self._sound.loop = False  # app-managed looping so completion fires

    # --- IMediaController contract -----------------------------------------
    @property
    def source(self):
        return self._sound.source if self._sound else None

    @property
    def length(self):
        return self._length

    @property
    def state(self):
        if self._paused:
            return "pause"
        return "play" if self._playing else "stop"

    def play(self):
        if self._sound is None:
            return

        state = self._sound.state
        if state == "pause":
            self._sound.resume()
        elif state == "stop":
            self._sound.play()
            if not on_kivy_3():
                self._sound.seek(self._pos)
        # Already 'play' do nothing.
        # Kivy's Sound.play() on a playing sound stops it first and restarts,
        # which dispatches on_stop;
        # a duplicate play command (notification, double tap) would otherwise look like a track end.
          
        self._paused = False
        self._playing = True
        self._send_playing_state_to_viewmodel(True)

    def pause(self):
        if self._sound is None:
            return
        if self._sound.state == "play":
            self._pos = self.get_pos()
            if not on_kivy_3():
                self._sound.stop()
                self._sound.state="stop"
            else:
                self._sound.pause()
        self._paused = True
        self._playing = False
        self._send_playing_state_to_viewmodel(False)

    def seek(self, seconds):
        if self._sound is None:
            return
        self._pos = float(max(0.0, seconds))
        self._sound.seek(self._pos)

    def get_pos(self):
        if self._sound is None:
            return 0.0
        if self._paused:
            return self._pos
        pos = self._sound.get_pos()
        if pos is not None:
            self._pos = float(pos)
        return self._pos

    def get_length(self):
        """Length may only be known after the sound is loaded (no on_load)."""
        if self._sound is not None and self._sound.length and self.state == "play":
            self._length = float(self._sound.length)
        return self._length


from ui.widgets.spinner import remove_spinner, show_spinner

pb = None
class PlaybackRepository:
    """Owns the audio engine and the media notification.

    The rest of the app asks for tracks and commands; it never sees a
    Kivy ``Sound`` or the Android notification.
    """

    _frm_service = None
    pos_frm_service=0
    length_frm_service=0
    playing_state_frm_service=False
    def __init__(self):
        global pb
        pb = self
        self._controller = None
        self._notification = None
        self._loop = False
        self._on_track_end = None
        self._on_next = None
        self._on_previous = None
        self._sync_playing_state = None # simply tells the view model when music has been pause or played

    # --- wiring -------------------------------------------------------------
    def set_on_playing_state_change(self, callback):
        """Mirror the engine's play/pause state into the view model."""
        self._sync_playing_state = callback
        if self._controller is not None:
            self._controller.set_on_playing_state_change(callback)

    def set_on_track_end(self, callback):
        """The callback the engine calls when a track finished on its own."""
        self._on_track_end = callback

    def set_transport_callbacks(self, on_next=None, on_previous=None):
        """The callbacks the notification's next/previous buttons use."""
        if self._frm_service:
            return
        self._on_next = on_next
        self._on_previous = on_previous

    # --- engine -------------------------------------------------------------
    @property
    def has_controller(self):
        """Whether a track is loaded."""
        return self._controller is not None

    @property
    def source(self):
        """The path of the loaded track (None when nothing is loaded)."""
        return self._controller.source if self._controller else None

    @property
    def state(self):
        """``'play'``, ``'pause'`` or ``'stop'``."""
        if self._frm_service:
            return self.playing_state_frm_service
        return self._controller.state if self._controller else "stop"

    @property
    def is_playing(self):
        return self.state == "play"

    @property
    def loop_enabled(self):
        return self._loop

    def set_loop(self, enabled):
        """Repeat the current track."""
        self._loop = bool(enabled)
        bc_sender.send_broadcast("loop", {"value": self._loop})
        # if self._controller is not None:
        #     self._controller.loop = self._loop

    def _load_song_in_service(self, path, play_queue):
        self.pos_frm_service = 0
        self.length_frm_service = 0
        self.playing_state_frm_service = False
        self._frm_service = True
        _send_new_track_and_play_queue(path, play_queue)

    def load(self, path, play_queue, callback):
        """Load ``path`` and return whether it worked."""
        print(f"ServiceHelper.status: {ServiceHelper.status}")

        def run_load_song_and_vm_callback(status):
            self._load_song_in_service(path, play_queue)
            if callback:
                callback(status)
        if ServiceHelper.status == "failed":
            start_service_in_thread(callback=lambda state: ServiceHelper()._set_status(state))
            # using _set_status to bypass setting `status` to "starting" in ServiceHelper.start_via_thread()
            # to avoid infinite spinner

        if ServiceHelper.status == "starting":
            print("still initializing service, showing spinner and polling for \"running\" status")
            self.release() #_stop_ui_sound_loader, this is for when UI is currently controlling SoundLoader,
            # but android is ready to move to service this can happen when,
            # the User stops the service too many times and android blocks it, then Melo successfully starts it 5 mins later
            show_spinner()
            set_off_polling_thread_to_wait_for_service_to_enter_running_state(callback=run_load_song_and_vm_callback)
            return
        elif ServiceHelper.status == "running":
            self.release() # _stop_ui_sound_loader
            run_load_song_and_vm_callback(True)
            return

        if self._controller is None:
            self._controller = KivySoundController()
            self._controller.set_on_playing_state_change(self._sync_playing_state)
            self._controller.set_on_track_end(self._handle_track_end)
        callback(self._controller.load(path))

    def play(self):
        # return
        if self._frm_service:
            bc_sender.send_broadcast("state", {"value": "play"})
        elif self._controller is not None:
            self._controller.play()

        pass

    def pause(self):
        if self._frm_service:
            bc_sender.send_broadcast("state", {"value": "pause"})
        elif self._controller is not None:
            self._controller.pause()
        pass

    def seek(self, seconds):
        if self._frm_service:
            self.pos_frm_service = seconds
            bc_sender.send_broadcast("pos", {"value": seconds})
            return
        if self._controller is not None:
            self._controller.seek(seconds)
        else:
            logger.warning("Cannot seek without controller.")

    def get_position(self):
        """The playback position in seconds."""
        if self._frm_service:
            return self.pos_frm_service
        return self._controller.get_pos() if self._controller else 0.0

    def get_length(self):
        """The length of the loaded track in seconds (0 when unknown)."""
        if self._frm_service:
            return self.length_frm_service
        return self._controller.get_length() if self._controller else 0.0

    def stop(self):
        if self._controller is not None:
            self._controller.stop_playback()

    # --- notification -------------------------------------------------------
    def set_now_playing(self, title, artist):
        """Show ``title``/``artist`` in the media notification."""
        if self._frm_service or self._controller is None:
            return
        
        self._notification = _media_notification()(
            mediaController=self._controller,
            on_next=self._on_next,
            on_previous=self._on_previous,
        )
        self._notification.setNowPlaying(str(title), artist)
        self.sync_notification()

    def sync_notification(self):
        """Push the current playback state into the notification."""
        if self._notification is not None:
            self._notification.syncPlaybackState()

    def release(self):
        """Stop the playback and tear the notification down."""
        if self._controller is not None:
            self._controller.stop_playback()
        if self._notification is not None:
            try:
                self._notification.release()
            except Exception as error:
                logger.exception("error releasing notification: %s", error)
            self._notification = None

    # --- internals ----------------------------------------------------------
    def _handle_track_end(self, source_from_fgs):
        """The engine finished a track: tell the view model about it."""
        callback = self._on_track_end
        if callback is None:
            return
        try:
            callback(source_from_fgs=source_from_fgs)
        except Exception as error:
            logger.debug("track end callback failed: %s", error)


def handle_display_current_song_action(dict_data):
    source = get_value_from_dict(dict_data,"source")
    print(f"handle_display_current_song_action: {source}")
    if pb:
        print("got in")
        pb._handle_track_end(source_from_fgs = source)
        # PlayerViewModel._on_track_end

    pass

def handle_display_current_playback_state_action(dict_data):
    value = get_value_from_dict(dict_data,"value")
    print(f"handle_display_current_playback_state_action: {value}")

    pb.playing_state_frm_service = value == "play"
    pb._sync_playing_state(value == "play")
    pass

def handle_display_current_playback_pos_action(dict_data):
    length = get_value_from_dict(dict_data,"length")
    pos = get_value_from_dict(dict_data,"pos")
    if isinstance(pb,PlaybackRepository):
        pb.length_frm_service=length
        pb.pos_frm_service=pos
        # print("psst")
    # print(f"pos and length: {pos}, {length}")

def _send_new_track_and_play_queue(track_path, play_queue):
    # bc_sender.send_broadcast("song_change", {'source': '/stoe/a.mp3', "list_of_songs": ["a.mp3","b.mp3"]})
    paths = [each_item.path for each_item in play_queue]
    print(f"isinstance(value, list) {isinstance(paths, list)} and {all(isinstance(i, str) for i in paths)}")
    bc_sender.send_broadcast("song_change", {"source": track_path, "list_of_songs":paths})

bc_receiver = BroadcastReceiverCustom()
bc_receiver.attach_callback("display_current_song", handle_display_current_song_action)
bc_receiver.attach_callback("display_current_playback_state", handle_display_current_playback_state_action)
bc_receiver.attach_callback("display_current_playback_pos", handle_display_current_playback_pos_action)
bc_receiver.start()
