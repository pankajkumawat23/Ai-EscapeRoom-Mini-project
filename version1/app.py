"""AI Escape Room, Version 1.

A Gradio chat app in which a Gemini model acts as the Game Master.

Run with:  python version1/app.py
"""

import os

import gradio as gr
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from game_config import ESCAPE_MARKER, INSTRUCTIONS, INTRO_TEXT, SYSTEM_PROMPT

# --- Settings -------------------------------------------------------------
load_dotenv()  # reads GEMINI_API_KEY and GEMINI_MODEL from the .env file
MODEL_NAME = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"

_client = None  # created on first use, then reused


def get_client():
    """Create the Gemini client the first time it is needed."""
    global _client
    if _client is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_api_key_here":
            raise ValueError("No API key found. Set GEMINI_API_KEY (see .env.example).")
        _client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                api_version="v1beta",  # the version used in Google's REST examples
                timeout=60_000,  # milliseconds
            ),
        )
    return _client


# --- LLM integration ------------------------------------------------------
def ask_game_master(history):
    """Send the whole conversation to Gemini and return the reply text.

    The API does not remember earlier requests. The game has "memory" only
    because we send the full history every time.
    """
    contents = []
    for message in history:
        role = "model" if message["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part(text=message["content"])]))

    response = get_client().models.generate_content(
        model=MODEL_NAME,
        contents=contents,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
    )
    if not response.text:
        raise RuntimeError("The model returned an empty reply.")
    return response.text.strip()


def friendly_error(error):
    """Turn a technical error into a message the player can understand."""
    if isinstance(error, ValueError):
        return str(error)
    if isinstance(error, errors.APIError):
        if error.code == 429:
            return "Free-tier rate limit reached. Wait a minute and send your message again."
        if error.code == 404:
            return f"Model '{MODEL_NAME}' was not found. Change GEMINI_MODEL."
        if error.code >= 500:
            return "Gemini is busy at the moment. Please send your message again."
        return f"Gemini rejected the request ({error.code}): {error.message}"
    return f"Could not get a reply from Gemini ({type(error).__name__}). Please try again."


# --- Game logic -----------------------------------------------------------
def has_escaped(history):
    """The game is won when a Game Master reply contains the escape marker."""
    return any(
        message["role"] == "assistant" and ESCAPE_MARKER in message["content"]
        for message in history
    )


def to_chat(history):
    """Build the messages shown on screen: the introduction plus the conversation."""
    chat = [{"role": "assistant", "content": INTRO_TEXT}]
    for message in history:
        text = message["content"]
        if message["role"] == "assistant":
            text = text.replace(ESCAPE_MARKER, "").strip()
        chat.append({"role": message["role"], "content": text})
    return chat


# --- Interface actions ----------------------------------------------------
# Each function returns values for: chat window, history, text box, send button, status line.

def play_turn(user_text, history):
    """Handle one player message."""
    user_text = (user_text or "").strip()
    if not user_text or has_escaped(history):
        yield gr.update(), history, gr.update(), gr.update(), gr.update()
        return

    new_history = history + [{"role": "user", "content": user_text}]

    # 1) Show the player's message straight away and lock the input while waiting.
    yield (
        to_chat(new_history),
        history,
        gr.update(value="", interactive=False),
        gr.update(interactive=False),
        "*The Game Master is thinking...*",
    )

    # 2) Ask the LLM.
    try:
        reply = ask_game_master(new_history)
    except Exception as error:
        # The failed turn is not saved. The text goes back into the box.
        yield (
            to_chat(history),
            history,
            gr.update(value=user_text, interactive=True),
            gr.update(interactive=True),
            f"⚠️ {friendly_error(error)}",
        )
        return

    new_history.append({"role": "assistant", "content": reply})
    turns = len(new_history) // 2
    escaped = has_escaped(new_history)

    if escaped:
        status = f"🎉 **You escaped in {turns} turns!** Press *Restart game* to play again."
    else:
        status = f"Turn {turns} · The door is still closed."

    # 3) Show the reply. Input stays locked after an escape.
    yield (
        to_chat(new_history),
        new_history,
        gr.update(interactive=not escaped),
        gr.update(interactive=not escaped),
        status,
    )


def new_game():
    """Clear the memory and start again."""
    return (
        to_chat([]),
        [],
        gr.update(value="", interactive=True),
        gr.update(interactive=True),
        "New game started.",
    )


# --- Web interface --------------------------------------------------------
def build_app():
    with gr.Blocks(title="AI Escape Room") as demo:
        gr.Markdown("# 🔐 AI Escape Room: The Blackwood Library\n"
                    "Your Game Master is a large language model.")

        with gr.Accordion("How to play", open=True):
            gr.Markdown(INSTRUCTIONS)

        chatbot = gr.Chatbot(
            value=to_chat([]), label="Game Master", height=450, buttons=["copy_all"]
        )

        with gr.Row():
            textbox = gr.Textbox(
                placeholder="What do you do? Example: I examine the desk.",
                show_label=False,
                scale=5,
            )
            send_button = gr.Button("Send", variant="primary", scale=1)

        status = gr.Markdown("The door is closed.")
        restart_button = gr.Button("Restart game")

        history = gr.State([])  # the game memory, separate for every browser session

        outputs = [chatbot, history, textbox, send_button, status]
        enter_event = textbox.submit(play_turn, [textbox, history], outputs)
        click_event = send_button.click(play_turn, [textbox, history], outputs)
        # "cancels" stops a reply that is still loading from reappearing after a restart.
        restart_button.click(new_game, None, outputs, cancels=[enter_event, click_event])
        # The bin icon on the chat window also restarts, so screen and memory always match.
        chatbot.clear(new_game, None, outputs, cancels=[enter_event, click_event])

    return demo


if __name__ == "__main__":
    build_app().launch()
