"""The library screen: the list of tracks, the player and the scan button."""

from kivy.properties import NumericProperty, StringProperty
from kivy.uix.screenmanager import Screen

from ui import load_kv, widgets  # noqa: F401  (importing registers the widgets)
from ui.format import format_duration


from kivy.app import App
from kivy.uix.button import Button

from utils.service_tools.core_helper import start_service_in_thread


def test():
    """DEV: post a notification whose button calls back into Python.

    p4a's BroadcastReceiver gives Java a raw pointer to its Python Callback;
    Java does not hold a Python reference. A local receiver would be freed
    when this function returns, and the next button tap would call into
    recycled memory (jnius AttributeError, then a native crash). The app
    owns the refs: it survives screen hot reloads, unlike module globals.
    """

    return
    app = App.get_running_app()
    if app is None or getattr(app, "_dev_notification_test_done", False):
        return

    from android.broadcast import BroadcastReceiver  # type: ignore
    from android_notify import Notification
    from android_notify.internal.permissions import has_notification_permission
    from android_notify.config import get_package_name

    package = get_package_name()
    action = package + ".check_state"

    n = Notification(title="Notification Test")
    n.addButton(text="check", dynamic=True, action=action)
    n.send()

    def check_state(_context, _intent):
        print("received")
        n.updateTitle(str(has_notification_permission()))

    br = BroadcastReceiver(check_state, actions=[action])
    br.start()

    # br -> br.listener (jnius Callback) -> check_state -> n; all alive as
    # long as the app is. The done flag stops reloads from registering twice.
    app._dev_notification_test = n
    app._dev_notification_test_receiver = br
    app._dev_notification_test_done = True

class LibraryScreen(Screen):
    """The root widget of the app.

    It binds to the view models and forwards the user's actions to them; it
    never touches a repository itself.
    """

    inset_top = NumericProperty(0)
    inset_bottom = NumericProperty(0)

    #: The line under the heading.
    status_text = StringProperty("")

    def __init__(self, library, player, **kwargs):
        """
        :param library: the :class:`LibraryViewModel` with the track list.
        :param player: the :class:`PlayerViewModel` with the playback state.
        """
        super().__init__(**kwargs)
        self.library = library
        self.player = player
        self._rows = []
        self._update_chip = None
        self.__done_entrance_work = False
        self._entrance_work() # libaray screen load up is sync
        # Clock.schedule_once(self._entrance_work,0.1) hot reload
        self.add_widget(Button(
            text = 'do thing', on_press=lambda *_: test(),
            size_hint = (None,None), size = [200,300]
            )
        )
        
    def _entrance_work(self, dt=None):
        if self.__done_entrance_work:
            return
        self.__done_entrance_work = True

        self._bind_view_models()
        self._bind_widgets()
    # Wiring                                                              #
    # ------------------------------------------------------------------ #
    def _bind_view_models(self):
        library = self.library
        library.bind(status_text=self._on_status_text,
                     tracks=self._on_tracks,
                     is_scanning=self._on_is_scanning)
        library.bind(on_artwork_ready=self._on_artwork_ready)

        # The app-wide PlayerHost owns the player-widget bindings.
        # This screen Only needs current_track for row highlighting
        self.player.bind(current_track=self._on_current_track)

    def _bind_widgets(self):
        self.ids.fab.bind(on_release=self._on_scan)

    # ------------------------------------------------------------------ #
    # The list                                                            #
    # ------------------------------------------------------------------ #
    def _on_tracks(self, _instance, tracks):
        """Rebuild the rows of the list."""
        current = self.player.current_track
        active_path = current.path if current is not None else ""
        self._rows = [
            {
                "title": track.display_title,
                "artist": track.display_artist,
                "duration": format_duration(track.duration_seconds),
                "path": track.path,
                "art": self.library.cached_artwork(track.path),
                "active": track.path == active_path,
                "on_select": self._on_row_selected,
            }
            for track in tracks
        ]
        self.ids.songs.data = self._rows

    def _on_artwork_ready(self, _instance, path, art):
        """The cover of a track was extracted: show it in its row."""
        target = None
        for row in self._rows:
            if row["path"] == path:
                row["art"] = art
                target = row
                break
        if target is None:
            return
        rv = self.ids.songs
        try:
            adapter = getattr(rv, "view_adapter", None)
            if adapter is not None and hasattr(adapter, "get_visible_view"):
                for view in adapter.get_visible_view():
                    if getattr(view, "path", None) == path:
                        view.art = art
                        return
        except Exception:
            pass
        rv.refresh_from_data()

    def _on_row_selected(self, path):
        """A row was tapped: play that track."""
        track = self.library.track_by_path(path)
        if track is not None:
            # t = time.time()
            # No threading notification - 0.8858668804168701
            # threading notification - 0.44440484046936035
            self.player.play_track(track)
            # print(f"time: {time.time()-t}")

    def _on_current_track(self, _instance, track):
        """Highlight the row of the track that is playing."""
        active = track.path if track is not None else ""
        changed = False
        for row in self._rows:
            is_active = row["path"] == active
            if row["active"] != is_active:
                row["active"] = is_active
                changed = True
        if changed:
            self.ids.songs.refresh_from_data()

    # ------------------------------------------------------------------ #
    # The scan button (player controls live in the app-wide PlayerHost)   #
    # ------------------------------------------------------------------ #
    def _on_scan(self, *_):
        """The scan button was tapped."""
        self.library.scan()
        # return
        start_service_in_thread()



    def _on_status_text(self, _instance, value):
        self.status_text = value

    def _on_is_scanning(self, _instance, value):
        self.ids.fab.disabled = value

    # ------------------------------------------------------------------ #
    # The update chip                                                     #
    # ------------------------------------------------------------------ #
    def show_update_chip(self, version):
        """Show (or re-show) the "update available" chip on this screen."""
        if self._update_chip is None:
            from ui.widgets.update import UpdateChip

            self._update_chip = UpdateChip(
                text=("Update available  \u00b7  " + str(version)).strip(),
                on_release=self._on_update_chip,
                pos_hint={"right": 0.98},
            )
            self.bind(size=self._place_update_chip,
                      inset_top=self._place_update_chip)
        self._update_chip.show(self)

    def _place_update_chip(self, *_):
        if self._update_chip is not None and self._update_chip.parent is not None:
            self._update_chip.place(self)

    def _on_update_chip(self, *_):
        self.manager.current = "update"

    # ------------------------------------------------------------------ #
    # Insets                                                              #
    # ------------------------------------------------------------------ #
    def apply_padding(self, inset_top, inset_bottom):
        """Keep the layout clear of the system bars (Android 15+ edge-to-edge)."""
        self.inset_top = inset_top
        self.inset_bottom = inset_bottom
        self.ids.main_container.padding = [0, inset_top, 0, inset_bottom]


load_kv("library_screen.kv")
