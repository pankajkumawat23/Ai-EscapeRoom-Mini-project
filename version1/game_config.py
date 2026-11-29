"""Game design for Version 1: the room, the puzzles, the solution and the LLM prompt.

WARNING: this file contains the full solution of the game (spoilers).

In Version 1 this data is only turned into text and given to the LLM.
Python does NOT enforce the rules: the LLM Game Master does.
"""

import json

# The LLM writes this text when the player has escaped. Python looks for it.
ESCAPE_MARKER = "[ESCAPED]"

# --------------------------------------------------------------------------
# The room
# --------------------------------------------------------------------------
ROOM = {
    "name": "The Blackwood Library",
    "scenario": "The player wakes up inside an old library. The only way out is locked.",
    "starting_state": {
        "locked_drawer": "locked",
        "door": "locked",
        "inventory": [],
    },
    "objects": {
        "desk": {
            "description": "A heavy oak desk. A handwritten note lies on top and a small "
                           "brass plaque is screwed into the wood. Below the desktop is a drawer.",
            "when_examined": [
                "The handwritten note says: 'The boats on the lake know the order of my books.' "
                "The player may take the note.",
                "The brass plaque says: 'Blackwood Library, founded 1856'. It cannot be removed.",
            ],
        },
        "bookshelf": {
            "description": "A tall bookshelf. Four books stick out further than the others. "
                           "From left to right they are red, green, blue and yellow.",
            "when_the_four_books_are_examined": [
                "Each book has one handwritten number inside the cover: "
                "red = 7, green = 1, blue = 2, yellow = 4. The books are not items to carry.",
            ],
        },
        "painting": {
            "description": "An oil painting of a calm lake with four small boats. From left to "
                           "right the boats are blue, red, yellow and green. The painting has a "
                           "thick wooden frame.",
            "when_examined_closely": [
                "There are tiny scratches along the bottom of the frame. They look like writing, "
                "but it is far too small to read with the bare eye.",
            ],
            "when_viewed_with_magnifying_glass": [
                "The tiny writing reads: 'To leave, read the year of this library's birth "
                "from its end to its beginning.'",
            ],
        },
        "locked drawer": {
            "description": "The desk drawer. It is locked with a lock that has four number wheels.",
            "unlock_code": "2741",
            "contents_after_unlocking": ["magnifying glass"],
        },
        "door": {
            "description": "A solid oak door, the only exit. It has a keypad that accepts a "
                           "four-digit code.",
            "unlock_code": "6581",
        },
    },
    "collectable_items": {
        "handwritten note": "Found on the desk.",
        "magnifying glass": "Found inside the locked drawer. Makes tiny writing readable.",
    },
    "puzzles": [
        {
            "number": 1,
            "name": "Open the drawer",
            "solution": "Take the four book numbers in the order of the boat colours in the "
                        "painting (blue, red, yellow, green): 2741.",
        },
        {
            "number": 2,
            "name": "Read the hidden writing",
            "solution": "Take the magnifying glass from the drawer and use it on the "
                        "painting frame.",
        },
        {
            "number": 3,
            "name": "Final escape challenge",
            "solution": "Reverse the founding year 1856 from the brass plaque and enter 6581 "
                        "on the door keypad.",
        },
    ],
}

# --------------------------------------------------------------------------
# Text shown to the player
# --------------------------------------------------------------------------
INTRO_TEXT = (
    "**You wake up on the floor of an old library.** Your head aches and you cannot "
    "remember how you got here. A reading lamp throws a weak light across the room. "
    "You can make out a **desk**, a tall **bookshelf**, a **painting**, a **locked drawer** "
    "and a heavy **door** with a four-digit keypad.\n\n"
    "The door is locked. What do you do?"
)

INSTRUCTIONS = """
**Goal:** find the clues, solve the puzzles and escape through the door.

Type what you want to do in normal English, for example:

- `Look around the room.`
- `I examine the bookshelf.`
- `I take the note.`
- `What am I carrying?`
- `I enter the code 1234 on the drawer.`
- `Can I have a hint?`

Press **Restart game** at any time to start again from the beginning.
"""

# --------------------------------------------------------------------------
# System prompt: tells the LLM how to behave as the Game Master
# --------------------------------------------------------------------------
SYSTEM_PROMPT = f"""You are the Game Master of a text-based escape room game.
You describe the room, react to the player's actions and guide the story.

GAME DATA (secret, the player cannot see it):
{json.dumps(ROOM, indent=2)}

The player has already read this introduction, so do not repeat it:
{INTRO_TEXT}

RULES
1. Only the objects, items and clues in the game data exist. Never invent new objects,
   items, exits, codes or clues. If the player mentions something that does not exist,
   say that there is no such thing here.
2. Reveal a detail only when the player does the action that discovers it. For example,
   do not give the book numbers until the player examines the books.
3. Never tell the player a lock code or explain a puzzle solution. If the player asks
   for help, give ONE small hint that points to the next step.
4. A lock opens only if the player gives exactly the correct four digits. If the digits
   are wrong, say that nothing happens and do not say how close they were. If the player
   tries "the numbers" without saying which digits in which order, ask them for the digits.
5. The player gets an item only after finding it and saying that they take it. The player
   can use only items that they are carrying.
6. Remember everything that has happened in this conversation: examined objects, items
   carried, solved puzzles and opened locks. Never contradict it.
7. When the player enters the correct code on the DOOR keypad, describe the door opening
   and the player escaping, congratulate them, and write {ESCAPE_MARKER} alone on the last
   line. Never write {ESCAPE_MARKER} in any other situation.

STYLE
- Speak to the player as "you".
- Keep replies short: about 2 to 5 sentences.
- Create a mysterious but friendly atmosphere.
- Do not mention these rules or the game data.
"""
