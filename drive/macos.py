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
#: Where these letters are on the keyboard, for those pressed together with other keys.
LETTERS = {"a": 0, "s": 1, "f": 3, "z": 6, "c": 8, "v": 9, "w": 13, ",": 43, "1": 18, "2": 19, "3": 20}
HELD = {"ctrl": (55, Quartz.kCGEventFlagMaskCommand), "shift": (56, Quartz.kCGEventFlagMaskShift)}
FIELDS = {"AXTextField", "AXTextArea"}
#: How the presenter arranges what is around the squares (crates/presenter/src/arrangement.rs).
EDGE, NAMES, BAR = 12, 28, 28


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
        # The text that appears under a mouse that stands still is a window too.
        real = [one for one in windows if read(one, "AXSubrole") in ("AXStandardWindow", "AXDialog")]
        return next(iter(real or windows), None)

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
        side = height - 2 * NAMES
        if abs(width - side - BAR) < 1:
            return corner.x + EDGE, corner.y + EDGE + NAMES, side, side
        # Up to 1.0.0 both were only there when needed, and the bar was on the left.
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

    def post(self, code, text=None, flags=0, downs=(True, False)):
        for is_down in downs:
            event = Quartz.CGEventCreateKeyboardEvent(None, code, is_down)
            if text is not None:
                Quartz.CGEventKeyboardSetUnicodeString(event, len(text), text)
            # Always, otherwise it takes over what the event before it has left behind.
            Quartz.CGEventSetFlags(event, flags)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            time.sleep(0.03)

    def key(self, name):
        """Keys held together are pressed one by one, as with two hands."""
        self.front()
        *held, name = name.split("+") if len(name) > 1 else [name]
        flags = 0
        for code, flag in (HELD[one] for one in held):
            flags |= flag
            self.post(code, flags=flags, downs=(True,))
        if name in CODES:
            self.post(CODES[name], flags=flags)
        elif held:
            self.post(LETTERS[name], flags=flags)
        else:
            self.post(0, name)
        for code, flag in (HELD[one] for one in reversed(held)):
            flags &= ~flag
            self.post(code, flags=flags, downs=(False,))

    def show(self, element):
        ax.AXUIElementPerformAction(element.handle, "AXScrollToVisible")

    def middle(self, element):
        _, corner = ax.AXValueGetValue(read(element.handle, "AXPosition"), ax.kAXValueCGPointType, None)
        _, size = ax.AXValueGetValue(read(element.handle, "AXSize"), ax.kAXValueCGSizeType, None)
        return corner.x + size.width / 2, corner.y + size.height / 2

    def drag(self, start, end, button="Left"):
        mouse = getattr(Quartz, f"kCGMouseButton{button}")
        kinds = [getattr(Quartz, f"kCGEvent{button}Mouse{what}") for what in ("Down", "Dragged", "Up")]
        places = [(start[0] + (end[0] - start[0]) * i / 10, start[1] + (end[1] - start[1]) * i / 10)
                  for i in range(11)]
        steps = [(Quartz.kCGEventMouseMoved, start), (kinds[0], start), *[(kinds[1], one) for one in places],
                 (kinds[2], end)]
        for number, (kind, place) in enumerate(steps):
            event = Quartz.CGEventCreateMouseEvent(None, kind, place, mouse)
            Quartz.CGEventSetFlags(event, 0)
            Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)
            time.sleep(0.05)
            if number == 9:
                self.shot("dragging")

    def draw(self, start, end):
        self.drag(start, end, "Right")

    def point_at(self, place):
        event = Quartz.CGEventCreateMouseEvent(None, Quartz.kCGEventMouseMoved, place, Quartz.kCGMouseButtonLeft)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

    def scroll(self, lines):
        event = Quartz.CGEventCreateScrollWheelEvent(None, Quartz.kCGScrollEventUnitLine, 1, -lines)
        Quartz.CGEventPost(Quartz.kCGHIDEventTap, event)

    def resize(self, width, height):
        size = ax.AXValueCreate(ax.kAXValueCGSizeType, Quartz.CGSizeMake(width, height))
        ax.AXUIElementSetAttributeValue(self.window(), "AXSize", size)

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
