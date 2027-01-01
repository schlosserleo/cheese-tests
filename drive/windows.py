"""The Windows app, through UI Automation and real keys. Needs `pip install uiautomation`."""
import subprocess
import time

import uiautomation as auto

from .app import App, Element

NAMES = {"Return": "{Enter}", "Escape": "{Esc}", "BackSpace": "{Back}", "Left": "{Left}", "Right": "{Right}",
         "Home": "{Home}", "End": "{End}"}
PRESSABLE = {"ButtonControl", "ListItemControl", "HyperlinkControl", "MenuItemControl", "TabItemControl",
             "CheckBoxControl", "RadioButtonControl", "ComboBoxControl"}


class Started:
    """An app that somebody else has started, with what is needed here from a process."""
    def __init__(self, pid):
        self.pid = pid

    def poll(self):
        """Nothing as long as it runs."""
        found = subprocess.run(["tasklist", "/FI", f"PID eq {self.pid}"], capture_output=True, text=True)
        return None if str(self.pid) in found.stdout else 0

    def kill(self):
        subprocess.run(["taskkill", "/F", "/PID", str(self.pid)], capture_output=True)

    def wait(self, seconds):
        time.sleep(min(seconds, 2))


class WindowsApp(App):
    system = "windows"

    def follow(self):
        """The app starts itself again, for example as another version. From now on it is that one."""
        old = self.process.pid

        def again():
            for window in auto.GetRootControl().GetChildren():
                if window.Name == "cheese" and window.ProcessId != old:
                    return window.ProcessId
            return None
        self.process = Started(self.wait(again, 90, "the app to start itself again"))

    def launch(self):
        log = open(self.data / "log.txt", "ab")
        self.process = subprocess.Popen([self.program], env=self.environment(), stdout=log, stderr=log)

    def window(self):
        for window in auto.GetRootControl().GetChildren():
            if window.ProcessId == self.process.pid and window.ClassName == "WinUIDesktopWin32WindowClass":
                return window
        for window in auto.GetRootControl().GetChildren():
            if window.ProcessId == self.process.pid:
                return window
        return None

    def elements(self):
        window = self.window()
        if window is None:
            return []
        found = []
        for control, _ in auto.WalkControl(window, maxDepth=40):
            kind = control.ControlTypeName
            if control.IsOffscreen and kind not in PRESSABLE:
                continue
            found.append(Element(control.Name, kind, control.IsEnabled, control, kind in PRESSABLE,
                                 kind == "EditControl"))
        return found

    def press_element(self, element):
        control = element.handle
        scroll = control.GetPattern(auto.PatternId.ScrollItemPattern)
        if control.IsOffscreen and scroll:
            scroll.ScrollIntoView()
            time.sleep(0.5)
        invoke = control.GetPattern(auto.PatternId.InvokePattern)
        if invoke:
            invoke.Invoke()
        else:
            self.front()
            control.Click(simulateMove=False)

    def fill_element(self, element, text):
        value = element.handle.GetPattern(auto.PatternId.ValuePattern)
        value.SetValue(text)

    def start(self, wait=90):
        super().start(wait)
        # The screens of the test machines are small, and only what is on them can be clicked.
        self.window().MoveWindow(0, 0, *self.size())
        time.sleep(1)

    def size(self):
        box = auto.GetRootControl().BoundingRectangle
        return min(1200, box.width()), min(800, box.height() - 48)

    def board(self):
        box = next(e for e in self.look() if e.name.startswith("Chessboard")).handle.BoundingRectangle
        return box.left, box.top, box.width(), box.height()

    def tap(self, x, y):
        auto.Click(x, y, waitTime=0.1)

    def front(self):
        window = self.window()
        if window and not window.IsTopLevel():
            window = window.GetTopLevelControl()
        if window:
            window.SetActive()

    def key(self, name):
        self.front()
        *held, name = name.split("+") if len(name) > 1 else [name]
        # Held keys stand in front of a group.
        keys = "".join("{%s}" % one.capitalize() for one in held)
        last = NAMES.get(name, name)
        auto.SendKeys(f"{keys}({last})" if held else last, interval=0.05)

    def show(self, element):
        scroll = element.handle.GetPattern(auto.PatternId.ScrollItemPattern)
        if scroll:
            scroll.ScrollIntoView()

    def middle(self, element):
        box = element.handle.BoundingRectangle
        return (box.left + box.right) // 2, (box.top + box.bottom) // 2

    def draw(self, start, end):
        self.pull(start, end, "Right")

    def drag(self, start, end):
        self.pull(start, end, "Left")

    def pull(self, start, end, button):
        """Moves the mouse as a hand does, with a picture on the way."""
        kinds = auto.MouseEventFlag
        width, height = auto.GetScreenSize()

        def mouse(kind, place):
            x, y = ((value * 65536 + size // 2) // size for value, size in zip(place, (width, height)))
            auto.mouse_event(kinds.Move | kinds.Absolute | kind, int(x), int(y), 0, 0)
            time.sleep(0.04)

        mouse(0, start)
        mouse(getattr(kinds, f"{button}Down"), start)
        for part in range(11):
            mouse(0, [a + (b - a) * part / 10 for a, b in zip(start, end)])
            if part == 7:
                self.shot("dragging")
        mouse(getattr(kinds, f"{button}Up"), end)

    def point_at(self, place):
        auto.MoveTo(*place, moveSpeed=2)

    def scroll(self, lines):
        (auto.WheelDown if lines > 0 else auto.WheelUp)(abs(lines))

    def resize(self, width, height):
        self.window().MoveWindow(0, 0, width, height)

    def type(self, text):
        self.front()
        # One after the other, as a person types.
        for letter in text:
            auto.SendKeys(letter, interval=0.03, waitTime=0.03)

    def picture(self, path):
        # The whole screen: a window drawn by the graphics card can't always be copied alone.
        auto.GetRootControl().CaptureToImage(str(path))

    def close(self):
        window = self.window()
        window.GetPattern(auto.PatternId.WindowPattern).Close()
        self.process.wait(20)
