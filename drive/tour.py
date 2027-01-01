"""Opens every page the first page of each area leads to, and takes a picture of each."""
import time

from .app import AREAS


def tour(app):
    app.start()
    app.shot("first-start")
    app.wait(lambda: app.find("Next") or app.find("Practice"), 60, "the start page")
    while app.find("Next"):
        app.press("Next")
    app.wait(lambda: app.find("Practice"), 20, "the switch between the areas")
    missing, count = [], 0
    for area in AREAS:
        app.change_to(area)
        app.shot(area.lower())
        start = app.texts()
        app.log(f"{area}: {start}")
        for way in app.ways(area):
            count += 1
            app.press(way)
            # A slow machine still shows the page before for a moment.
            for _ in range(10):
                texts = app.texts()
                new = [text for text in texts if text not in start and not text.startswith("Back to")]
                if new:
                    break
                time.sleep(0.5)
            app.shot(way.removeprefix("Open: ").lower().replace(" ", "-"))
            app.log(f"{way}: {texts}")
            if not new:
                missing.append(way)
            app.leave()
            # Android does not offer the area that is open already.
            app.wait(lambda: any(app.find(one) for one in AREAS), 20, "the first page again")
    app.close()
    if app.is_running():
        raise RuntimeError("the app is still there after closing its window")
    if missing or count < 8:
        raise RuntimeError(f"empty pages: {missing}, pages: {count}")
