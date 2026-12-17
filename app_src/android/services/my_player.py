# services/my_player.py
import os
import time


from android.broadcast import BroadcastReceiver  # type: ignore

from android_notify.config import get_package_name, get_python_activity_context
from android_notify.internal.java_classes import Intent, Bundle

package = get_package_name()

i =0
while i < 5*60:
    i+=1
    time.sleep(60)

# If inactive for 2 hrs end service
# Build a way to easily communicate to "service from ui" and "ui from service"
# ui tells service to pause,skip song
# service tells ui when song has been pause,skip from playlist through a track reaching it's end or notification

# source - "title, message" - str (events)
# progress value - float (events)
# pause/play - boolean (events)
# skip/prev - (events)

# PLAN
# received by service - made by user interaction to app UI
# name - arg - type

# song_change - source - str
# state - str - "play" or "pause"# skip
# pos - float - value
# prev - no_arg
# next - no_arg

# received by UI - made by notification and song of end
# name - type - arg

# song_change - str - source
# state - str - "play" or "pause"
# pos - float - value

# no skip, prev - app won't use index to change songs it'll use source - i.e. uri,path - song_change
# no sending around titles and artists


class BroadcastSender:

    def get_bundle(self, dict_data:dict):
        bundle = Bundle()
        for key, value in dict_data.items():
            data_type = type(value)
            print(f"{key}: {value}->{data_type}")

            if data_type == str:
                bundle.putString(key, value)
            elif data_type == float: # Python floats are doubles
                bundle.putDouble(key, value)


    @staticmethod
    def _send_broadcast(action):
        context = get_python_activity_context()
        intent = Intent(package + '.' + action)
        intent.setPackage(package)
        context.sendBroadcast(intent)


def on_start(self):
    self.br = BroadcastReceiver(
        on_broadcast,
        actions=[package + ".ACTION_STOP", package + ".ACTION_SKIP"],
    )
    self.br.start()

def on_broadcast(self, context, intent):
    action = intent.getAction()

self.br.stop()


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


