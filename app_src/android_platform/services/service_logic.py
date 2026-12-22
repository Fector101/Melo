import os, time
os.environ["ANDROID_NOTIFY_NO_ANDROIDX"] = "1"

from kivy.core.audio_output import SoundLoader  # type: ignore

from android_notify.config import get_package_name
from android_notify.media import MediaNotification

from utils.service_tools.full_duplex import BroadcastReceiverCustom

package = get_package_name()

current_sound_index = -1
received_songs = []
sound = None


def get_value_from_dict(dict_data, key):
    if key in dict_data:
        return dict_data[key]
    else:
        print(f"'{key}' not found in dictionary, available keys: {dict_data.keys()}")
        return ""


def handle_song_change_action(dict_data):
    if not dict_data:
        print("Warning expected 'source:str' and 'list_of_songs:str[]'")
        return

    source = get_value_from_dict(dict_data, "source")
    list_of_songs = get_value_from_dict(dict_data, "list_of_songs")
    print(f"""
    source: {source}
    list_of_songs: {len(list_of_songs)}
    """)
    play_song(source, list_of_songs)


def handle_state_action(dict_data):
    value = get_value_from_dict(dict_data,"value")
    print(f"handle_state_action: {value}")


def handle_pos_action(dict_data):
    value = get_value_from_dict(dict_data,"value")
    print(f"handle_pos_action: {value}")


def handle_prev_action(dict_data):
    # value = dict_data["value"]
    print(f"handle_prev_action: {dict_data}")


def handle_next_action(dict_data):
    # value = dict_data["value"]
    print(f"handle_next_action: {dict_data}")


bc_receiver = BroadcastReceiverCustom()
bc_receiver.attach_callback("song_change", handle_song_change_action)
bc_receiver.attach_callback("state", handle_state_action)
bc_receiver.attach_callback("pos", handle_pos_action)
bc_receiver.attach_callback("prev", handle_prev_action)
bc_receiver.attach_callback("next", handle_next_action)
bc_receiver.start()


# Make sure service lives for at least 5 mins
# End service if not in play state for more than 4 hours


def _end_of_sound(*args):
    global current_sound_index

    next_index = current_sound_index + 1
    new_song_path = received_songs[next_index] if next_index < len(received_songs) else ""
    if not new_song_path:
        print(f"No next song, {next_index < len(received_songs)}, {current_sound_index}")
        return

    current_sound_index = next_index
    play_song(source=new_song_path, list_of_songs=received_songs)


def _play_prev_sound(*args):
    global current_sound_index

    prev_index = current_sound_index - 1
    new_song_path = received_songs[prev_index] if prev_index > 0 else ""
    if not new_song_path:
        print(f"No next song, {prev_index > 0}, {current_sound_index}")
        return

    current_sound_index = prev_index
    play_song(source=new_song_path, list_of_songs=received_songs)


def play_song(source:str, list_of_songs:list):
    global current_sound_index, received_songs, sound

    if sound is not None:
        sound.stop()

    sound = SoundLoader.load(source)
    sound.bind(on_eos=_end_of_sound)
    sound.play()

    notification = MediaNotification(
        mediaController=sound,
        on_next=_end_of_sound,
        on_previous=_play_prev_sound
    )
    notification.setNowPlaying(
        os.path.splitext(os.path.basename(source))[0], "Example Artist"
    )
    notification.start_foreground_service()
    current_sound_index = list_of_songs.index(source)
    received_songs = list_of_songs
    print(f"current_sound_index: {current_sound_index}")



foreground_service_alive = True
while foreground_service_alive:
    time.sleep(1)
