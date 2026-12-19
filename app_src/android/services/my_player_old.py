import time

from android_notify.config import get_package_name
from utils.service_tools.full_duplex import BroadcastReceiverCustom

package = get_package_name()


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
