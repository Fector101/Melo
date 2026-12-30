import os
import threading
import time
from datetime import datetime
from functools import lru_cache


import jnius.jnius

from android_notify.config import get_package_name, on_android_platform, app_storage_path

from utils.service_tools.full_duplex import BroadcastReceiverCustom, get_value_from_dict

service_start_time = time.monotonic()


def fmt(s):
    return f"{int(s//3600)}h {int((s%3600)//60)}m {int(s%60)}s"


def start_service():
    try:
        from jnius import autoclass
        mActivity = get_mActivity()
        context = mActivity.getApplicationContext()
        service_name = "Meloplayer"
        service = autoclass(context.getPackageName() + '.Service' + service_name.capitalize())
        service.start(mActivity, "")
    except Exception as e:
        print(f"Failed to start service: {e}")


def get_formatted_now():
    now = datetime.now()
    formatted = now.strftime("%A %d %b, %Y - %-I:%M%p")
    return formatted

# txt_path = os.path.join(app_storage_path(),"service_start_time.txt")
# print(f"txt_path: {txt_path}")
# with open(txt_path, mode="w", encoding="utf-8") as start_file:
#     start_file.write(get_formatted_now()+"\n")


def make_sure_service_runs_for_at_least_5mins():
    exhausted_time = time.monotonic() - service_start_time
    five_minutes = 5 * 60

    while exhausted_time < five_minutes:
        print(f"Waiting for {fmt(five_minutes - exhausted_time)}")
        time.sleep(1)
        exhausted_time = time.monotonic() - service_start_time



@lru_cache(maxsize=1)
def get_mActivity():
    try:
        from android import mActivity  # type: ignore
        return mActivity
    except (ModuleNotFoundError, ImportError):
        print("Failed to load mActivity")
        return None


def __load_thread_class(class_name):
    # Find the app's generated service class via the app class loader so this
    # works from background threads (JNI FindClass cannot see app dex classes
    # on natively-attached threads). Avoids autoclass()'s slow full-hierarchy
    # reflection and sidesteps pyjnius 1.7.0's corrupted Class.getMethod /
    # forName signatures.
    mActivity = get_mActivity()
    class_loader = mActivity.getClass().getClassLoader()
    return class_loader.loadClass(class_name)


def start_service_in_thread(service_name= "Meloplayer", callback=None):
    def thread_safer_service_starter():
        try:
            mActivity = get_mActivity()
            service_class = get_package_name() + '.Service' + service_name.capitalize()
            service = __load_thread_class(service_class)
            method = __get_static_method(service=service,method_name='start', argc=2)
            method.invoke(None, (mActivity, "dude"))
            if callback:
                callback("starting")
        except jnius.jnius.JavaException as e_:
            print(f"Thread failed to start service: {e_}")
            if callback:
                callback("failed")


    threading.Thread(target=thread_safer_service_starter).start()


_method_cache = {}
def __get_static_method(service, method_name, argc):
    global _method_cache

    key = (method_name, argc)
    if key in _method_cache:
        return _method_cache[key]

    __ensure_method_invoke()
    for method in service.getMethods():
        if method.getName() == method_name and len(method.getParameterTypes()) == argc:
            _method_cache[key] = method
            return method
    raise Exception(
        "No static method {0} with {1} arguments on {2}".format(method_name, argc, "Meloplayer"))


def __ensure_method_invoke():
    # The manual java.lang.reflect.Method wrapper in pyjnius 1.7.0 lacks
    # `invoke`; add it (idempotent) before we enumerate methods and call it.
    from jnius import JavaMethod
    from jnius.reflect import Method
    if not hasattr(Method, 'invoke'):
        Method.invoke = JavaMethod('(Ljava/lang/Object;[Ljava/lang/Object;)Ljava/lang/Object;')

# singleton
# if service not running start service
# when service started set status
# if tapping track and service not started try to start

class ServiceHelper:
    _instance = None
    status = 'idle'
    service_name= "Meloplayer"
    bc_receiver=None

    def __new__(cls):
        if cls._instance is None:
            print('Creating new instance')
            cls.bc_receiver = BroadcastReceiverCustom()
            cls.bc_receiver.attach_callback("service_state", cls.handle_service_state_action)
            cls.bc_receiver.start()
            cls._instance = super().__new__(cls)
        else:
            print("Already initialized")
        return cls._instance

    @classmethod
    def start_via_thread(cls):
        if cls._instance is None:
            cls._instance = cls()
        cls.status = 'starting'
        def set_status(status): # starting and failed
            cls.status = status
            print(f"status changed: {cls.status}")

        print("Starting service")
        start_service_in_thread(callback=set_status)

    @classmethod
    def handle_service_state_action(cls,dict_data):
        value = get_value_from_dict(dict_data, "value")
        print(f"handle_service_state_action: {value}")
        cls.status = value


def set_off_polling_thread_to_wait_for_service_to_enter_running_state(callback):
    from ui.widgets.spinner import remove_spinner
    def waiting_for_service_to_enter_running_state():
        polling_ = True
        while polling_:
            time.sleep(1)
            if ServiceHelper.status == "running":
                polling_ = False
        remove_spinner()
        callback(True)
        # callback(True) it's never going to be false,
        # I'm simply waiting for the python environment in the service to be done setting up

    threading.Thread(target=waiting_for_service_to_enter_running_state).start()


# from android_notify.internal.java_classes import cast
#     def is_service_running(self):
#         return is_service_running()
#
# def is_service_running(service_name):
#     # TODO patch PythonService.java for static checks
#     if not on_android_platform():
#         return False
#     service_object_name = get_package_name() + '.Service' + service_name.capitalize()
#     mActivity = get_mActivity()
#
#     context = mActivity.getApplicationContext()
#     activity_manager_service = mActivity.getSystemService(context.ACTIVITY_SERVICE)
#
#     activity_manager = cast('android.app.ActivityManager', activity_manager_service)
#     for service in activity_manager.getRunningServices(100):
#         found_service = service.service.getClassName()
#         print("found_service: ", found_service)
#         if found_service == service_object_name:
#             return True
#     return False

# "starting", "failed", "ended", "running"


# ServiceHelper.start_via_thread()
# print(ServiceHelper.status)
# ServiceHelper()
