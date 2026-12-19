#
# from android.broadcast import BroadcastReceiver  # type: ignore
# from android_notify.internal.android import get_active_notification_ids
#
# from android_notify import Notification
# from android_notify.internal.permissions import has_notification_permission
# from android_notify.config import get_package_name
#
# print(f"Ids: {get_active_notification_ids()}")
# package = get_package_name()
# action = package + ".check_state"
#
# n = Notification(title="Notification goy")
# n.addButton(text="check", dynamic=True, action = action)
# n.send()
#
# def check_state(v,vv):
#     n.updateTitle(str(has_notification_permission()))
#
# br = BroadcastReceiver(
# check_state,
#     actions=[action],
# )
# br.start()
#
#
# import time
# i = 0
# while i <  60:
#     i += 1
#     time.sleep(60)
# ---------------------------------------------------------------------------------------------------------------------

# # services/my_player.py
# import os
# import time
#
# os.environ["ANDROID_NOTIFY_NO_ANDROIDX"] = "1"
#
# from kivy.core.audio_output import SoundLoader
# from android_notify.media import MediaNotification
#
# source = "/storage/emulated/0/Ringtones/test.mp3"
#
# sound = SoundLoader.load(source)
# sound.play()
#
# notification = MediaNotification(mediaController=sound)
# notification.setNowPlaying(
#     os.path.splitext(os.path.basename(source))[0], "Example Artist"
# )
# notification.start_foreground_service()
#
# print("Foreground service started...")
#
# i = 0
# while i < 5 * 60:
#     i += 1
#     time.sleep(60)
# ---------------------------------------------------------------------------------------------------------------------
# services/my_player.py
import time

from android_notify.config import get_package_name
from utils.service_tools.full_duplex import BroadcastReceiverCustom, BroadcastSender

package = get_package_name()


# If inactive for 2 hrs end service
# Build a way to easily communicate to "service from ui" and "ui from service"
# ui tells service to pause,skip song
# service tells ui when song has been pause,skip from playlist through a track reaching its end or notification

# source - "title, message" - str (events)
# progress value - float (events)
# pause/play - boolean (events)
# skip/prev - (events)

# PLAN
# received by service - made by user interaction to app UI
# name - arg - type


# song_change - {source, list_of_song} - str
# state - str - "play" or "pause
# pos - float - value
# prev - no_arg
# next - no_arg

# received by UI - made by notification and song of end
# name - type - arg

# song_change - str - source <- it will be a uri of the song in list
# state - str - "play" or "pause"
# pos - float - value

# no skip, prev - app won't use index to change songs it'll use source - i.e. uri,path - song_change
# no sending around titles and artists


# # listeners attached to a channel name were they'll receive a dict as data
# # sent from service to ui
# bc_sender = BroadcastSender()
# bc_sender.send_broadcast("song_change", {'source': '/stoe/a.mp3'}) # no need for next and prev only highlight the song playing
# bc_sender.send_broadcast("state", {"value": "pause"})
# bc_sender.send_broadcast("pos", {"value": 0})


# service listening to UI
def handle_song_change_action(dict_data):
    source = dict_data["source"]
    list_of_songs = dict_data["list_of_songs"]
    print(f"""
    source: {source}
    list_of_songs: {list_of_songs}
    """)
    pass

def handle_state_action(dict_data):
    value = dict_data["value"]
    print(f"handle_state_action: {value}")

def handle_pos_action(dict_data):
    value = dict_data["value"]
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


i =0
while i < 5*60:
    i+=1
    time.sleep(60)

# song_change - str - source <- it will be a uri of the song in list
# state - str - "play" or "pause"
# pos - float - value

# # UI listening to service
# def handle_song_change_action(dict_data):
#     source = dict_data["source"]
#     pass
#
# def handle_state_action(dict_data):
#     value = dict_data["value"]
#     pass
#
# def handle_pos_action(dict_data):
#     value = dict_data["value"]
#     pass
#
# bc_receiver = BroadcastReceiverCustom()
# bc_receiver.attach_callback("song_change", handle_song_change_action)
# bc_receiver.attach_callback("state", handle_state_action)
# bc_receiver.attach_callback("pos", handle_pos_action)
# ---------------------------------------------------------------------------------------------------------


#
# # services/my_player.py
#
# # Keep a reference. An unreferenced receiver can be collected and stop receiving.
#
# notification = Notification(title="Service controls")
# notification.addButton("Stop", action=package + ".ACTION_STOP", dynamic=True)
# notification.addButton("Skip", action=package + ".ACTION_SKIP", dynamic=True)
# notification.start_foreground_service()
#
# i =0
# while i < 5*60:
#     i+=1
#     time.sleep(60)
#
#
