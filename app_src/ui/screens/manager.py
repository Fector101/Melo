"""The screen manager: it builds the screens and talks between them.

A screen is built the first time it is navigated to and reused after that.
The manager is also where the app is wired: it builds the repositories, the
view models and the screens, so ``main`` only runs the lifecycle.

A screen that has to talk to another one does it through this manager (never
directly). The manager owns the update check's view model, because the update
screen may only be built after that check has found a newer release.
"""

from typing import Callable

from kivy.properties import NumericProperty
from kivy.uix.screenmanager import Screen, ScreenManager, SlideTransition, NoTransition

# A screen name and a function that takes no arguments and returns a Screen.
ScreenFactory = Callable[[], Screen]
ScreenFactories = dict[str, ScreenFactory]


class MeloScreenManager(ScreenManager):
    """A ``ScreenManager`` that builds its screens (and their view models)."""

    inset_top = NumericProperty(0) # ".1" so when android returns whole value (screen listeners and player bar) notice a change in listeners
    inset_bottom = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.permissions = None
        self.library_repository = None
        self.artwork_repository = None
        self.playback_repository = None
        self.library_view_model = None
        self.player_view_model = None
        self.update_view_model = None
        self.library_screen = None

        self._screen_factories: ScreenFactories = {
            "library": self.__create_library_screen,
            "update": self.__create_update_screen,
            "search": self.__create_search_screen
        }
        self.bind(inset_top=self._apply_insets_to_screens, inset_bottom=self._apply_insets_to_screens)
    
    def setup_android_screens_inset(self, dt):
        # creating this public method so app can defer `attach_insets` which calls java classes
        from core.insets import attach_insets
        attach_insets(self) # Pad the UI clear of the status bar / nav buttons (Android 15+).

    def register_screen(self, name: str, factory: ScreenFactory):
        """Add or replace the factory of the screen called ``name``."""
        self._screen_factories[name] = factory

    def on_current(self, instance, value):
        # Create the screen before ``super().on_current`` asks for it.
        self.ensure_screen(value)
        self.__set_animation(value)
        super().on_current(instance, value)

    def ensure_screen(self, name: str):
        """Build and add the screen called ``name`` if it does not exist yet."""
        if not name or self.has_screen(name):
            return
        if name not in self._screen_factories:
            raise KeyError(f"No screen registered for '{name}'")
        screen = self._screen_factories[name]()
        screen.name = name
        self.add_widget(screen)
        self._apply_insets_to_screens()

    def check_for_update(self):
        """Build the update view model; call this from a worker thread.

        Returns whether there is a newer release. The screen factory reuses
        the view model, so the network is asked exactly once.
        """
        from repositories.update_repository import UpdateRepository
        from viewmodels.update_view_model import UpdateViewModel

        update_view_model = UpdateViewModel(UpdateRepository())
        if not update_view_model.has_new_version: # comment out to always show update screen for testing
            update_view_model.shutdown()
            return False
        self.update_view_model = update_view_model
        return True

    # ------------------------------------------------------------------ #
    # The screens (the factories, called on first use)                    #
    # ------------------------------------------------------------------ #
    def __create_library_screen(self):
        from repositories.artwork_repository import ArtworkRepository
        from repositories.library_repository import LibraryRepository
        from repositories.playback_repository import PlaybackRepository
        from repositories.player_repository import PlayerRepository

        from ui.screens.library_screen import LibraryScreen
        from viewmodels.library_view_model import LibraryViewModel
        from viewmodels.player_view_model import PlayerViewModel

        self.library_repository = LibraryRepository()
        self.artwork_repository = ArtworkRepository()
        self.playback_repository = PlaybackRepository()
        self.player_repo = PlayerRepository()

        # --- the view models: the state the UI renders -------------------
        self.library_view_model = LibraryViewModel(
            library_repository=self.library_repository,
            artwork_repository=self.artwork_repository,
            player_repo=self.player_repo,
        )
        self.player_view_model = PlayerViewModel(
            playback_repository=self.playback_repository,
            library_view_model=self.library_view_model,
            artwork_repository=self.artwork_repository,
           player_repo= self.player_repo,
        )

        self.library_screen = LibraryScreen(self.library_view_model,
                                            self.player_view_model)
        self.library_view_model.set_status("Starting...")
        return self.library_screen

    def __create_update_screen(self):
        from repositories.update_notification_repository import cancel_notification
        from ui.screens.update_screen import UpdateScreen

        if self.update_view_model is None:
            # Only the update check opens this screen, so this is a bug.
            raise RuntimeError("the update check must run before the screen opens")
        cancel_notification()
        return UpdateScreen(self.update_view_model)

    def __create_search_screen(self):
        # The library screen always comes first,
        # so repositories (self.library_repository, self.artwork_repository) already exists
        # and can be shared with the search screen viewmodel.

        from kivy.core.window import Window
        Window.softinput_mode = 'below_target'
        
        from ui.screens.search_screen import SearchScreen
        from viewmodels.search_view_model import SearchViewModel

        self.search_view_model = SearchViewModel(
            library_repository=self.library_repository,
            artwork_repository=self.artwork_repository,
            player_repo=self.player_repo,
        )
        return SearchScreen(self.search_view_model, self.player_view_model,
                            library=self.library_view_model)

    def open_search(self, query: str):
        """Navigate to search screen with ``query`` already filled in and filtered."""
        self.ensure_screen("search") # TODO remove before merge the action btn won't be visible is user never entered the search screen
        screen = self.get_screen("search")
        # TODO in next version set query after entering screen on_enter, i.e animation will be done and reduces chances on lag on a slower devices
        screen.set_query(query)
        self.current = "search"

    def _apply_insets_to_screens(self, *_):
        """Give every screen that pads itself the current window insets."""
        for screen in self.screens:
            apply_padding = getattr(screen, "apply_padding", None)
            if apply_padding is not None:
                apply_padding(self.inset_top, self.inset_bottom)

    def __set_animation(self, value):
        if value == "search":
            self.transition = SlideTransition(direction="left")
        elif value == "library":
            self.transition = SlideTransition(direction="right")
        else:
            self.transition = NoTransition()