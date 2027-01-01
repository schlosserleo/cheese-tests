"""The two Linux apps, through the interface for screen readers and xdotool for the keys."""
import subprocess
import time

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi, GLib  # noqa: E402

from .app import App, Element  # noqa: E402

PRESS = ("click", "press", "activate", "toggle")


class LinuxApp(App):
    system = "gnome"
    knows_typing = True
    #: GTK leaves out the frame of the window when it says where something is.
    edge = 5

    def launch(self):
        log = open(self.data / "log.txt", "ab")
        self.process = subprocess.Popen([self.program], env=self.environment(), stdout=log, stderr=log,
                                        cwd=self.data, start_new_session=True)

    def root(self):
        desktop = Atspi.get_desktop(0)
        for i in range(desktop.get_child_count()):
            one = desktop.get_child_at_index(i)
            if one is not None and one.get_process_id() == self.process.pid:
                return one
        return None

    def elements(self):
        Atspi.Accessible.clear_cache(Atspi.get_desktop(0))
        found = []
        root = self.root()
        if root is not None:
            self.walk(root, found, True)
        return found

    def walk(self, node, found, is_top):
        states = node.get_state_set()
        if not is_top and not states.contains(Atspi.StateType.SHOWING):
            return
        count = node.get_n_actions() if node.get_action_iface() else 0
        try:
            actions = [Atspi.Action.get_action_name(node, i) for i in range(count)]
        except GLib.GError:
            # GTK counts the action of a button that is off, but has no name for it.
            actions = []
        press = next((i for i, action in enumerate(actions) if action.lower() in PRESS), None)
        role = node.get_role_name()
        is_field = role in ("text", "entry") and states.contains(Atspi.StateType.EDITABLE)
        enabled = states.contains(Atspi.StateType.SENSITIVE)
        # A row of a list only reacts to the mouse and to Enter.
        is_row = press is None and role in ("list item", "table row") and states.contains(Atspi.StateType.FOCUSABLE)
        found.append(Element(node.get_name(), role, enabled, (node, press), press is not None or is_row, is_field))
        for i in range(node.get_child_count()):
            child = node.get_child_at_index(i)
            if child is not None:
                self.walk(child, found, False)

    def press_element(self, element):
        node, action = element.handle
        if action is None:
            self.click(node)
        else:
            node.do_action(action)

    def place(self):
        """Left and top of the window, and its height."""
        out = subprocess.run(["xdotool", "getwindowgeometry", "--shell", self.window()],
                             capture_output=True, text=True, check=True).stdout
        place = dict(line.split("=") for line in out.split() if "=" in line)
        return int(place["X"]), int(place["Y"]), int(place["HEIGHT"])

    def board(self):
        left, top, _ = self.place()
        board = next(e for e in self.look() if e.name.startswith("Chessboard"))
        box = board.handle[0].get_extents(Atspi.CoordType.WINDOW)
        return left + box.x + self.edge, top + box.y + self.edge, box.width, box.height

    def tap(self, x, y):
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], check=True)
        time.sleep(0.1)
        subprocess.run(["xdotool", "click", "1"], check=True)

    def click(self, node):
        """With the mouse, and with the wheel before that if it is too far down."""
        left, top, height = self.place()
        for _ in range(30):
            box = node.get_extents(Atspi.CoordType.WINDOW)
            x, y = box.x + box.width // 2, box.y + box.height // 2
            # A wide button may be at the bottom.
            if 60 < y < height - 90:
                break
            subprocess.run(["xdotool", "mousemove", str(left + x), str(top + height // 2), "click",
                            "5" if y > 60 else "4"], check=True)
            time.sleep(0.15)
        self.tap(left + x, top + y)

    def fill_element(self, element, text):
        node, _ = element.handle
        if not node.get_editable_text_iface() or not node.set_text_contents(text):
            node.grab_focus()
            self.type(text)

    def window(self):
        out = subprocess.run(["xdotool", "search", "--onlyvisible", "--pid", str(self.process.pid)],
                             capture_output=True, text=True).stdout.split()
        return out[-1] if out else None

    def front(self):
        window = self.window()
        if window:
            subprocess.run(["xdotool", "windowactivate", "--sync", window], timeout=10, check=False)

    def key(self, name):
        self.front()
        subprocess.run(["xdotool", "key", name], check=True)

    def type(self, text):
        self.front()
        subprocess.run(["xdotool", "type", "--delay", "60", text], check=True)

    def picture(self, path):
        window = self.window()
        subprocess.run(["import", "-window", window or "root", str(path)], check=True, timeout=30)

    def close(self):
        self.front()
        subprocess.run(["xdotool", "key", "alt+F4"], check=True)
        self.process.wait(20)


class PlasmaApp(LinuxApp):
    system = "plasma"
    knows_typing = False
    edge = 0
