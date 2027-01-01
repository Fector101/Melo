import os, time
import threading

from kivy.clock import Clock
from kivy.core.audio_output import SoundLoader  # type: ignore

from android_notify.config import get_package_name, on_android_platform
from android_notify.media import MediaNotification
from android_notify.config import get_python_activity_context
from android_notify.internal.java_classes import Uri


from core.constants import TICK_INTERVAL, RESTART_AFTER
from utils.service_tools.service_bridge import BroadcastReceiverCustom, get_value_from_dict, BroadcastSender

if on_android_platform():
    from android_notify.internal.java_classes import _LazyJavaClass
    MediaMetadataRetriever = _LazyJavaClass("MediaMetadataRetriever", 'android.media.MediaMetadataRetriever')
else:
    from android_notify.internal.facade import MediaMetadataRetriever


package = get_package_name()

is_init=True
current_sound_path = None
current_sound_index = -1
received_songs = []
sound = None
notification = None
seek_interval = None
looping=False


def handle_song_change_action(dict_data):
    print("handle_song_change_action")
    if not dict_data:
        print("Warning expected 'source:str' and 'list_of_songs:str[]'")
        return

    source = get_value_from_dict(dict_data, "source")
    list_of_songs = get_value_from_dict(dict_data, "list_of_songs") or []
    print(f"""
    source: {source}
    list_of_songs: {len(list_of_songs)}
    """)
    play_song(source, list_of_songs)


def handle_state_action(dict_data):
    # basicaly a toogle play function
    value = get_value_from_dict(dict_data,"value")
    print(f"handle_state_action: {value}")
    if not sound:
        print("No sound object")

    if sound.state == "pause":
        sound.resume()
    elif sound.state == "play":
        sound.pause()
    else:
        print(f"Unknown state: {sound.state}")


def handle_pos_action(dict_data):
    value = get_value_from_dict(dict_data,"value")
    print(f"handle_pos_action: {value}")
    if sound:
        sound.seek(value)
    if notification:
        notification.syncPlaybackState()


def handle_loop_action(dict_data):
    global looping
    value = dict_data["value"]
    print(f"handle_loop_action: {dict_data}, value: {value}")
    if not sound:
        return
    looping = value


def handle_listen_to_ui_restart_action(dict_data):
    print("handle_listen_to_ui_restart_action")
    # value = dict_data["value"]
    # TODO send which queue `received_songs` is from so ui can use proper queue instead of library queue
    bc_sender.send_broadcast("service_state",
                                 {
                                     "value": "running",
                                     "source": current_sound_path, # source is only used on restart
                                     "is_playing": sound.state == "play" if sound else False
                                     # "list_of_songs": received_songs
                                 })


def handle_task_removed_action():
    # Android service callback: task swiped away from recents.
    # Add swipe-away behavior here (runs in the service process).
    print("[melo] onTaskRemoved: app task swiped away")
    handle_state_action({"value": "pause"})


_task_removed_listener = None


def _register_task_removed_listener():
    global _task_removed_listener
    if not on_android_platform():
        return
    try:
        from jnius import PythonJavaClass, java_method, autoclass as _autoclass

        class _TaskRemovedListener(PythonJavaClass):
            __javainterfaces__ = ['org/melo/service/TaskRemovedBridge$TaskRemovedListener']
            __javacontext__ = 'app'

            @java_method('()V')
            def onTaskRemoved(self):
                handle_task_removed_action()

        TaskRemovedBridge = _autoclass('org.melo.service.TaskRemovedBridge')
        _task_removed_listener = _TaskRemovedListener()
        TaskRemovedBridge.setListener(_task_removed_listener)
        print("[melo] TaskRemoved listener registered")
    except Exception as error:
        print(f"[melo] TaskRemoved listener not registered: {error}")

bc_sender = BroadcastSender()
bc_receiver = BroadcastReceiverCustom()
bc_receiver.attach_callback("song_change", handle_song_change_action)
bc_receiver.attach_callback("state", handle_state_action)
bc_receiver.attach_callback("pos", handle_pos_action)
bc_receiver.attach_callback("loop", handle_loop_action)
bc_receiver.attach_callback("listen_to_ui_restart", handle_listen_to_ui_restart_action)

bc_receiver.start()
_register_task_removed_listener()


# TODO End service if not in play state for >= 4 hours


def _end_of_sound(_sound=None, *args):
    global current_sound_index
    # print(f"_end_of_sound, sound:{_sound}")

    if _sound and looping:
        # _end_of_sound has two callers kivy sound and notification when there is a _sound object, it means it's being called by kivy
        _restart_playing_song()
        return

    next_index = current_sound_index + 1
    new_song_path = received_songs[next_index] if next_index < len(received_songs) else ""
    if not new_song_path:
        print(f"No next song, {next_index < len(received_songs)}, {current_sound_index}")
        return

    current_sound_index = next_index
    play_song(source=new_song_path, list_of_songs=received_songs)
    bc_sender.send_broadcast("display_current_song", {"source":new_song_path})


