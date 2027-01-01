"""The Android app in an emulator or on a phone, through adb. The program is the package file of a
build for trying out, because only there the tests can read the database.
Needs `pip install uiautomator2`, which looks at the page ten times faster than the tool of Android."""
import pathlib
import re
import shlex
import subprocess
import time
import xml.etree.ElementTree as tree

import uiautomator2

from .app import AREAS, App, Element

PACKAGE = "org.twinkspace.cheese.debug"
ACTIVITY = f"{PACKAGE}/org.twinkspace.cheese.MainActivity"
PAGES = {"Play": ["More options", "A friend online", "Two players on this device"],
         "Practice": ["Tactics", "Endgames", "Openings", "Coordinates"],
         "Analyze": ["Games", "Statistics", "Analysis board"]}
KEYS = {"Return": "ENTER", "Escape": "BACK", "BackSpace": "DEL"}


def adb(*arguments, text=True, check=True, timeout=60):
    return subprocess.run(["adb", *arguments], capture_output=True, text=text, check=check,
                          timeout=timeout).stdout


class AndroidApp(App):
    system = "android"
    has_stockfish = True
    # The emulator draws everything with the processor.
    slowness = 2

    def __init__(self, *arguments):
        super().__init__(*arguments)
        self.is_installed = False
        self.searched = 0
        self.eyes = None
        #: Where the squares of the board were when last looked. They are no elements of the page.
        self.squares = []

    def launch(self):
        if not self.is_installed:
            adb("install", "-r", "-g", str(self.program), timeout=300)
            adb("shell", "pm", "clear", PACKAGE)
            for what in ("window_animation_scale", "transition_animation_scale", "animator_duration_scale"):
                adb("shell", "settings", "put", "global", what, "0")
            adb("shell", "settings", "put", "secure", "show_ime_with_hard_keyboard", "0")
            self.is_installed = True
        adb("shell", "am", "start", "-W", "-n", ACTIVITY, timeout=120)

    def is_running(self):
        return bool(adb("shell", "pidof", PACKAGE, check=False).strip())

    def elements(self):
        if self.eyes is None:
            self.eyes = uiautomator2.connect()
        page = self.eyes.dump_hierarchy()
        # A busy emulator complains about Android itself. Whoever waits gets the app back.
        if "isn't responding" in page or "isn&apos;t responding" in page:
            self.eyes(text="Wait").click_exists(timeout=1)
            page = self.eyes.dump_hierarchy()
        found, self.squares = [], []
        for node in tree.fromstring(page.encode()).iter("node"):
            if node.get("package") not in (PACKAGE, "android"):
                continue
            box = [int(one) for one in re.findall(r"-?\d+", node.get("bounds"))]
            inner = [one.get("text") or one.get("content-desc") for one in node.iter("node")]
            name = node.get("content-desc") or node.get("text")
            can_press = node.get("clickable") == "true"
            if re.match("[a-h][1-8], ", name or ""):
                self.squares.append(box)
                continue
            # A button only names itself through the text in it.
            if can_press and not name:
                name = ", ".join(one for one in inner if one)
            is_field = node.get("class") == "android.widget.EditText"
            found.append(Element(name, node.get("class"), node.get("enabled") == "true", box, can_press,
                                 is_field))
        return found

    def also_called(self, name):
        """The rows of a list are buttons here, and say what is in them after their title."""
        bare = name.removeprefix("Open: ")
        return [name, bare, f"{bare}, …", f"{bare}: …"]

    def change_to(self, area):
        """The area that is open already can't always be pressed."""
        others = [one for one in AREAS if one != area]
        self.wait(lambda: all(self.find(one) for one in others) or self.find(area), 20, "the areas")
        self.settle()
        if self.find(area) or not all(self.find(one) for one in others):
            self.press(area)

    def ways(self, area):
        """Only what fits on the screen can be seen here, so the names have to be known."""
        return [f"Open: {name}" for name in PAGES[area]]

    def search(self, waited):
        """Rolls down step by step, and up again."""
        if waited < 6:
            return
        x, upper, lower = 540, 1500, 2000
        first, last = (lower, upper) if self.searched % 12 < 6 else (upper, lower)
        self.searched += 1
        adb("shell", "input", "swipe", str(x), str(first), str(x), str(last), "400")

    def press_element(self, element):
        left, top, right, bottom = element.handle
        self.tap((left + right) // 2, (top + bottom) // 2)

    def fill_element(self, element, text):
        """All at once, as if pasted. Typed letters get lost when there are many."""
        self.press_element(element)
        time.sleep(0.5)
        field = self.eyes(className="android.widget.EditText")
        field.set_text(text)
        if (now := field.get_text()) != text:
            raise OSError(f"the field says {now} instead of {text}")

    def key(self, name):
        adb("shell", "input", "keyevent", KEYS.get(name, name))

    def type(self, text):
        adb("shell", "input", "text", shlex.quote(text))

    def board(self):
        self.look()
        if len(self.squares) != 64:
            raise OSError("no chessboard on the screen")
        left, top, right, bottom = zip(*self.squares)
        return min(left), min(top), max(right) - min(left), max(bottom) - min(top)

    def tap(self, x, y):
        adb("shell", "input", "tap", str(x), str(y))

    def picture(self, path):
        pathlib.Path(path).write_bytes(adb("exec-out", "screencap", "-p", text=False))

    def close(self):
        """Home, and then the system needs the memory."""
        adb("shell", "input", "keyevent", "HOME")
        # That does nothing until the app counts as one in the background.
        for _ in range(40):
            time.sleep(2)
            adb("shell", "am", "kill", PACKAGE)
            if not self.is_running():
                return
        raise OSError("the app is still running")

    def kill(self):
        adb("shell", "am", "force-stop", PACKAGE)
        self.gone()

    def gone(self):
        for _ in range(40):
            if not self.is_running():
                return
            time.sleep(0.5)
        raise OSError("the app is still running")

    def query(self, sql):
        for part in ("", "-wal", "-journal"):
            copy = self.data / f"cheese.db{part}"
            done = subprocess.run(["adb", "exec-out", "run-as", PACKAGE, "cat", f"files/cheese.db{part}"],
                                  capture_output=True, timeout=60)
            copy.unlink(missing_ok=True)
            # What goes wrong there is written to the same place as the content.
            if done.stdout.startswith((b"cat:", b"run-as:")):
                if not part:
                    self.log(f"no database: {done.stdout[:200]}")
            elif done.stdout:
                copy.write_bytes(done.stdout)
        return super().query(sql)
