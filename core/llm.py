import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
TIERS = {
    "balanced": MODELS,
    "fast": list(reversed(MODELS)),
    "pro": ["gemini-3.5-pro", *MODELS],
}


def generate(contents, config=None, tier: str = "balanced"):
    """Call Gemini with retry and model fallback."""
    last = None
    for model in TIERS.get(tier, MODELS):
        for attempt in range(3):
            try:
                return _client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except Exception as e:
                last = e
                time.sleep(2 ** attempt)
    raise RuntimeError(f"LLM failed: {last}")


def ask(prompt: str, tier: str = "balanced") -> str:
    try:
        return generate(prompt, tier=tier).text or ""
    except Exception as e:
        return f"LLM error: {e}"