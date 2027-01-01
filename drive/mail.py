"""Short messages between the two sides of a game: the invitation, and whether the other side is still
fine. On one computer that is a folder, between two machines of GitHub it is the repository."""
import os
import pathlib
import subprocess
import time


class Folder:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.path.mkdir(parents=True, exist_ok=True)

    def put(self, name, text):
        part = self.path / f".{name}"
        part.write_text(text)
        part.replace(self.path / name)

    def get(self, name):
        path = self.path / name
        return path.read_text() if path.exists() else None


class Git:
    """Every message is a commit without files, under a name that is no branch. Nobody gets a mail for
    that, and it needs no rights but the one to push."""

    def __init__(self, room, repository="."):
        self.room = f"refs/mail/{room}"
        self.repository = repository

    def git(self, *arguments, text=""):
        return subprocess.run(["git", "-c", "user.name=cheese-tests", "-c", "user.email=tests@invalid",
                               *arguments], cwd=self.repository, input=text, text=True,
                              capture_output=True, check=True, timeout=60).stdout.strip()

    def patiently(self, *arguments):
        for attempt in range(6):
            try:
                return self.git(*arguments)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                last = error
                time.sleep(2 * attempt + 1)
        raise last

    def put(self, name, text):
        tree = self.git("mktree")
        commit = self.git("commit-tree", tree, text=text)
        self.patiently("push", "-q", "--force", "origin", f"{commit}:{self.room}/{name}")

    def get(self, name):
        found = self.patiently("ls-remote", "origin", f"{self.room}/{name}")
        if not found:
            return None
        commit = found.split()[0]
        self.patiently("fetch", "-q", "--depth=1", "origin", f"{self.room}/{name}")
        return self.git("log", "-1", "--format=%B", commit).strip()


def room(where):
    """`folder:PATH` or `git:ROOM`."""
    kind, _, rest = where.partition(":")
    return Folder(rest) if kind == "folder" else Git(rest, os.environ.get("MAIL_REPOSITORY", "."))


def wait(box, name, seconds, pause=3, stop=()):
    """Waits for a message. One of the names in `stop` means that the other side has given up."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        text = box.get(name)
        if text is not None:
            return text
        for bad in stop:
            reason = box.get(bad)
            if reason is not None:
                raise RuntimeError(f"the other side gave up: {reason}")
        time.sleep(pause)
    raise TimeoutError(f"no “{name}” from the other side after {seconds} s")
