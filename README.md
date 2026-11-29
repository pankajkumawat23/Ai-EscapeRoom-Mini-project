# AI-Powered Escape Room

An interactive escape-room game in which a Large Language Model is the Game Master.
You wake up inside a locked library. Explore it, find clues, solve three puzzles and open the door, all by typing in plain English.

**Status:** Version 1 is implemented. Version 2 (structured game state and action validation) is planned.

## The problem

Classic text adventures only understand fixed commands. This project uses an LLM so that the player can write freely, while the game still has a fixed room, fixed puzzles and one clear solution.

## The solution (Version 1)

- A **Gradio** web chat with an introduction, instructions and a restart button.
- A **Google Gemini** model that acts as Game Master, guided by a system prompt.
- The room described as a **Python dictionary** (5 objects, 2 collectable items, 3 puzzles).
- **Session memory:** the full conversation is sent to the model on every turn.
- **Escape detection:** the model writes a marker when the door opens, and Python ends the game.

## Technologies

Python 3.10+ · Gradio 6 · Google Gen AI SDK (`google-genai`) · Gemini `gemini-3.5-flash-lite` · python-dotenv · Jupyter

## Architecture

![Version 1 architecture](docs/architecture_v1.png)

In Version 1 the LLM applies the game rules. Python handles the interface, the memory and the end of the game, but does **not** check whether an action is allowed.

## Project structure

```
AI-Escape-Room/
├── version1/
│   ├── AI_Escape_Room_V1.ipynb   # complete game in one notebook, with explanations
│   ├── app.py                    # Gradio app and Gemini integration
│   ├── game_config.py            # room, puzzles, prompt (spoilers)
│   └── run_tests.py              # runs the test cases against the model
├── docs/
│   ├── architecture_v1.png       # diagram (source: architecture_v1.dot)
│   ├── test_cases_v1.md          # ten test cases
│   ├── walkthrough.md            # solution (spoilers)
│   └── Report_V1.docx / .pdf     # short report
├── screenshots/
├── requirements.txt
├── .env.example
└── .gitignore
```

The notebook is self-contained and holds the same code as the three `.py` files. If you change one, change the other too.

## Installation

1. Download the project and open a terminal in the `AI-Escape-Room` folder.
2. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```
3. Install the libraries:
   ```bash
   pip install -r requirements.txt
   ```
4. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
5. Copy `.env.example` to `.env` and put your key in it:
   ```bash
   cp .env.example .env             # Windows: copy .env.example .env
   ```

## Run

**As a web app**
```bash
python version1/app.py
```
Open the address shown in the terminal (usually http://127.0.0.1:7860).

**As a notebook**
```bash
jupyter lab version1/AI_Escape_Room_V1.ipynb
```
Then choose *Run All*. The notebook also works in Google Colab: upload it and add a secret named `GEMINI_API_KEY`, or paste the key when asked.

## How to play

Type actions such as `I examine the desk`, `I take the note`, `I enter 1234 on the drawer` or `Can I have a hint?`. Press **Restart game** to start again.

## Screenshot

Start screen:

![Start screen](screenshots/v1_start_screen.png)

## Testing

Ten test cases, including challenging situations, are described in [docs/test_cases_v1.md](docs/test_cases_v1.md).

```bash
python version1/run_tests.py
```

This sends about 25 requests and writes the transcripts to `test_results_v1.md`. Each result is judged by reading the transcript.

## Troubleshooting

| Message | What to do |
|---|---|
| No API key found | Check that `.env` exists and contains your key, then restart the app. |
| Rate limit reached | Wait a minute. If the daily limit is used up, try the next day or another free model. |
| Model was not found | Set `GEMINI_MODEL` in `.env` to a model listed in Google AI Studio. |
| Gemini rejected the request | Check that the key is complete and still active. |

Free-tier limits change over time, and Google may use free-tier prompts to improve its products, so do not type personal information into the game.

## Known limitations (Version 1)

- Only the prompt enforces the rules, so the model may allow impossible actions or invent details.
- There is no structured inventory or lock status.
- The full solution is in the prompt, so a determined player may extract it or force the door open.
- Replies differ between runs.
- The memory is lost when the page is reloaded.

## Planned for Version 2

Structured game state, Python action validation, inventory management, puzzle solutions kept away from the LLM, and adversarial testing.

## Acknowledgements

Built as a university mini project. AI coding assistance was used during development.
