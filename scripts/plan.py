"""Turns what was asked for into the jobs of a run.

    CHEESE   branch, tag or commit of cheese, or "release:v1.0.0" for the packages of a release
    PAIRS    who plays whom, the host first: "gnome-windows macos-gnome"
    TOURS    on which systems to look at every page: "windows macos"
"""
import json
import os
import subprocess

RUNNERS = {"gnome": "ubuntu-latest", "plasma": "ubuntu-latest", "windows": "windows-latest",
           "macos": "macos-latest", "android": "ubuntu-latest"}
SOURCE = "https://git.twinkspace.org/Leo/cheese.git"


def commit(name):
    out = subprocess.run(["git", "ls-remote", SOURCE, name, f"{name}^{{}}"], capture_output=True,
                         text=True, check=True).stdout.split("\n")
    found = [line.split("\t") for line in out if line]
    # The commit behind a tag is the one that ends with ^{}.
    found.sort(key=lambda one: not one[1].endswith("^{}"))
    return found[0][0] if found else name


cheese = os.environ.get("CHEESE") or "master"
release = cheese.removeprefix("release:") if cheese.startswith("release:") else ""
pairs = os.environ.get("PAIRS", "").replace("none", "").split()
tours = os.environ.get("TOURS", "").replace("none", "").split()
sides = []
for number, pair in enumerate(pairs):
    for side, system in zip(("host", "guest"), pair.split("-"), strict=True):
        sides.append({"pair": f"{number + 1}-{pair}", "side": side, "system": system,
                      "runner": RUNNERS[system]})
systems = sorted({side["system"] for side in sides} | set(tours))
with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
    print(f"release={release}", file=out)
    print(f"commit={commit(release or cheese)}", file=out)
    print("build=" + json.dumps([{"system": one, "runner": RUNNERS[one]} for one in systems]), file=out)
    print("sides=" + json.dumps(sides), file=out)
    print("tours=" + json.dumps([{"system": one, "runner": RUNNERS[one]} for one in tours]), file=out)
