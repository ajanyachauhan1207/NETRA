import os
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()
_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]


def ask(prompt: str) -> str:
    last = ""
    for model in MODELS:
        for attempt in range(3):
            try:
                r = _client.models.generate_content(
                    model=model, contents=prompt
                )
                return r.text or ""
            except Exception as e:
                last = str(e)
                time.sleep(2 ** attempt)
    return f"LLM error: {last}"