"""The Windows app, through UI Automation and real keys. Needs `pip install uiautomation`."""
import subprocess
import time

import uiautomation as auto

from .app import App, Element

NAMES = {"Return": "{Enter}", "Escape": "{Esc}", "BackSpace": "{Back}", "Left": "{Left}", "Right": "{Right}",
         "Home": "{Home}", "End": "{End}"}
PRESSABLE = {"ButtonControl", "ListItemControl", "HyperlinkControl", "MenuItemControl", "TabItemControl",
             "CheckBoxControl", "RadioButtonControl", "ComboBoxControl"}


class WindowsApp(App):
    system = "windows"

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
        auto.SendKeys(NAMES.get(name, name))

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
