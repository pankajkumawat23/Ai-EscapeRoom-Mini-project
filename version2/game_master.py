"""One player turn in Version 2:  text -> Action -> Python verdict -> narration.

    player text
       │  1. parse      (rules first, LLM only if needed)
       ▼
    Action
       │  2. validate and apply   (game_engine, Python decides)
       ▼
    new state + Outcome(facts)
       │  3. narrate    (LLM describes the facts, guard checks the reply)
       ▼
    reply shown to the player
"""

from action_parser import parse_with_llm, parse_with_rules
from game_engine import Action, apply_action
from llm_client import generate, has_api_key
from narrator import narrate


def play_turn(text, state, use_llm=None):
    """Play one turn. Returns (new_state, reply, debug_info).

    use_llm=None means: use the LLM if an API key is set, otherwise play offline.
    """

    if use_llm is None:
        use_llm = has_api_key()
    llm = generate if use_llm else None

    # 1. Parse
    action = parse_with_rules(text)
    parser_note = "rules"
    if action is None:
        if llm is not None:
            try:
                action = parse_with_llm(text, llm)
                parser_note = "llm"
            except Exception as error:
                action = Action("unknown")
                parser_note = f"llm failed ({type(error).__name__})"
        else:
            action = Action("unknown")
            parser_note = "rules (not understood)"

    # 2. Python decides
    new_state, outcome = apply_action(state, action, player_text=text)

    # 3. Narrate
    reply, source, note = narrate(outcome, new_state, text, llm)

    debug = {
        "parser": parser_note,
        "action": action.to_dict(),
        "result": outcome.status,
        "facts": outcome.facts,
        "narration": source + (f" ({note})" if note else ""),
    }
    return new_state, reply, debug
