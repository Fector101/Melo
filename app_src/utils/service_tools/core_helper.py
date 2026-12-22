import time
from datetime import datetime


service_start_time = time.monotonic()


def fmt(s):
    return f"{int(s//3600)}h {int((s%3600)//60)}m {int(s%60)}s"


def start_service():
    try:
        from android import mActivity  # type: ignore
        from jnius import autoclass

        context = mActivity.getApplicationContext()
        service_name = "Myplayer"
        service = autoclass(context.getPackageName() + '.Service' + service_name.capitalize())
        service.start(mActivity, "")
    except Exception as e:
        print(f"Failed to start service: {e}")


def get_formatted_now():
    now = datetime.now()
    formatted = now.strftime("%A %d %b, %Y - %-I:%M%p")
    return formatted


def make_sure_service_runs_for_at_least_5mins():
    exhausted_time = time.monotonic() - service_start_time
    five_minutes = 5 * 60

    while exhausted_time < five_minutes:
        print(f"Waiting for {fmt(five_minutes - exhausted_time)}")
        time.sleep(1)
        exhausted_time = time.monotonic() - service_start_time
