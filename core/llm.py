import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def generate(contents, config=None):
    """Call Gemini with retry and model fallback."""
    last = None
    for model in MODELS:
        for attempt in range(3):
            try:
                return _client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except Exception as e:
                last = e
                time.sleep(2 ** attempt)
    raise RuntimeError(f"LLM failed: {last}")


def ask(prompt: str) -> str:
    try:
        return generate(prompt).text or ""
    except Exception as e:
        return f"LLM error: {e}"