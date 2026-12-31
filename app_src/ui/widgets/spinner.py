from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import PushMatrix, Color, Rotate, Line, PopMatrix, Rectangle
from kivy.uix.relativelayout import RelativeLayout
from kivy.uix.widget import Widget

from ui.theme import ACCENT, BG


class SingletonWidgetMeta(type(RelativeLayout)):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

class SpinningArcWidget(Widget):
    """A rotating arc, used by `LoadingLayout` and `HighResLoadingBadge`.

    The defaults reproduce the original look (100x100, radius 40, width 4), so the
    existing `LoadingLayout` call sites are unaffected. Pass a smaller `radius`/
    `line_width` for a mini spinner.

    The rotation is driven by an interval that has to be cancelled - it used to be
    scheduled in `__init__` and never stopped, leaving a 60fps callback running for
    the life of the process behind every overlay ever created. Callers now `start()`
    it once parented and `stop()` it on removal; `update_arc` also stops itself if it
    ever finds itself orphaned.
    """

    def __init__(self, radius=40, line_width=4, color=None, **kwargs):
        super().__init__(**kwargs)
        # Set a fixed size for the spinner widget, unless the caller sized it.
        if "size" not in kwargs:
            self.size = (100, 100)
        self.radius = radius
        self.line_width = line_width
        self._arc_color = color or ACCENT
        self._arc_clock = None
        # Drawn as one bracketed group. Kivy does not wrap a plain widget's canvas in
        # a matrix of its own, so a bare `Rotate` here stays active for every
        # instruction drawn after it in the frame - which is why the badge's label and
        # whatever else came later (the how-to card) used to spin with the arc. Same
        # pattern as `camera_screen.CameraScreen._apply_transform` and
        # `welcome_screen.RotatedLayout`.
        with self.canvas.before:
            PushMatrix()
            self.color_instr = Color(*(self._arc_color))
            self.rotation = Rotate(angle=0, origin=self.center)
            self.arc = Line(circle=self._arc_tuple, width=line_width)
        with self.canvas.after:
            PopMatrix()
            # There is no PushColor/PopColor in this kivy, so the arc's colour would
            # stay ambient for the rest of the frame. Back to the default white.
            Color(1, 1, 1, 1)
        # Ensure that the rotation origin updates when the widget is resized or repositioned.
        self.bind(pos=self._update_origin, size=self._update_origin)

    @property
    def _arc_tuple(self):
        return (self.center_x, self.center_y, self.radius, 0, 270)

    def set_color(self, color):
        """Repaints the arc, e.g. after the app's theme changed under it."""
        self._arc_color = color
        self.color_instr.rgba = color

    def start(self):
        """Schedules the rotation. Safe to call twice."""
        if self._arc_clock is None:
            # Roughly 60 frames per second.
            self._arc_clock = Clock.schedule_interval(self.update_arc, 0.016)

    def stop(self):
        """Cancels the rotation. Safe to call when not running."""
        if self._arc_clock is not None:
            self._arc_clock.cancel()
            self._arc_clock = None

    @property
    def spinning(self):
        return self._arc_clock is not None

    def _update_origin(self, *args):
        # Update the rotation's origin to keep it centered
        self.rotation.origin = self.center
        self.arc.circle = self._arc_tuple

    def update_arc(self, dt):
        # Whoever removed us forgot to stop, most likely.
        if self.parent is None:
            self.stop()
            return
        # Increase the rotation angle to create the spinning effect.
        self.rotation.angle += 5

class LoadingLayout(RelativeLayout, metaclass=SingletonWidgetMeta):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.disabled=True
        self.size_hint = [None, None]
        self.size = Window.size

        self.spinner = SpinningArcWidget(
            size_hint=(None, None),
            size=(100, 100),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        self.add_widget(self.spinner)

        with self.canvas.before:
            r,g,b,a = [*BG]
            Color(r,g,b,a*0.5)
            self.bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(size=self._background_canvas_size)

    def show(self):
        if self.parent:
            return

        ui_root = getattr(App.get_running_app(), "ui_root", None)
        if ui_root is None:
            print("Can't display spinner App doesn't have a 'ui_root' attribute")
            return

        ui_root.add_widget(self)
        self.spinner.start()

    def remove(self):
        self.spinner.stop()
        if self.parent:
            self.parent.remove_widget(self)  # Hides the spinner by removing it


    def _background_canvas_size(self, *args):
        self.bg_rect.size = self.size

def show_spinner():
    Clock.schedule_once(lambda dt: LoadingLayout().show())

def remove_spinner():
    Clock.schedule_once(lambda dt: LoadingLayout().remove(), 0)