def _restart_playing_song(resume=True):
    """Restart the loaded track from 0, optionally resuming playback."""
    if not sound:
        return
    sound.seek(0)
    bc_sender.send_broadcast("display_current_playback_pos",
        {"length": sound.length, "pos": 0}
    )
    if resume: # keeps the song paused state when user clicks prev btn
        sound.play()
    notification.syncPlaybackState()


def _should_prev_button_only_restart_playing_song() -> bool:
    """Helper to check if when previous btn is clicked, should player go to previous song or restart current song"""
    # If we're >3s into the current track, restart it instead.
    if not sound:
        print("sound object is None can't get pos")
        return False
    return sound.get_pos() > RESTART_AFTER


def _play_prev_sound(*args):
    global current_sound_index
    _end_seek_updates()

    if _should_prev_button_only_restart_playing_song():
        _restart_playing_song(resume=sound.state == "play")
        _start_seek_updates()
        return

    prev_index = current_sound_index - 1
    new_song_path = received_songs[prev_index] if prev_index > -1 else ""
    if not new_song_path:
        print(f"No next song, {prev_index > 0}, {current_sound_index}")
        return

    current_sound_index = prev_index
    play_song(source=new_song_path, list_of_songs=received_songs)
    bc_sender.send_broadcast("display_current_song", {"source":new_song_path})


def _play_state_changed(*args):
    if notification:
        notification.syncPlaybackState()
    sound_state = sound.state if sound else "stop"
    print(f"_play_state_changed: {sound_state}")
    if sound_state == "play":
        _start_seek_updates()
    else:
        _end_seek_updates()

    bc_sender.send_broadcast("display_current_playback_state", {"value": sound_state})




def _broadcast_pos():
    if not sound:
        return
    pos = sound.get_pos()
    length = sound.length
    bc_sender.send_broadcast("display_current_playback_pos", {"length": length, "pos": pos})


def _start_seek_updates():
    global seek_interval, sound
    _end_seek_updates()
    if not sound:
        return

    _broadcast_pos()
    seek_interval = Clock.schedule_interval(lambda dt: _broadcast_pos(), TICK_INTERVAL)


def _end_seek_updates():
    global seek_interval
    if seek_interval:
        seek_interval.cancel()
        seek_interval = None


def _release_sound(player):
    if player is None:
        return
    player.unbind(on_eos=_end_of_sound, state=_play_state_changed)
    player.stop()
    player.unload()


def play_song(source:str, list_of_songs:list):
    global current_sound_index, received_songs, sound, notification, is_init, current_sound_path

    _end_seek_updates()
    if sound is not None:
        _release_sound(sound)

    sound = SoundLoader.load(source, audio_output_provider="android")
    current_sound_path = source

    if sound is None:
        print(f"[melo] SoundLoader.load returned None for {source!r}")
        return

    sound.bind(
        on_eos=_end_of_sound,
        state = _play_state_changed
    )
    sound.play()

    notification = MediaNotification(
        mediaController=sound,
        on_next=_end_of_sound,
        on_previous=_play_prev_sound
    )
    if is_init:
        is_init = False
        notification.start_foreground_service()

    thread_title_and_artist_retrieve(source=source, callback=update_display_title_and_artist)

    current_sound_index = list_of_songs.index(source)
    received_songs = list_of_songs
    _start_seek_updates()


def update_display_title_and_artist(title,artist):
    if notification:
        notification.setNowPlaying(title, artist)


def thread_title_and_artist_retrieve(source, callback):

    source = str(source)
    def values_getter():
        retriever = None
        title = None
        artist = ""
        try:
            retriever = MediaMetadataRetriever()

            if str(source).startswith("content://"):
                context = get_python_activity_context()
                retriever.setDataSource(context, Uri.parse(source))
            else:
                retriever.setDataSource(source)

            # 7 and 2 works on all android vers using static value, tested and it seems faster
            # MediaMetadataRetriever.METADATA_KEY_TITLE) == 7
            # MediaMetadataRetriever.METADATA_KEY_ARTIST == 2
            title = retriever.extractMetadata(7)
            artist = retriever.extractMetadata(2) or "Unknown Artist"

            if not title:
                if source.startswith("content://"):
                    title = "Unknown Title"
                else:
                    title = os.path.splitext(os.path.basename(source))[0]
        finally:
            if retriever:
                retriever.release()

        callback(title = title, artist = artist)

    threading.Thread(target=values_getter, daemon=True).start()


bc_sender.send_broadcast("service_state",
                         {
                             "value":"running",
                             "source": '',
                             "is_playing":""
                             # "list_of_songs":received_songs
})

foreground_service_alive = True
while foreground_service_alive:
    deadline = time.monotonic() + 1
    while time.monotonic() < deadline:
        Clock.tick()
