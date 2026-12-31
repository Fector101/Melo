from android_notify.config import get_package_name, get_python_activity_context, on_android_platform
from android_notify.internal.java_classes import Intent, Bundle

if on_android_platform():
    from android.broadcast import BroadcastReceiver  # type: ignore
else:
    BroadcastReceiver = lambda action,callback: print(action,callback)


package = get_package_name()
# NOTE: Never send data over one 1MB at once, Android won't allow it
class BroadcastSender:

    @staticmethod
    def get_bundle(dict_data: dict):
        bundle = Bundle()
        for key, value in dict_data.items():
            # print(f"{key}: {value}->{type(value)}")

            if isinstance(value, bool):  # before int, bool is an int subclass
                bundle.putBoolean(key, value)
            elif isinstance(value, int):
                bundle.putLong(key, value)
            elif isinstance(value, float):  # Python floats are doubles in java
                bundle.putDouble(key, value)
            elif isinstance(value, str):
                bundle.putString(key, value)
            elif isinstance(value, list):
                if all(isinstance(i, str) for i in value):
                    # pyjnius converts a Python list of str to String[] automatically
                    bundle.putStringArray(key, value)
        return bundle

    def send_broadcast(self, action, dict_data:dict):
        context = get_python_activity_context()
        intent = Intent(package + '.' + action)
        intent.setPackage(package)
        bundle = self.get_bundle(dict_data)
        intent.putExtras(bundle)
        context.sendBroadcast(intent)

class BroadcastReceiverCustom:
    def __init__(self):
        self.br = None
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
        data = {}
        if not bundle:
            return data

        for key in bundle.keySet().toArray():
            value = bundle.get(key)
            if value is not None and not isinstance(value, (str, int, float, bool, list)):
                try:
                    value = list(value)  # Java String[] -> Python list
                except TypeError:
                    pass
            data[key] = value

        return data

    def attach_callback(self, route, callback):
        self.map_data[package + '.' + route] = callback

    def dispatch_callback(self, route, dict_data):
        if route in self.map_data:
            callback_function = self.map_data[route]
            callback_function(dict_data)
        elif route not in self.map_data:
            print(f"Unknown Route: {route!r}")

    def start(self):
        if self.br or not on_android_platform():
            return

        # make actions array
        actions_array = []
        for key, value in self.map_data.items():
            actions_array.append(key)

        if not actions_array:
            return

        self.br = BroadcastReceiver(
            self.on_broadcast,
            actions=actions_array,
        )
        self.br.start()

    def stop(self):
        if not self.br:
            return
        self.br.stop()
        self.br=None



def get_value_from_dict(dict_data, key):
    if key in dict_data:
        return dict_data[key]
    else:
        print(f"'{key}' not found in dictionary, available keys: {dict_data.keys()}")
        return ""

#
#  ArrayList = _LazyJavaClass("ArrayList", "java.util.ArrayList")
# manager = _get_shortcut_manager()
# info = _build_shortcut_info(context, bitmap)
# already_pinned = _SHORTCUT_ID in _pinned_shortcut_ids(manager)
# if already_pinned:
#     shortcuts = ArrayList()
#     shortcuts.add(info)
#     manager.updateShortcuts(shortcuts)