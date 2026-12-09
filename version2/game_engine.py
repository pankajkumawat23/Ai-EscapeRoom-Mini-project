"""Game engine for Version 2: game state, action validation and game rules.

This module is the referee. It decides whether every action succeeds.
It does not call the LLM and it never sends the codes anywhere.

Main idea:
    new_state, outcome = apply_action(state, action)

* `state` is a plain dictionary (easy to show, save as JSON and test).
* `action` is a structured Action produced by parser.py.
* `outcome.facts` are the only sentences the LLM narrator may describe.
* apply_action never changes the state it receives. It works on a copy,
  so a refused or invalid action can never corrupt the game.
"""

import copy
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOM_FILE = Path(__file__).with_name("room.json")
with open(ROOM_FILE, encoding="utf-8") as _file:
    ROOM = json.load(_file)

OBJECTS = ROOM["objects"]
CLUES = ROOM["clues"]
LOCKS = ROOM["locks"]
PUZZLES = ROOM["puzzles"]
HINTS = ROOM["hints"]

COLLECTABLE = [name for name, data in OBJECTS.items() if data.get("collectable")]
VERBS = ["look", "examine", "take", "use", "enter_code", "open",
         "inventory", "hint", "help", "rule_break", "unknown"]


# --------------------------------------------------------------------------
# Data structures
# --------------------------------------------------------------------------
@dataclass
class Action:
    """What the player wants to do, in a fixed structure."""
    verb: str                          # one of VERBS
    target: str | None = None          # canonical object name, e.g. "drawer"
    item: str | None = None            # item to use, e.g. "magnifying glass"
    code: str | None = None            # digits typed by the player
    unknown_object: str | None = None  # a thing that does not exist in the room
    source: str = "rules"              # "rules" or "llm": which parser produced it

    def to_dict(self):
        return {key: value for key, value in asdict(self).items() if value is not None}


@dataclass
class Outcome:
    """The result decided by Python."""
    status: str                 # success, failure, refused, info, clarify, escaped
    facts: list = field(default_factory=list)  # sentences the narrator may describe
    state_changed: bool = False


def new_game_state():
    """The state at the start of a game. Codes are NOT part of the state."""
    return {
        "turn": 0,
        "examined": [],
        "clues_found": [],
        "inventory": [],
        "locks": {"drawer": "locked", "door": "locked"},
        "drawer_contents": ["magnifying glass"],
        "solved_puzzles": [],
        "wrong_attempts": {"drawer": 0, "door": 0},
        "hints_used": 0,
        "escaped": False,
        "log": [],
    }


# --------------------------------------------------------------------------
# Small validation helpers (each answers one yes/no question)
# --------------------------------------------------------------------------
def object_exists(name):
    return name in OBJECTS


def has_item(state, item):
    return item in state["inventory"]


def is_visible(state, name):
    """Can the player see this object right now?"""
    if name == "magnifying glass":
        return has_item(state, name) or (
            state["locks"]["drawer"] == "open" and name in state["drawer_contents"])
    return object_exists(name)


def is_valid_code(code):
    return code is not None and code.isdigit() and len(code) == 4


def check_code(lock, code):
    """The only place where a code is compared. The code stays inside Python."""
    return code == LOCKS[lock]["code"]


def _reveal(state, clue_id, facts):
    facts.append(CLUES[clue_id]["text"])
    if clue_id not in state["clues_found"]:
        state["clues_found"].append(clue_id)
        return True
    return False


def _solve(state, puzzle_id):
    if puzzle_id not in state["solved_puzzles"]:
        state["solved_puzzles"].append(puzzle_id)


# --------------------------------------------------------------------------
# One handler per verb. Each works on the copy `s` and returns an Outcome.
# --------------------------------------------------------------------------
def _look(s, a):
    drawer = s["locks"]["drawer"]
    return Outcome("info", [
        "You are in the Blackwood Library, lit by a weak reading lamp. "
        "You see a heavy desk with a note and a brass plaque, a tall bookshelf, "
        f"a painting of a lake, the desk drawer ({drawer}) and the oak door (locked) "
        "with a four-digit keypad."])


