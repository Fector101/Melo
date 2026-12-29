import os
import logging
import traceback
os.environ["ANDROID_NOTIFY_NO_ANDROIDX"] = "1"

from android_notify import logger as android_notify_logger
from utils.service_tools.core_helper import get_formatted_now, make_sure_service_runs_for_at_least_5mins


android_notify_logger.setLevel(logging.WARNING)

print(f"[melo] Playback service started: {get_formatted_now()}")


try:
    # Avoids process getting marked as bad because of foreseen edge case
    import android_platform.services.service_logic
except Exception as fatal_error_running_service_logic:
    print(f"\nfatal_error_running_service_logic: {fatal_error_running_service_logic}\n")
    traceback.print_exc()


# Avoiding
# D ProcessStarter: proc frequent died! proc = io.github.fector101.melo:service_Meloplayer callerPkg = io.github.fector101.melo
# W ActivityManager: Unable to launch app io.github.fector101.melo/11000 for service Intent { cmp=io.github.fector101.melo/.ServiceMeloplayer }: process is bad
make_sure_service_runs_for_at_least_5mins()
print(f"[melo] Playback service ended: {get_formatted_now()}")
