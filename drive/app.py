"""What every system can do with cheese: find something on the screen by its name, press it, type,
take a picture, and look into the database. The systems are in their own files."""
import os
import pathlib
import re
import sqlite3
import subprocess
import time
from dataclasses import dataclass
from typing import Any


#: The three areas of cheese. Each has a first page, and there one can change to the others.
AREAS = ("Play", "Practice", "Analyze")


@dataclass
class Element:
    name: str
    role: str
    is_enabled: bool
    handle: Any
    can_press: bool = False
    is_field: bool = False


class NotThere(Exception):
    """Something should have appeared on the screen, and did not."""


def plain(text):
    """The app uses spaces and hyphens that do not break, people write normal ones."""
    return re.sub(r"\s+", " ", (text or "").replace("\u2011", "-").replace("\u00ad", "")).strip()


class App:
    """One running cheese with data of its own."""

    #: What the system is called in file names and reports.
    system = "?"
    #: Whether a move can be typed, like "Nf3". Typing into a text field works everywhere.
    knows_typing = False
    #: Whether the package brings Stockfish along, otherwise the app downloads it.
    has_stockfish = False
    #: Everything may take this many times as long as usual.
    slowness = 1

    def __init__(self, program, data, pictures):
        self.program = program
        self.data = pathlib.Path(data).resolve()
        self.data.mkdir(parents=True, exist_ok=True)
        self.pictures = pathlib.Path(pictures).resolve()
        self.pictures.mkdir(parents=True, exist_ok=True)
        self.process = None
        self.count = 0
        #: Is asked now and then while waiting, and throws if there is nothing left to wait for.
        self.alarm = None

    # What a system has to bring.
    def elements(self):
        raise NotImplementedError

    def press_element(self, element):
        raise NotImplementedError

    def fill_element(self, element, text):
        raise NotImplementedError

    def key(self, name):
        """Return, Escape, BackSpace, Left, Right, Home, End or one letter."""
        raise NotImplementedError

    def type(self, text):
        raise NotImplementedError

    def picture(self, path):
        raise NotImplementedError

    def front(self):
        """Brings the window to the front, so that it gets the keys."""

    def launch(self):
        raise NotImplementedError

    def close(self):
        """Closes the window like a person does."""
        raise NotImplementedError

    def kill(self):
        """Ends the app at once, like a crash."""
        self.process.kill()
        self.process.wait(20)

    # The same everywhere.
    def environment(self):
        return {**os.environ, "CHEESE_DATA": str(self.database)}

    @property
    def database(self):
        return self.data / "cheese.db"

    def start(self, wait=90):
        self.launch()
        self.wait(lambda: any(e.can_press for e in self.look()), wait, "the window")
        self.front()

    def is_running(self):
        return self.process is not None and self.process.poll() is None

    def look(self):
        """What is on the screen right now. A page that changes meanwhile is looked at again."""
        for _ in range(5):
            try:
                return [Element(plain(e.name), e.role, e.is_enabled, e.handle, e.can_press, e.is_field)
                        for e in self.elements()]
            except Exception as error:  # noqa: BLE001, every system throws something else here
                last = error
                time.sleep(0.3)
        raise last

    def texts(self):
        seen = []
        for element in self.look():
            if element.name and element.name not in seen:
                seen.append(element.name)
        return seen

    def search(self, waited):
        """What is waited for may be there, but out of sight. Only a phone hides that from the tests."""

    def move(self, san, squares, own, on_board=False):
        """Makes a move, by typing it where the app knows that and nobody asks for the board."""
        if self.knows_typing and not on_board:
            self.type(san.rstrip("+#").replace("=", ""))
            return
        self.front()
        for square in (squares[:2], squares[2:4]):
            self.tap(*self.point(square, own))
            time.sleep(0.3)
        if "=" in san:
            self.press("Queen", "Queen…")

    def point(self, square, own):
        """Where the middle of a square is on the screen, for the color at the bottom."""
        left, top, width, height = self.board()
        file, rank = ord(square[0]) - ord("a"), int(square[1]) - 1
        if own == "black":
            file, rank = 7 - file, 7 - rank
        return round(left + width * (file + 0.5) / 8), round(top + height * (7.5 - rank) / 8)

    def board(self):
        """Left, top, width and height of the chessboard on the screen."""
        raise NotImplementedError

    def tap(self, x, y):
        """A click or a touch there."""
        raise NotImplementedError

    def wait(self, condition, seconds=20, what="it"):
        start = time.monotonic()
        seconds *= self.slowness
        end = start + seconds
        next_alarm = time.monotonic() + 10
        while True:
            value = condition()
            if value:
                return value
            if self.alarm and time.monotonic() > next_alarm:
                self.alarm()
                next_alarm = time.monotonic() + 10
            if time.monotonic() > end:
                self.shot("missing")
                raise NotThere(f"{self.system}: waited {seconds} s for {what}. On the screen: {self.texts()}")
            self.search(time.monotonic() - start)
            if not self.is_running():
                raise NotThere(f"{self.system}: cheese is gone, waited for {what}")
            time.sleep(0.25)

    def find(self, name, pressable=True):
        """The element with this name, or one that begins with it if the name ends with an ellipsis."""
        elements = [e for e in self.look() if e.can_press and e.is_enabled or not pressable]
        for one in self.also_called(name):
            for element in elements:
                if element.name == one or one.endswith("…") and element.name.startswith(one[:-1]):
                    return element
        return None

    def also_called(self, name):
        """What a button with this name may be called here."""
        return [name]

    def change_to(self, area):
        """Changes to this area, from the first page of any of them."""
        self.press(area)

    def leave(self, seconds=20):
        """Presses the button above the title, which names the page it leads to."""
        self.press("Back to…", seconds=seconds)

    def ways(self, area):
        """What leads to another page from the first page of this area."""
        return [e.name for e in self.look() if e.can_press and e.name.startswith("Open: ")]

    def sees(self, text):
        return any(text in one for one in self.texts())

    def wait_for(self, text, seconds=20):
        self.wait(lambda: self.sees(text), seconds, f"“{text}”")

    def settle(self):
        """Waits until the page stays the same for a moment. A running clock never does."""
        before = self.texts()
        for _ in range(6):
            time.sleep(0.2)
            now = self.texts()
            if now == before:
                return
            before = now

    def press(self, *names, seconds=20):
        """Presses the first of these names that is there."""
        def one():
            for name in names:
                element = self.find(name)
                if element:
                    return element
            return None
        what = " or ".join(f"“{name}”" for name in names)
        self.wait(one, seconds, what)
        # A page that was just opened may still be moving.
        self.settle()
        element = self.wait(one, seconds, what)
        self.log(f"press “{element.name}”")
        self.press_element(element)
        time.sleep(0.4)

    def fill(self, text, seconds=20):
        field = self.wait(lambda: next((e for e in self.look() if e.is_field), None), seconds, "a text field")
        self.fill_element(field, text)
        time.sleep(0.4)

    def shot(self, name):
        self.count += 1
        path = self.pictures / f"{self.system}-{self.count:02}-{name}.png"
        try:
            self.picture(path)
        except (OSError, subprocess.SubprocessError) as error:
            self.log(f"no picture: {error}")
        return path

    def log(self, text):
        print(f"{time.strftime('%H:%M:%S')} [{self.system}] {text}", flush=True)

    # The database.
    def query(self, sql):
        """Reads the database while the app is running."""
        path = self.database
        if not path.exists():
            return []
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            return connection.execute(sql).fetchall()
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error):
                self.log(f"the database does not answer: {error}")
            return []
        finally:
            connection.close()
