"""One side of a game against a friend. The other side runs the same with the other color, on the same
computer or anywhere else. Every move has to arrive in the database of both, and things go wrong on
purpose on the way: a move is taken back, one app is closed, the other one crashes."""
import time

from . import mail
from .app import NotThere

#: For the film about cheese: the trap of the Blackburne-Kostić Gambit, with a picture after every
#: move. Every second pair of moves is made with the mouse, the rest is typed.
GAME = """e4 e2e4, e5 e7e5, Nf3 g1f3, Nc6 b8c6, Bc4 f1c4, Nd4 c6d4, Nxe5 f3e5, Qg5 d8g5, Nxf7 e5f7,
Qxg2 g5g2, Rf1 h1f1, Qxe4+ g2e4, Be2 c4e2, Nf3# d4f3"""
GAME = [tuple(one.split()) for one in GAME.split(",")]
#: After this many moves of the game something happens.
TAKE_BACK, LEAVE_HOST, CLOSE_GUEST, KILL_HOST, CUT_GUEST, BLINK_GUEST = 4, 7, 10, 15, 18, 20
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

    def is_over(self, steps):
        """The mate may come so fast that the running game is gone before anybody looks."""
        played = []
        for step in steps:
            if step == "-1":
                played.pop()
            else:
                played.append(step)
        rows = self.app.query("SELECT moves FROM played_game ORDER BY id DESC LIMIT 1")
        return len(played) >= len(GAME) - 1 and bool(rows) and rows[0][0].split()[:len(played)] == played

    def wait_steps(self, steps, what):
        """The other side may already be further."""
        def there():
            now = self.steps()
            if now is None:
                return self.is_over(steps)
            return now[:len(steps)] == steps
        try:
            self.app.wait(there, self.patience, what)
        except NotThere as error:
            raise NotThere(f"{error}\nIn the database: {self.steps()}\nExpected: {steps}") from None

    # The way there.
    def open_page(self):
        self.app.wait(lambda: self.app.find("Next") or self.app.find("Open: A friend online"), 60,
                      "the start page")
        while self.app.find("Next"):
            self.app.press("Next")
        self.app.press("Open: A friend online")

    def connect(self):
        self.open_page()
        if self.is_host:
            self.app.press("Invite and play White")
            self.app.wait(lambda: self.app.query("SELECT code FROM invitation"), 60, "the invitation")
            self.app.wait_for("The game starts once your friend connects")
            self.app.shot("invited")
            if "elsewhere" in self.tricks:
                self.app.press("Back to “Play”")
                self.app.press("Practice")
            self.tell("code", self.app.query("SELECT code FROM invitation")[0][0])
        else:
            code = self.hear("code", 1500)
            self.app.press("Accept an invitation")
            self.app.fill(code)
            self.app.shot("code")
            self.app.press("Connect")
            self.app.shot("connecting")
        start = time.monotonic()
        # Nothing tells the host before the friend is there, and their machine may still be starting.
        if self.is_host and "elsewhere" in self.tricks:
            self.app.wait_for("Your friend is here", 1500)
            self.app.shot("arrived")
            self.app.press("Go to game")
        self.app.wait_for("move", 1500 if self.is_host else 120)
        self.app.log(f"connected after {time.monotonic() - start:.1f} s")
        self.app.shot("connected")

    def play(self):
        steps = []
        for number, (move, _) in enumerate(GAME):
            is_own = (number % 2 == 0) == self.is_host
            if is_own:
                self.app.wait_for("Your move", self.patience)
                # For the film: the other side takes its picture of the move before.
                time.sleep(3)
                self.make(number)
            steps.append(move)
            if number + 1 == len(GAME):
                break
            self.wait_steps(steps, f"{move}")
            time.sleep(1)
            self.app.shot(f"ply-{number + 1:02}")
            self.trick(number + 1, steps)

    def make(self, number):
        san, squares = GAME[number]
        own = "white" if self.is_host else "black"
        on_board = number % 4 > 1
        self.app.log(f"move {san}")
        self.app.move(san, squares, own, on_board)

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
                self.make(count - 1)
            steps.append(GAME[count - 1][0])
            self.wait_steps(steps, "the move again")
        if count == LEAVE_HOST and "elsewhere" in self.tricks:
            # Black moves next, and sees nothing of this. What came before leaving is no news.
            if self.is_host:
                self.app.press("Back to “Play”")
                self.app.press("Analyze")
                self.tell("elsewhere")
                self.app.wait_for("Your friend has moved", self.patience)
                self.app.shot("elsewhere")
                self.app.press("Go to game")
            else:
                self.hear("elsewhere")
        if count == CLOSE_GUEST and "close" in self.tricks:
            self.come_back("closed", self.app.close, is_me=not self.is_host)
        if count == KILL_HOST and "kill" in self.tricks:
            self.come_back("killed", self.app.kill, is_me=self.is_host)
        if count == CUT_GUEST and "cut" in self.tricks:
            self.cut()
        if count == BLINK_GUEST and "blink" in self.tricks:
            self.blink()

    def come_back(self, what, end, is_me):
        """One app goes away and is started again. The other one only waits."""
        if is_me:
            self.app.log(what)
            end()
            self.tell(what)
            self.hear(f"saw-{what}")
            self.app.start()
            self.app.shot(f"after-{what}")
            resume = "Resume game against your friend"
            self.app.wait(lambda: self.app.find(resume) or self.is_back(), 40, "the way back into the game")
            # Android goes back to it on its own if it was the system that closed the app.
            if not self.is_back():
                self.app.press(resume)
        else:
            self.hear(what)
            start = time.monotonic()
            self.app.wait_for("The connection is gone", self.patience)
            self.app.log(f"noticed after {time.monotonic() - start:.1f} s that the friend is gone")
            self.app.shot(f"friend-{what}")
            self.tell(f"saw-{what}")
        self.wait_back()

    def cut(self):
        """The network of the guest is gone until both have noticed, the apps keep running."""
        if not self.is_host:
            self.app.log("network off")
            self.network.off()
        try:
            start = time.monotonic()
            self.app.wait_for("The connection is gone", self.patience)
            self.app.log(f"noticed after {time.monotonic() - start:.1f} s that the connection is gone")
            self.app.shot("cut")
            self.tell("saw-cut")
            self.hear("saw-cut")
        finally:
            if not self.is_host:
                self.network.on()
                self.app.log("network on")
        self.wait_back()

    def blink(self):
        """The network of the guest is gone for a moment. Nobody has to notice."""
        if not self.is_host:
            self.app.log("network off for 8 s")
            self.network.off()
            time.sleep(8)
            self.network.on()
        self.wait_back()

    def is_back(self):
        return self.app.sees("Your move") or self.app.sees("Your friend's move")

    def wait_back(self):
        start = time.monotonic()
        self.app.wait(self.is_back, self.patience, "the connection to be back")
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

    def rematch(self):
        """The guest asks for it, the host agrees, and they swap the colors."""
        if "rematch" not in self.tricks:
            return
        if self.is_host:
            self.app.press("Accept the rematch", seconds=self.patience)
        else:
            self.app.press("Rematch")
        steps = []
        for number, (san, squares) in enumerate(GAME[:2]):
            if (number % 2 == 0) != self.is_host:
                self.app.wait_for("Your move", self.patience)
                self.app.log(f"move {san}")
                self.app.move(san, squares, "black" if self.is_host else "white", False)
            steps.append(san)
            self.wait_steps(steps, f"{san} in the rematch")
        self.app.shot("rematch")

    def run(self):
        try:
            self.app.start()
            self.connect()
            self.play()
            self.finish()
            self.rematch()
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
