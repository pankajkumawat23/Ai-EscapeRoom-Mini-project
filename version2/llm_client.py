"""Shared Gemini connection for Version 2 (same settings as Version 1)."""

import os

from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv(find_dotenv(usecwd=True))  # reads GEMINI_API_KEY and GEMINI_MODEL from .env
MODEL_NAME = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"

_client = None  # created on first use, then reused


def has_api_key():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    return bool(key) and key != "your_api_key_here"


def get_client():
    """Create the Gemini client the first time it is needed."""
    global _client
    if _client is None:
        if not has_api_key():
            raise ValueError("No API key found. Set GEMINI_API_KEY (see .env.example).")
        _client = genai.Client(
            api_key=os.getenv("GEMINI_API_KEY").strip(),
            http_options=types.HttpOptions(api_version="v1beta", timeout=60_000),
        )
    return _client


def generate(system_prompt, user_text, response_schema=None):
    """One stateless request. With a schema, Gemini must answer in that JSON shape.

    Temperature is not set, because current Gemini models deprecate it (see V1 report).
    """
    config = types.GenerateContentConfig(system_instruction=system_prompt)
    if response_schema is not None:
        config.response_mime_type = "application/json"
        config.response_schema = response_schema
    response = get_client().models.generate_content(
        model=MODEL_NAME, contents=user_text, config=config)
    if response_schema is not None:
        if response.parsed is None:
            raise RuntimeError("The model did not return valid JSON.")
        return response.parsed
    if not response.text:
        raise RuntimeError("The model returned an empty reply.")
    return response.text.strip()


def friendly_error(error):
    """Turn a technical error into a message the player can understand."""
    if isinstance(error, ValueError):
        return str(error)
    if isinstance(error, errors.APIError):
        if error.code == 429:
            return "Free-tier rate limit reached. Wait a minute."
        if error.code == 404:
            return f"Model '{MODEL_NAME}' was not found. Change GEMINI_MODEL."
        if error.code >= 500:
            return "Gemini is busy at the moment."
        return f"Gemini rejected the request ({error.code}): {error.message}"
    return f"Could not reach Gemini ({type(error).__name__})."
