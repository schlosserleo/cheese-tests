"""Does what a file says, line by line, and takes pictures. For looking at a page on a system that
is not here. A line that does not work is reported, and the walk goes on.

    press NAME         a button, row or choice, also if it is out of sight
    click NAME         the same with the mouse, which finds what lies above it
    show NAME          brings it into sight
    fill TEXT          into the first text field
    type TEXT          letters, wherever the focus is
    key NAME           Return, Escape, ctrl+s, ctrl+shift+c, shift+Return, alt+1
    tap e2             a square of the board, seen from the side of White
    draw e2 e4         with the right mouse button
    drag NAME e4       something onto a square
    over NAME          the mouse there
    scroll 5           the wheel, wherever the mouse is, down unless it is -5
    size 1200 800      the window
    shot NAME          a picture
    names              what is on the screen
    wait SECONDS
    follow             waits until the app has started itself again and goes on there

click, show, draw, drag, over, scroll and size only work on Windows and macOS so far, follow on Windows.
"""
import shutil
import time


def walk(app, folder):
    if (folder / "start.db").exists():
        shutil.copy(folder / "start.db", app.database)
    app.start()
    time.sleep(2)
    broken, before = [], "the start"
    for line in (folder / "steps.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        what, _, rest = line.partition(" ")
        if what != "follow" and not app.is_running():
            raise RuntimeError(f"cheese is gone after: {before}")
        before = line
        try:
            step(app, what, rest.strip())
        except Exception as error:  # noqa: BLE001, whatever it is, the other steps still matter
            broken.append(line)
            app.log(f"DOES NOT WORK: {line}: {type(error).__name__} {str(error)[:600]}")
    app.kill()
    app.log(f"{len(broken)} steps did not work: {broken}")


def step(app, what, rest):
    if what == "press":
        app.press(rest, seconds=6)
    elif what == "click":
        element = app.wait(lambda: app.find(rest), 6, rest)
        app.show(element)
        time.sleep(0.4)
        app.front()
        app.tap(*app.middle(element))
        time.sleep(0.8)
    elif what == "show":
        app.show(app.wait(lambda: app.find(rest, pressable=False), 6, rest))
        time.sleep(0.6)
    elif what == "fill":
        app.fill(rest, 6)
    elif what == "type":
        app.type(rest)
        time.sleep(0.5)
    elif what == "key":
        app.key(rest)
        time.sleep(0.5)
    elif what == "tap":
        app.tap(*app.point(rest, "white"))
        time.sleep(0.5)
    elif what == "draw":
        start, end = rest.split()
        app.draw(app.point(start, "white"), app.point(end, "white"))
        time.sleep(0.5)
    elif what == "drag":
        name, _, square = rest.rpartition(" ")
        app.drag(app.middle(app.wait(lambda: app.find(name), 6, name)), app.point(square, "white"))
        time.sleep(0.5)
    elif what == "over":
        app.point_at(app.middle(app.wait(lambda: app.find(rest, pressable=False), 6, rest)))
        time.sleep(0.8)
    elif what == "scroll":
        app.scroll(int(rest))
        time.sleep(0.8)
    elif what == "size":
        app.resize(*map(int, rest.split()))
        time.sleep(1)
    elif what == "shot":
        app.shot(rest)
    elif what == "names":
        app.log("\n  ".join(["on the screen:"] + [
            f"{e.role} {e.name!r}{'' if e.is_enabled else ' off'}" for e in app.look() if e.name]))
    elif what == "wait":
        time.sleep(float(rest))
    elif what == "follow":
        app.follow()
    else:
        raise ValueError(f"nobody knows the step {what}")