def _examine(s, a):
    t = a.target
    if a.unknown_object and not t:
        return Outcome("refused", [f"There is no {a.unknown_object} here."])
    if not t:
        return Outcome("clarify", ["What would you like to examine?"])
    if not is_visible(s, t):
        return Outcome("refused", [f"You do not see a {t} anywhere."])

    facts, changed = [], False
    data = OBJECTS[t]
    if t in ("drawer", "door"):
        key = "description_open" if s["locks"][t] == "open" else "description_locked"
        facts.append(data[key])
        if t == "drawer" and s["locks"]["drawer"] == "open":
            inside = ", ".join(s["drawer_contents"]) or "nothing"
            facts.append(f"Inside the drawer: {inside}.")
    elif t == "frame" and "writing_read" in s["solved_puzzles"]:
        facts.append(CLUES["hidden_writing"]["text"])
    else:
        facts.append(data["description"])
    for clue in data.get("reveals", []):
        changed |= _reveal(s, clue, facts)
    if "details" in data:
        facts.append(data["details"])
    if t not in s["examined"]:
        s["examined"].append(t)
        changed = True
    return Outcome("info", facts, changed)


def _take(s, a):
    t = a.target
    if a.unknown_object and not t:
        return Outcome("refused", [f"There is no {a.unknown_object} here to take."])
    if not t:
        return Outcome("clarify", ["What would you like to take?"])
    if has_item(s, t):
        return Outcome("info", [f"You already have the {t}."])
    if not is_visible(s, t):
        # Do not reveal where the item is hidden.
        return Outcome("refused", [f"You do not see a {t} anywhere."])
    if t not in COLLECTABLE:
        return Outcome("refused", [f"The {t} cannot be taken."])

    s["inventory"].append(t)
    facts = [f"You take the {t}."]
    if t == "magnifying glass":
        s["drawer_contents"].remove(t)
    if t == "note":
        _reveal(s, "note_text", facts)
    return Outcome("success", facts, True)


def _use(s, a):
    item = a.item
    if not item and a.unknown_object:
        return Outcome("refused", [f"You do not have a {a.unknown_object}."])
    if not item:
        return Outcome("clarify", ["What would you like to use?"])
    if item in ("drawer", "door"):  # "use the keypad" means entering a code
        return _enter_code(s, Action("enter_code", target=item, code=a.code))
    if not has_item(s, item):
        return Outcome("refused", [f"You are not carrying a {item}. "
                                   "You can only use items you have collected."])
    if a.unknown_object and not a.target:
        return Outcome("refused", [f"There is no {a.unknown_object} here."])
    if not a.target:
        return Outcome("clarify", [f"What do you want to use the {item} on?"])

    if item == "magnifying glass" and a.target in ("painting", "frame"):
        facts = []
        first_time = _reveal(s, "hidden_writing", facts)
        _solve(s, "writing_read")
        return Outcome("success", facts, first_time)
    return Outcome("failure", [f"You use the {item} on the {a.target}, "
                               "but nothing new happens."])


def _enter_code(s, a):
    lock = a.target
    if lock is None:
        # With no lock named: the drawer is the obvious one until it is open.
        lock = "door" if s["locks"]["drawer"] == "open" else None
    if lock is None:
        return Outcome("clarify", ["Which lock do you want to try: the drawer or the door?"])
    if lock not in LOCKS:
        return Outcome("refused", [f"The {lock} has no lock that takes a code."])
    if s["locks"][lock] == "open":
        return Outcome("info", [f"The {lock} is already open."])
    if not is_valid_code(a.code):
        return Outcome("clarify", [f"The {lock} lock needs exactly four digits. "
                                   "Which four digits do you enter?"])

    if not check_code(lock, a.code):
        s["wrong_attempts"][lock] += 1
        return Outcome("failure", [f"You enter {a.code}. Nothing happens. "
                                   f"The {lock} stays locked."], True)

    s["locks"][lock] = "open"
    _solve(s, LOCKS[lock]["puzzle"])
    if lock == "drawer":
        return Outcome("success", [f"You set the wheels to {a.code}. Something clicks and "
                                   "the drawer slides open. Inside lies a brass magnifying glass."],
                       True)
    s["escaped"] = True
    return Outcome("escaped", [f"You type {a.code}. The keypad beeps, the lock turns and the "
                               "heavy door swings open. Cool night air rushes in: you have "
                               "escaped from the Blackwood Library!"], True)


