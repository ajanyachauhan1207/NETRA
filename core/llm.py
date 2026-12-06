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
    """Call Gemini with fast retry and model fallback."""
    last = None
    for model in TIERS.get(tier, MODELS):
        for attempt in range(2):
            try:
                return _client.models.generate_content(
                    model=model, contents=contents, config=config
                )
            except Exception as e:
                last = e
                time.sleep(0.35 * (attempt + 1))
    raise RuntimeError(f"LLM failed: {last}")


def generate_stream(contents, config=None, tier: str = "balanced"):
    """Yield text chunks from Gemini streaming API with model fallback."""
    last = None
    for model in TIERS.get(tier, MODELS):
        try:
            stream = _client.models.generate_content_stream(
                model=model, contents=contents, config=config
            )
            yielded = False
            for chunk in stream:
                txt = getattr(chunk, "text", None)
                if txt:
                    yielded = True
                    yield txt
            if yielded:
                return
        except Exception as e:
            last = e
    raise RuntimeError(f"LLM stream failed: {last}")


def ask(prompt: str, tier: str = "balanced") -> str:
    try:
        return generate(prompt, tier=tier).text or ""
    except Exception as e:
        return f"LLM error: {e}"
