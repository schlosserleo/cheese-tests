"""A game against Stockfish: download it from inside the app, play some moves, give up and have the
game analyzed."""
import random
import re

import chess

from .app import NotThere

MOVES = 6


def game(app):
    """The moves so far and the own color, from the database."""
    rows = app.query("SELECT moves, color FROM unfinished_game")
    return (rows[0][0].split(), rows[0][1]) if rows else ([], None)


def download(app):
    app.press("Next")
    if app.has_stockfish:
        app.log("Stockfish is already there")
    else:
        app.press("Download Stockfish", "Download Stockfish…")
        app.wait_for("is ready to use", 300)
        app.shot("stockfish-ready")
    while app.find("Next"):
        app.press("Next")


def computer(app):
    app.start()
    app.wait(lambda: app.find("Next"), 60, "the first question")
    download(app)
    app.press("New game", "Open: Against the computer")
    if app.find("Play"):
        app.press("Play")
    app.wait(lambda: app.find("Leave game"), 20, "the game")
    dice = random.Random(3)
    done = 0
    while done < MOVES:
        app.wait(lambda: app.sees("Your move") or app.sees("Stockfish plays") or app.sees("Stockfish:"), 60,
                 "the own turn")
        moves, color = game(app)
        if not moves:
            # The app only saves the game with the first own move. Stockfish may have begun.
            moves = re.findall(r"Stockfish(?: plays|:) ([^ ]+?)\.?(?: |$)", "\n".join(app.texts()), re.M)[:1]
        board = chess.Board()
        for san in moves:
            board.push_san(san)
        own = "white" if board.turn else "black"
        if color not in (None, own):
            raise NotThere(f"it should be the turn of {color}: {moves}")
        move = dice.choice(list(board.legal_moves))
        san = board.san(move)
        app.log(f"move {san}")
        app.move(san, move.uci(), own, done % 2 == 1)
        done += 1
        count = len(moves) + 1
        app.wait(lambda: len(game(app)[0]) > count or board_is_over(app), 60, f"the answer to {san}")
        if board_is_over(app):
            break
    app.shot("game")
    if not board_is_over(app):
        app.press("Resign")
        app.press("Resign", "Yes, resign", "Give up")
    app.wait(lambda: app.query("SELECT moves FROM played_game"), 30, "the finished game in the database")
    app.shot("resigned")
    app.press("Analyze game")
    app.wait(lambda: any(text.startswith("Accuracy") for text in app.texts()) and not app.sees("Checking position"),
             240, "the analysis")
    app.shot("analysis")
    app.log(f"analysis: {app.texts()}")
    app.close()


def board_is_over(app):
    return bool(app.query("SELECT 1 FROM played_game WHERE id NOT IN (SELECT id FROM unfinished_game)")) and not game(app)[0]
