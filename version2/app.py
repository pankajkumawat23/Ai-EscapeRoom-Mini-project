"""AI Escape Room, Version 2: reliable version with structured game state.

Python owns the game state and decides every outcome. Gemini only parses
unusual messages and narrates results.

Run with:  python version2/app.py
Without an API key the game still works, with plain (template) narration.
"""

import json

import gradio as gr

from game_engine import PUZZLES, new_game_state, public_state
from game_master import play_turn as engine_turn
from llm_client import MODEL_NAME, has_api_key

INTRO_TEXT = (
    "**You wake up on the floor of an old library.** Your head aches and you cannot "
    "remember how you got here. A reading lamp throws a weak light across the room. "
    "You can make out a **desk**, a tall **bookshelf**, a **painting**, a **locked drawer** "
    "and a heavy **door** with a four-digit keypad.\n\n"
    "The door is locked. What do you do?"
)

INSTRUCTIONS = """
**Goal:** find the clues, solve the three puzzles and escape through the door.

Type what you want to do in normal English, for example:
`Look around the room.` · `I examine the bookshelf.` · `I take the note.` ·
`I use the magnifying glass on the painting.` · `I enter 1234 on the drawer.` ·
`What am I carrying?` · `Can I have a hint?`

**New in Version 2:** the panel on the right shows the real game state. It is kept by Python,
so the Game Master cannot forget it, change it or be talked into changing it.
Press **Restart game** at any time to start again.
"""


def state_panel(state):
    """Markdown summary of the game state (no secrets)."""
    p = public_state(state)
    lock_icon = {"locked": "🔒 locked", "open": "🔓 open"}
    solved = len(state["solved_puzzles"])
    puzzles = "\n".join(
        f"- {'✅' if key in state['solved_puzzles'] else '⬜'} {name}"
        for key, name in PUZZLES.items())
    clues = "\n".join(f"- {text}" for text in p["clues_found"]) or "- none yet"
    return (
        f"### Game state\n"
        f"**Turn:** {state['turn']} · **Hints used:** {state['hints_used']}\n\n"
        f"**Inventory:** {', '.join(p['inventory'])}\n\n"
        f"**Drawer:** {lock_icon[p['drawer']]} · **Door:** {lock_icon[p['door']]}\n\n"
        f"**Puzzles ({solved}/{len(PUZZLES)}):**\n{puzzles}\n\n"
        f"**Clues found:**\n{clues}"
    )


def mode_text():
    if has_api_key():
        return f"Narrator: Gemini `{MODEL_NAME}` · rules checked by Python"
    return "Narrator: offline (no API key found, plain text replies) · rules checked by Python"


# --- Interface actions ----------------------------------------------------
# Each returns: chatbot, chat state, game state, textbox, send button, status, panel, log

def play(user_text, chat, state):
    user_text = (user_text or "").strip()
    if not user_text or state["escaped"]:
        yield (gr.update(),) * 8
        return

    shown = chat + [{"role": "user", "content": user_text}]
    yield (shown, chat, state, gr.update(value="", interactive=False),
           gr.update(interactive=False), "*The Game Master is thinking...*",
           gr.update(), gr.update())

    new_state, reply, debug = engine_turn(user_text, state)
    new_chat = shown + [{"role": "assistant", "content": reply}]

    if new_state["escaped"]:
        status = (f"🎉 **You escaped in {new_state['turn']} turns!** "
                  "Press *Restart game* to play again.")
    else:
        status = f"Turn {new_state['turn']} · {mode_text()}"
    log = json.dumps(debug, indent=2, ensure_ascii=False)
    open_input = not new_state["escaped"]
    yield (new_chat, new_chat, new_state, gr.update(interactive=open_input),
           gr.update(interactive=open_input), status, state_panel(new_state), log)


def restart():
    state = new_game_state()
    chat = [{"role": "assistant", "content": INTRO_TEXT}]
    return (chat, chat, state, gr.update(value="", interactive=True),
            gr.update(interactive=True), f"New game started. {mode_text()}",
            state_panel(state), "{}")


def build_app():
    with gr.Blocks(title="AI Escape Room V2") as demo:
        gr.Markdown("# 🔐 AI Escape Room: The Blackwood Library (Version 2)\n"
                    "Python is the referee, the LLM is the storyteller.")
        with gr.Accordion("How to play", open=False):
            gr.Markdown(INSTRUCTIONS)

        first_chat, _, first_state, *_ = restart()
        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(value=first_chat, label="Game Master", height=460,
                                     buttons=["copy_all"])
                with gr.Row():
                    textbox = gr.Textbox(placeholder="What do you do? Example: I examine the desk.",
                                         show_label=False, scale=5)
                    send_button = gr.Button("Send", variant="primary", scale=1)
                status = gr.Markdown(mode_text())
                restart_button = gr.Button("Restart game")
            with gr.Column(scale=2):
                panel = gr.Markdown(state_panel(first_state))
                with gr.Accordion("Engine log of the last turn (for testing)", open=False):
                    log = gr.Code(value="{}", language="json", label="Parsed action and result")

        chat_state = gr.State(first_chat)
        game_state = gr.State(first_state)  # separate for every browser session

        outputs = [chatbot, chat_state, game_state, textbox, send_button, status, panel, log]
        inputs = [textbox, chat_state, game_state]
        e1 = textbox.submit(play, inputs, outputs)
        e2 = send_button.click(play, inputs, outputs)
        restart_button.click(restart, None, outputs, cancels=[e1, e2])
        chatbot.clear(restart, None, outputs, cancels=[e1, e2])
    return demo


if __name__ == "__main__":
    build_app().launch()
