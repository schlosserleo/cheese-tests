# cheese-tests

Uses the apps of [cheese](https://git.twinkspace.org/Leo/cheese) the way a person does, on real machines with macOS, Windows and Linux and in an Android emulator, and lets them play each other over the internet. Nobody has to be there. The code of cheese is not here, every run fetches and builds it.

The tests find buttons by what a screen reader would read out, type and click moves, take a picture of every step, and compare it with what the app has written into its database.

## What it can do

| Test | What happens |
|---|---|
| `tour` | starts for the first time, opens every page from the start page, takes pictures, closes the window |
| `computer` | downloads Stockfish from inside the app, plays six moves, resigns, has the game analyzed |
| `walk` | does what `walk/steps.txt` says, line by line, and takes pictures. For looking at a new page on a system that is not here |
| `friend` | one app invites, the other one joins with the code. They play a game with castling, taking in passing, a promotion and mate. Both have to save the same game |

Tricks for `friend`, each at a fixed move: `takeback` (a move is taken back), `elsewhere` (the host goes to another page, and hears there that the guest has moved), `close` (the guest closes the app and comes back), `kill` (the app of the host crashes and comes back), `cut` (the network of the guest is gone until both have noticed), `blink` (it is gone for eight seconds). And `rematch`: after the game they swap the colors and begin another one.

## On GitHub

Under Actions, "Play", "Run workflow". Or from a terminal with `gh`:

```bash
scripts/github.sh start "windows-macos gnome-android" "windows macos"   # the games, the tours
scripts/github.sh run 53081675459                                       # how far it is
scripts/github.sh log 164373296510                                      # what one side did
scripts/github.sh pictures 53081675459 /tmp/pictures
```

- The fourth word after `start` is the version: a branch, a tag or a commit with all its 40 letters, without it `master`. `release:v1.0.0` takes the finished packages of that release (GNOME, Windows, macOS). The third one are the tricks.
- The games name the host first. The systems are `gnome`, `plasma`, `windows`, `macos` and `android`. `none` leaves out the pairs or the tours.
- The first build of a version takes up to 15 minutes, on Windows the longest. The same version again starts at once.
- The pictures are in the artifacts of the run, `play-1-windows-macos-host` and so on.
- The two sides send each other the invitation as a git object under `refs/mail/`, see `drive/mail.py`.

**Looking at one page.** Make a branch whose name begins with `run/`, with `walk/steps.txt` (the steps are explained in `drive/walk.py`), a `walk/start.db` if the app should not start empty, and the wishes in `plan.env`. Then the tours do these steps instead of every page. The same way shows an update: `CHEESE=release:v0.15.1`, steps up to "Restart cheese", then `follow` (Windows).

**The pages of the Android app without a phone.** "Android pages", "Run workflow", or a branch whose name begins with `pages/` and a `pages.env` with `CHEESE=` and `TESTS=`. That runs the tests in `apps/android` of cheese, which draw every page and check it for accessibility. The pictures are in the artifact `pages`.

Before you cancel a run, look whose branch it is on. Several people and agents work here at the same time.

## On your own Linux computer

```bash
scripts/packages.sh gnome run
scripts/session.sh python3 -m drive tour --system gnome --program /path/to/cheese
```

Two apps against each other need two terminals, one with `friend host`, one with `friend guest`, both with the same `--mail folder:/tmp/mail`, different `--data` and `--pictures`, and `CHEESE_RELAY=off` in the environment.

`scripts/networks.sh up` builds two homes with a router each and a relay between them, all on this computer (needs root and `iroh-relay`). Then each side runs with `networks.sh in a …` or `in b …` in front and with `CHEESE_RELAY=http://203.0.113.1:3340`. With `--network "scripts/networks.sh wire b"` the tricks `cut` and `blink` pull the cable of home b.

## When something fails

The log of a side ends with what it was waiting for and with everything that was on the screen. The last pictures are `missing` and `failed`. If only the other side gave up, look there.

If a button got another name or a page another place, change it in `drive/friend.py`, `drive/computer.py` or `drive/tour.py`. What a system does its own way is in `drive/atspi.py` (both Linux apps), `windows.py`, `macos.py` and `android.py`.
