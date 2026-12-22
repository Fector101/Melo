import traceback
from utils.service_tools.full_duplex import BroadcastReceiverCustom

# from android.services.core_helper import get_formatted_now, make_sure_service_runs_for_at_least_5mins
# 12-21 09:12:36.759 30121 30183 I Myplayer:   File "/home/fabian/Documents/python-android/.buildozer/android/app/android/services/my_player.py", line 2, in <module>
# 12-21 09:12:36.759 30121 30183 I Myplayer: ModuleNotFoundError: No module named 'android.services'
# 12-21 09:12:36.759 30121 30183 I python  : Python for android ended.
from core_helper import get_formatted_now, make_sure_service_runs_for_at_least_5mins
# 12-21 09:28:34.159 11970 12034 I Myplayer: Traceback (most recent call last):
# 12-21 09:28:34.159 11970 12034 I Myplayer:   File "/home/fabian/Documents/python-android/.buildozer/android/app/android/services/my_player.py", line 8, in <module>
# 12-21 09:28:34.159 11970 12034 I Myplayer: ModuleNotFoundError: No module named 'core_helper'
# 12-21 09:28:34.159 11970 12034 I python  : Python for android ended.

print(f"[melo] Playback service started: {get_formatted_now()}")


try:
    # import android.services.service_logic
    import service_logic
except Exception as fatal_error_running_service_logic:
    print(f"fatal_error_running_service_logic: {fatal_error_running_service_logic}")
    traceback.print_exc()


make_sure_service_runs_for_at_least_5mins()
print(f"[melo] Playback service ended: {get_formatted_now()}")
