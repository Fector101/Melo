import threading
import time
from datetime import datetime
from functools import lru_cache

import jnius.jnius

from android_notify.config import get_package_name

service_start_time = time.monotonic()


def fmt(s):
    return f"{int(s//3600)}h {int((s%3600)//60)}m {int(s%60)}s"


def start_service():
    try:
        from android import mActivity  # type: ignore
        from jnius import autoclass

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


def start_service_in_thread(service_name= "Meloplayer"):
    def thread_safer_service_starter():
        try:
            mActivity = get_mActivity()
            service_class = get_package_name() + '.Service' + service_name.capitalize()
            service = __load_thread_class(service_class)
            method = __get_static_method(service=service,method_name='start', argc=2)
            method.invoke(None, (mActivity, "dude"))
        except jnius.jnius.JavaException as e_:
            print(f"Thread failed to start service: {e_}")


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
