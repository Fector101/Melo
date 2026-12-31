"""Melo - a music player for Android.

The app shell: it owns the lifecycle (startup, the update check, shutdown) and
asks :class:`ui.screens.manager.MeloScreenManager` for the objects it shows.
The manager builds and wires the layers; everything else lives in one of these
layers:

    core/          platform glue (Android insets, the JVM)
    models/        the domain model
    repositories/  device access (MediaStore, artwork, the audio engine)
    viewmodels/    observable state and commands
    ui/            widgets, screens and KV rules
    utils/         small helpers that do not fit a layer
"""

import os
import logging
import threading

# 3.003159523010254
from kivy.app import App
from kivy.core.window import Window
from kivy.clock import Clock, mainthread
from kivy.uix.floatlayout import FloatLayout
from kivy.utils import platform

# 0.07610249519348145
from android_notify import logger as android_notify_logger
from android_notify.config import on_pydroid_app

# 0.006603717803955078
from utils.permissions import MeloPermissions
from repositories.intent_repository import IntentRepository
from repositories.update_notification_repository import bind_update_intents, schedule_background_check

# 0.20838284492492676
from ui import load_kv_files
from ui.screens.manager import MeloScreenManager
from ui.widgets.player_host import PlayerHost
from utils.service_tools.core_helper import start_service_in_thread, ServiceHelper

android_notify_logger.setLevel(logging.WARNING)
logger = logging.getLogger("melo")
logger.setLevel(logging.DEBUG)


if platform not in ("android", "ios"):
    Window.size = (390, 740)


class MeloApp(App):
    """The application; it only drives the startup and the update check."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.screen_manager = None
        self.player_host = None
        self.ui_root = None
        self._update_check_in_flight = False

    def build(self):
        load_kv_files()

        self.ui_root = FloatLayout()
        self.screen_manager = MeloScreenManager()
        self.ui_root.add_widget(self.screen_manager)
        self.screen_manager.current = "library"

        # One player bar for the whole app. It sits above the screens, so
        # library -> search never creates a second Player widget.
        self.player_host = PlayerHost(self.screen_manager.player_view_model, manager=self.screen_manager)
        self.player_host.player.bind(height = self.set_screen_manager_height)
        self.ui_root.add_widget(self.player_host)

        # Avoiding black after splash screen so waiting a bit before scan.
        Clock.schedule_once(self.on_startup_clock_scheduler, 1)
        return self.ui_root

    def set_screen_manager_height(self, instance, height):
        self.screen_manager.size_hint_y = None
        self.screen_manager.height = Window.height - height
        self.screen_manager.pos_hint = {"top": 1}

    def on_startup_clock_scheduler(self, dt):
        # Bouncing the Clock so it doesn't interfere with UI generation,
        # I've tested this pattern on different Android versions and it works properly.
        self.on_intent()
        print(f"main: {ServiceHelper.status}")
        if ServiceHelper.status == "idle":
            ServiceHelper.start_via_thread() # 0.0024695396423339844

        Clock.schedule_once(self.screen_manager.setup_android_screens_inset, 0.3)
        Clock.schedule_once(self._start, 0.7)
        Clock.schedule_once(self._check_updates_later, 3)

    @mainthread
    def _start(self, _dt):
        logger.info("starting: permission requests")
        self._setup_update_check_scheduler_and_bind_update_notification_listener()
        def check_if_service_survived_app_restart_then_update_ui():
            print(f"_start.main: {ServiceHelper.status}")
            self.screen_manager.player_view_model._update_transport_callbacks()
            if ServiceHelper.status == "running":
                # paint_ui_when_service_survives_app_restart will use song path gotten from service
                ServiceHelper.tell_service_to_send_current_playing_song(
                    callback=self.screen_manager.player_view_model.paint_ui_when_service_survives_app_restart
                )

        library_view_model = self.screen_manager.library_view_model

        def __ask_for_audio_permission_and_scan(*args):
            if not on_pydroid_app() and not MeloPermissions.has_audio_access():
                library_view_model.set_status("Requesting audio access...")
                MeloPermissions.request_audio_access(callback=lambda *_: library_view_model.scan(callback = check_if_service_survived_app_restart_then_update_ui))
            else:
                library_view_model.scan(callback = check_if_service_survived_app_restart_then_update_ui)

        if not MeloPermissions.has_notification_access():
            library_view_model.set_status("Requesting Notification Access...")
            MeloPermissions.request_notification_access(
                callback=__ask_for_audio_permission_and_scan)
        else:
            __ask_for_audio_permission_and_scan()

    def _setup_update_check_scheduler_and_bind_update_notification_listener(self):
        """Schedule the Java background check and listen for its tap."""
        schedule_background_check()
        bind_update_intents(self.handle_update_intent)

    def on_intent(self):
        # self.handle_update_intent fires on every new intent
        self.handle_update_intent(IntentRepository.read_update_intent())

    def handle_update_intent(self, payload):
        """The user tapped the background update notification."""
        if not payload:
            return
        logger.info("Update notification tapped: %s", payload)
        update_view_model = self.screen_manager.update_view_model
        if update_view_model is not None and update_view_model.has_new_version:
            self._open_update_screen()
            return
        # No version known yet (cold start): re-check, then open the screen.
        self._check_updates_later()

    def _check_updates_later(self, _dt=None):
        """Run the update check off the UI thread, after startup settles."""
        if platform != "android" and not os.environ.get("MELO_UPDATE_API_URL"):
            return

        if self._update_check_in_flight:
            return
        
        self._update_check_in_flight = True
        threading.Thread(target=self._check_updates, daemon=True).start()

    def _check_updates(self):
        """Build the update view model off the UI thread; open it if it is new."""
        try:
            if self.screen_manager.check_for_update():
                Clock.schedule_once(self._open_update_screen, 0)
        except Exception as e:
            logger.exception("Could not check for an update: %s", e)
        finally:
            self._update_check_in_flight = False

    def _open_update_screen(self, _dt=None):
        """Open the update screen (the manager builds it on first use)."""
        self.screen_manager.current = "update"

    def on_stop(self):
        update_view_model = self.screen_manager.update_view_model
        player_view_model = self.screen_manager.player_view_model

        if update_view_model is not None:
            update_view_model.shutdown()

        if player_view_model is not None:
            player_view_model.end_operations()


if __name__ == "__main__":
    MeloApp().run()
