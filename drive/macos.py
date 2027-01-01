"""The Mac app, through the interface for VoiceOver and real keys.
Needs `pip install pyobjc-framework-ApplicationServices pyobjc-framework-Cocoa pyobjc-framework-Quartz`,
and the terminal must be allowed to control the computer, as on the machines of GitHub."""
import subprocess
import time

import ApplicationServices as ax
import Quartz
from AppKit import NSApplicationActivateIgnoringOtherApps, NSRunningApplication

from .app import App, Element

CODES = {"Return": 36, "Escape": 53, "BackSpace": 51, "Left": 123, "Right": 124, "Home": 115, "End": 119}
FIELDS = {"AXTextField", "AXTextArea"}
#: How the presenter arranges what is around the squares (crates/presenter/src/arrangement.rs).
EDGE, NAMES = 12, 28


def read(element, name):
    error, value = ax.AXUIElementCopyAttributeValue(element, name, None)
    return value if error == 0 else None


class MacApp(App):
    system = "macos"

    def launch(self):
        log = open(self.data / "log.txt", "ab")
        arguments = [self.program, "-AppleLanguages", "(en)", "-ApplePersistenceIgnoreState", "YES"]
        self.process = subprocess.Popen(arguments, env=self.environment(), stdout=log, stderr=log)

    def window(self):
        app = ax.AXUIElementCreateApplication(self.process.pid)
        windows = read(app, "AXWindows") or []
        return windows[0] if windows else None

    def elements(self):
        window = self.window()
        found = []
        if window is not None:
            self.walk(window, found, 0)
        return found

    def walk(self, element, found, depth):
        role = read(element, "AXRole") or ""
        names = [read(element, "AXTitle"), read(element, "AXDescription")]
        value = read(element, "AXValue")
        if role == "AXStaticText":
            names.insert(0, value)
        name = next((one for one in names if isinstance(one, str) and one.strip()), "")
        error, actions = ax.AXUIElementCopyActionNames(element, None)
        actions = list(actions or []) if error == 0 else []
        enabled = read(element, "AXEnabled")
        found.append(Element(name, role, enabled is None or bool(enabled), element, "AXPress" in actions,
                             role in FIELDS))
        if depth < 40:
            for child in read(element, "AXChildren") or []:
                self.walk(child, found, depth + 1)

    def press_element(self, element):
        ax.AXUIElementPerformAction(element.handle, "AXPress")

    def fill_element(self, element, text):
        ax.AXUIElementSetAttributeValue(element.handle, "AXFocused", True)
        time.sleep(0.3)
        self.type(text)

    def board(self):
        element = next(e for e in self.look() if e.name.startswith("Chessboard")).handle
        _, corner = ax.AXValueGetValue(read(element, "AXPosition"), ax.kAXValueCGPointType, None)
        _, size = ax.AXValueGetValue(read(element, "AXSize"), ax.kAXValueCGSizeType, None)
        # The element also covers an edge, the names above and below and the bar with the evaluation.
        width, height = size.width - 2 * EDGE, size.height - 2 * EDGE
        for names in (NAMES, 0):
            side = height - 2 * names
            bar = max(round(side / 8 * 0.42), 22) + 6
            for left in (0, bar):
                if abs(width - side - left) < 1:
                    return corner.x + EDGE + left, corner.y + EDGE + names, side, side
        raise OSError(f"the board has an unknown shape: {size.width} x {size.height}")

    def tap(self, x, y):
        for kind in (Quartz.kCGEventMouseMoved, Quartz.kCGEventLeftMouseDown, Quartz.kCGEventLeftMouseUp):
            event = Quartz.CGEventCreateMouseEvent(None, kind, (x, y), Quartz.kCGMouseButtonLeft)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            time.sleep(0.08)

    def front(self):
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(self.process.pid)
        if app and not app.isActive():
            app.activateWithOptions_(NSApplicationActivateIgnoringOtherApps)
            time.sleep(0.5)

    def post(self, code, text=None):
        for is_down in (True, False):
            event = Quartz.CGEventCreateKeyboardEvent(None, code, is_down)
            if text is not None:
                Quartz.CGEventKeyboardSetUnicodeString(event, len(text), text)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            time.sleep(0.02)

    def key(self, name):
        self.front()
        if name in CODES:
            self.post(CODES[name])
        else:
            self.post(0, name)

    def type(self, text):
        self.front()
        for letter in text:
            self.post(0, letter)
            time.sleep(0.03)

    def picture(self, path):
        subprocess.run(["screencapture", "-x", str(path)], check=True, timeout=30)

    def close(self):
        button = read(self.window(), "AXCloseButton")
        ax.AXUIElementPerformAction(button, "AXPress")
        self.process.wait(20)
