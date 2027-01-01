"""python -m drive friend host|guest --system gnome --program PATH --mail folder:/tmp/mail"""
import argparse
import importlib
import pathlib
import shutil
import sys
import traceback

from . import mail
from .app import NotThere

SYSTEMS = {"gnome": ("atspi", "LinuxApp"), "plasma": ("atspi", "PlasmaApp"),
           "windows": ("windows", "WindowsApp"), "macos": ("macos", "MacApp"),
           "android": ("android", "AndroidApp")}


def main():
    # Windows would not know every character of a page.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="drive", description=__doc__)
    parser.add_argument("what", choices=["friend", "tour", "computer", "look", "walk"])
    parser.add_argument("side", nargs="?", choices=["host", "guest"])
    parser.add_argument("--system", required=True, choices=SYSTEMS)
    parser.add_argument("--program", required=True, help="the app, for Android the package file")
    parser.add_argument("--data", default="data", help="folder for the database, is emptied first")
    parser.add_argument("--pictures", default="pictures")
    parser.add_argument("--mail", default="folder:mail", help="folder:PATH or git:ROOM")
    parser.add_argument("--patience", type=int, default=90, help="seconds until something counts as broken")
    parser.add_argument("--tricks", default="takeback,close,kill", help="also: cut and blink, with --network")
    parser.add_argument("--network", help="command that takes `off` or `on`, for the trick `cut`")
    parser.add_argument("--walk", type=pathlib.Path, default=pathlib.Path("walk"),
                        help="for walk: the folder with steps.txt, and start.db to begin with that")
    parser.add_argument("press", nargs="*", help="for look: what to press first")
    arguments = parser.parse_args()
    module, name = SYSTEMS[arguments.system]
    system = getattr(importlib.import_module(f".{module}", __package__), name)
    shutil.rmtree(arguments.data, ignore_errors=True)
    app = system(arguments.program, arguments.data, arguments.pictures)
    try:
        if arguments.what == "friend":
            from .friend import Side
            from .network import Network
            tricks = [trick for trick in arguments.tricks.split(",") if trick]
            network = Network(arguments.network) if arguments.network else None
            Side(app, mail.room(arguments.mail), arguments.side == "host", arguments.patience, tricks,
                 network).run()
        elif arguments.what == "computer":
            from .computer import computer
            computer(app)
        elif arguments.what == "walk":
            from .walk import walk
            walk(app, arguments.walk)
        elif arguments.what == "tour":
            from .tour import tour
            tour(app)
        else:
            app.start()
            for name in arguments.press:
                app.press(name)
            for element in app.look():
                print(element.role, repr(element.name), "press" if element.can_press else "",
                      "field" if element.is_field else "", "" if element.is_enabled else "off")
            app.shot("look")
            app.kill()
    except (NotThere, RuntimeError, TimeoutError) as error:
        traceback.print_exc()
        print(f"\nFAILED: {error}", file=sys.stderr)
        sys.exit(1)
    print(f"OK: {arguments.what} on {arguments.system}")


main()
