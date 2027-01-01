"""Opens every page the start page leads to and takes a picture of each."""


def tour(app):
    app.start()
    app.shot("first-start")
    app.wait(lambda: app.find("Next") or app.find("Open: Against the computer"), 60, "the start page")
    while app.find("Next"):
        app.press("Next")
    app.shot("start")
    app.log(f"start page: {app.texts()}")
    ways = [e.name for e in app.look() if e.can_press and e.name.startswith("Open: ")]
    missing = []
    for way in ways:
        app.press(way)
        app.shot(way.removeprefix("Open: ").lower().replace(" ", "-"))
        texts = app.texts()
        app.log(f"{way}: {texts}")
        if len(texts) < 5:
            missing.append(way)
        app.press("Back")
        app.wait(lambda: app.find(way), 20, "the start page again")
    app.close()
    if app.is_running():
        raise RuntimeError("the app is still there after closing its window")
    if missing or not ways:
        raise RuntimeError(f"empty pages: {missing}, pages: {ways}")
