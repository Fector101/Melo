# services/my_player.py
import time

from android_notify.config import get_package_name
from utils.service_tools.full_duplex import BroadcastReceiverCustom, BroadcastSender

package = get_package_name()

i =0
while i < 5*60:
    i+=1
    time.sleep(60)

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


class BroadcastSender:

    @staticmethod
    def get_bundle(dict_data:dict):
        bundle = Bundle()
        for key, value in dict_data.items():
            data_type = type(value)
            print(f"{key}: {value}->{data_type}")

            if data_type == str:
                bundle.putString(key, value)
            elif data_type == float: # Python floats are doubles
                bundle.putDouble(key, value)
        return bundle

    def send_broadcast(self, action, dict_data:dict):
        context = get_python_activity_context()
        intent = Intent(package + '.' + action)
        intent.setPackage(package)
        bundle = self.get_bundle(dict_data)
        intent.putExtras(bundle)
        context.sendBroadcast(intent)

# listeners attached to a channel name were they'll receive a dict as data
# sent from service to ui
bc_sender = BroadcastSender()
bc_sender.send_broadcast("song_change", {'source': '/stoe/a.mp3'}) # no need for next and prev only highlight the song playing
bc_sender.send_broadcast("state", {"value": "pause"})
bc_sender.send_broadcast("pos", {"value": 0})

# sent from ui to service
bc_sender = BroadcastSender()
bc_sender.send_broadcast("song_change", {'source': '/stoe/a.mp3', "list_of_songs": ["a.mp3","b.mp3"]})
bc_sender.send_broadcast("state", {"value": "pause"})
bc_sender.send_broadcast("pos", {"value": 0})
bc_sender.send_broadcast("prev", {})
bc_sender.send_broadcast("next", {})

class BroadcastReceiverCustom:
    def __init(self):
        self.br = BroadcastReceiver(
           self.on_broadcast,
            actions=[package + ".ACTION_STOP", package + ".ACTION_SKIP"],
        )
        self.br.start()
        # similar to an express server (route, function)
        # function - receivers a data dict
        self.map_data = {}

    def on_broadcast(self, _, intent):
        action = intent.getAction()
        bundle = intent.getExtras()
        dict_data = self.get_dict_data(bundle)
        self.dispatch_callback(action, dict_data)

    @staticmethod
    def get_dict_data(bundle):
        gotten_data_object = {}
        if bundle:
            for key in bundle.keySet().toArray():
                value = bundle.get(key)
                gotten_data_object[key] = value
        return gotten_data_object

    def attach_callback(self, route, callback):
        self.map_data[route] = callback

    def dispatch_callback(self, route, dict_data):
        if route in self.map_data:
            self.map_data[route](dict_data)
        elif route not in self.map_data:
            print(f"Unknown Route: {route!r}")

    def stop(self):
        self.br.stop()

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

# song_change - str - source <- it will be a uri of the song in list
# state - str - "play" or "pause"
# pos - float - value

# UI listening to service
def handle_song_change_action(dict_data):
    source = dict_data["source"]
    pass

def handle_state_action(dict_data):
    value = dict_data["value"]
    pass

def handle_pos_action(dict_data):
    value = dict_data["value"]
    pass

bc_receiver = BroadcastReceiverCustom()
bc_receiver.attach_callback("song_change", handle_song_change_action)
bc_receiver.attach_callback("state", handle_state_action)
bc_receiver.attach_callback("pos", handle_pos_action)


# services/my_player.py

# Keep a reference. An unreferenced receiver can be collected and stop receiving.

notification = Notification(title="Service controls")
notification.addButton("Stop", action=package + ".ACTION_STOP", dynamic=True)
notification.addButton("Skip", action=package + ".ACTION_SKIP", dynamic=True)
notification.start_foreground_service()

i =0
while i < 5*60:
    i+=1
    time.sleep(60)


