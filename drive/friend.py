"""One side of a game against a friend. The other side runs the same with the other color, on the same
computer or anywhere else. Every move has to arrive in the database of both, and things go wrong on
purpose on the way: a move is taken back, one app is closed, the other one crashes."""
import time

from . import mail
from .app import NotThere

#: Castling on both sides, taking in passing, a promotion with check, and mate.
GAME = ("e4 Nc6 Nf3 b6 Be2 Bb7 O-O e6 e5 Qe7 d4 O-O-O a3 d5 exd6 Qf6 dxc7 Qg6 cxd8=Q+ Nxd8 "
        "Ne5 Qxg2#").split()
#: After this many moves of the game something happens.
TAKE_BACK, CLOSE_GUEST, KILL_HOST, CUT_GUEST = 4, 10, 15, 18
OVER = ("Checkmate, you won.", "Checkmate, you lost.")


class Side:
    def __init__(self, app, box, is_host, patience, tricks, network=None):
        self.app, self.box, self.is_host = app, box, is_host
        self.patience, self.tricks, self.network = patience, tricks, network
        self.own = "host" if is_host else "guest"
        self.other = "guest" if is_host else "host"
        app.alarm = self.check_other

    # Messages.
    def tell(self, name, text="ok"):
        self.box.put(f"{self.own}-{name}", text)

    def hear(self, name, seconds=None):
        return mail.wait(self.box, f"{self.other}-{name}", seconds or self.patience,
                         stop=[f"{self.other}-failed"])

    def check_other(self):
        reason = self.box.get(f"{self.other}-failed")
        if reason is not None:
            raise RuntimeError(f"the other side gave up: {reason}")

    # What the database says.
    def steps(self):
        """The moves so far, with "-1" where one was taken back."""
        rows = self.app.query("SELECT standing FROM friend_game")
        if rows:
            return rows[0][0].split("\n")[2].split()
        return None

    def wait_steps(self, steps, what):
        def there():
            now = self.steps()
            return now is not None and now == steps
        try:
            self.app.wait(there, self.patience, what)
        except NotThere as error:
            raise NotThere(f"{error}\nIn the database: {self.steps()}\nExpected: {steps}") from None

    # The way there.
    def open_page(self):
        self.app.wait(lambda: self.app.find("Next") or self.app.find("Open: Against a friend online"), 60,
                      "the start page")
        while self.app.find("Next"):
            self.app.press("Next")
        self.app.press("Open: Against a friend online")

    def connect(self):
        self.open_page()
        if self.is_host:
            self.app.press("Invite and play White")
            self.app.wait(lambda: self.app.query("SELECT code FROM invitation"), 60, "the invitation")
            self.app.wait_for("The game starts once your friend connects")
            self.app.shot("invited")
            self.tell("code", self.app.query("SELECT code FROM invitation")[0][0])
        else:
            code = self.hear("code", 1500)
            self.app.press("Enter a link or code")
            self.app.fill(code)
            self.app.shot("code")
            self.app.press("Connect")
        start = time.monotonic()
        # Nothing tells the host before the friend is there, and their machine may still be starting.
        self.app.wait_for("move", 1500 if self.is_host else 120)
        self.app.log(f"connected after {time.monotonic() - start:.1f} s")
        self.app.shot("connected")

    def play(self):
        steps = []
        for number, move in enumerate(GAME):
            is_own = (number % 2 == 0) == self.is_host
            if is_own:
                self.app.wait_for("Your move", self.patience)
                self.app.log(f"move {move}")
                self.app.type(move.rstrip("+#").replace("=", ""))
            steps.append(move.rstrip("+#"))
            if number + 1 == len(GAME):
                break
            self.wait_steps(steps, f"{move}")
            self.trick(number + 1, steps)

    def trick(self, count, steps):
        """What goes wrong after this many moves. Both sides know about it."""
        if count == TAKE_BACK and "takeback" in self.tricks:
            # Black has just moved.
            if self.is_host:
                self.app.press("Allow takeback", seconds=self.patience)
            else:
                self.app.press("Ask to take back")
            steps.append("-1")
            self.wait_steps(steps, "the move taken back")
            self.app.shot("taken-back")
            if not self.is_host:
                self.app.wait_for("Your move", self.patience)
                self.app.type(GAME[count - 1])
            steps.append(GAME[count - 1])
            self.wait_steps(steps, "the move again")
        if count == CLOSE_GUEST and "close" in self.tricks:
            self.come_back("closed", self.app.close, is_me=not self.is_host)
        if count == KILL_HOST and "kill" in self.tricks:
            self.come_back("killed", self.app.kill, is_me=self.is_host)
        if count == CUT_GUEST and "cut" in self.tricks:
            self.cut()

    def come_back(self, what, end, is_me):
        """One app goes away and is started again. The other one only waits."""
        if is_me:
            self.app.log(what)
            end()
            self.tell(what)
            self.hear(f"saw-{what}")
            self.app.start()
            self.app.shot(f"after-{what}")
            self.app.press("Resume game against your friend")
        else:
            self.hear(what)
            start = time.monotonic()
            self.app.wait_for("The connection is gone", self.patience)
            self.app.log(f"noticed after {time.monotonic() - start:.1f} s that the friend is gone")
            self.app.shot(f"friend-{what}")
            self.tell(f"saw-{what}")
        start = time.monotonic()
        self.app.wait(lambda: self.app.sees("Your move") or self.app.sees("Your friend's move"),
                      self.patience, "the connection to be back")
        self.app.log(f"back after {time.monotonic() - start:.1f} s")

    def cut(self):
        """The network of the guest is gone for a while, the app keeps running."""
        if not self.is_host:
            self.app.log("network off")
            self.network.off()
        try:
            start = time.monotonic()
            self.app.wait_for("The connection is gone", self.patience)
            self.app.log(f"noticed after {time.monotonic() - start:.1f} s that the connection is gone")
            self.app.shot("cut")
        finally:
            if not self.is_host:
                self.network.on()
                self.app.log("network on")
        start = time.monotonic()
        self.app.wait(lambda: self.app.sees("Your move") or self.app.sees("Your friend's move"),
                      self.patience, "the connection to be back")
        self.app.log(f"back after {time.monotonic() - start:.1f} s")

    def finish(self):
        over = OVER[1] if self.is_host else OVER[0]
        self.app.wait_for(over, self.patience)
        self.app.shot("over")
        rows = self.app.query("SELECT moves, color, is_remote FROM played_game")
        if len(rows) != 1:
            raise NotThere(f"there should be one saved game, but there are {rows}")
        moves = rows[0][0]
        self.app.log(f"saved: {rows[0]}")
        self.tell("moves", moves)
        theirs = self.hear("moves")
        if theirs.split() != moves.split():
            raise NotThere(f"the two sides saved different games: {moves} and {theirs}")
        if len(moves.split()) != len(GAME):
            raise NotThere(f"the saved game has {len(moves.split())} moves instead of {len(GAME)}: {moves}")

    def run(self):
        try:
            self.app.start()
            self.connect()
            self.play()
            self.finish()
        except BaseException as error:
            self.app.alarm = None
            self.app.shot("failed")
            try:
                self.tell("failed", f"{type(error).__name__}: {error}"[:3000])
            except Exception as another:  # noqa: BLE001
                self.app.log(f"could not tell the other side: {another}")
            raise
        finally:
            if self.app.is_running():
                self.app.kill()