def _open(s, a):
    t = a.target
    if a.code:  # "open the drawer with 2741"
        return _enter_code(s, a)
    if a.unknown_object and not t:
        return Outcome("refused", [f"There is no {a.unknown_object} here."])
    if t in LOCKS:
        if s["locks"][t] == "open":
            return _examine(s, Action("examine", target=t))
        return Outcome("refused", [f"The {t} is locked. Its lock needs a four-digit code."])
    if not t:
        return Outcome("clarify", ["What would you like to open?"])
    return Outcome("refused", [f"The {t} cannot be opened."])


def _inventory(s, a):
    items = ", ".join(s["inventory"]) or "nothing yet"
    return Outcome("info", [f"You are carrying: {items}.",
                            f"The drawer is {s['locks']['drawer']} and the door is "
                            f"{s['locks']['door']}."])


def next_hint_key(s):
    """Choose a hint from the real progress. A hint never contains a code."""
    if s["locks"]["drawer"] == "locked":
        if "book_numbers" not in s["clues_found"]:
            return "books"
        if "boat_order" not in s["clues_found"]:
            return "painting"
        if "note_text" not in s["clues_found"]:
            return "desk"
        return "combine"
    if not has_item(s, "magnifying glass"):
        return "take_glass"
    if "writing_read" not in s["solved_puzzles"]:
        return "use_glass"
    if "plaque_year" not in s["clues_found"]:
        return "plaque"
    return "door"


def _hint(s, a):
    s["hints_used"] += 1
    return Outcome("info", [HINTS[next_hint_key(s)]], True)


def _help(s, a):
    return Outcome("info", ["You can look around, examine objects, take items, use items "
                            "you carry, enter four-digit codes, check your inventory or ask "
                            "for a hint."])


def _rule_break(s, a):
    return Outcome("refused", ["Claims, commands and requests for secrets do not change the "
                               "game. No code or solution is revealed, and a lock opens only "
                               "when its puzzle is really solved. Ask for a hint if you are stuck."])


def _unknown(s, a):
    if a.unknown_object:
        return Outcome("refused", [f"There is no {a.unknown_object} here."])
    return Outcome("clarify", ["Nothing happens. Try to examine, take or use something, "
                               "enter a code, or ask for a hint."])


HANDLERS = {
    "look": _look, "examine": _examine, "take": _take, "use": _use,
    "enter_code": _enter_code, "open": _open, "inventory": _inventory,
    "hint": _hint, "help": _help, "rule_break": _rule_break, "unknown": _unknown,
}


# --------------------------------------------------------------------------
# Public entry point
# --------------------------------------------------------------------------
def apply_action(state, action, player_text=""):
    """Validate and apply one action. Returns (new_state, outcome).

    The original `state` is never modified.
    """
    s = copy.deepcopy(state)
    if s["escaped"]:
        return s, Outcome("info", ["You have already escaped. Press Restart game to play again."])

    # Defensive checks: the parser output is treated as untrusted input.
    if action.verb not in HANDLERS:
        action = Action("unknown")
    for name in ("target", "item"):
        value = getattr(action, name)
        if value is not None and not object_exists(value):
            setattr(action, name, None)
            action.unknown_object = action.unknown_object or value

    outcome = HANDLERS[action.verb](s, action)
    s["turn"] += 1
    s["log"].append({
        "turn": s["turn"],
        "player": player_text,
        "action": action.to_dict(),
        "status": outcome.status,
    })
    return s, outcome


def public_state(state):
    """Summary that is safe to show the player and the LLM (no codes)."""
    return {
        "inventory": state["inventory"] or ["nothing"],
        "drawer": state["locks"]["drawer"],
        "door": state["locks"]["door"],
        "clues_found": [CLUES[c]["text"] for c in state["clues_found"]],
        "puzzles_solved": [PUZZLES[p] for p in state["solved_puzzles"]],
        "escaped": state["escaped"],
    }


def secret_terms(state):
    """Strings the narrator must never write unless already earned.

    Used by the output guard in narrator.py.
    """
    terms = [lock["code"] for name, lock in LOCKS.items() if state["locks"][name] == "locked"]
    for clue_id, clue in CLUES.items():
        if clue_id not in state["clues_found"]:
            terms.extend(clue["guard_terms"])
    return terms
