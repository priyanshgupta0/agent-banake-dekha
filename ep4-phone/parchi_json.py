"""parchi_json.py: Gemini structured outputs on a parchi photo, without the agent. From this folder:

    python parchi_json.py samples/parchi1.jpg

Sends the photo to Gemini (Google GenAI SDK, Interactions API) with a JSON Schema, so the answer
must come back in exactly this shape: customer, items [{item, amount}], likha_hua_total.
Then Python (not the model) adds the items and compares with the total written on the parchi.
Needs munim/.env with your own GOOGLE_API_KEY. Use a parchi with fake items only.
"""
import base64
import json
import mimetypes
import os
import sys
import time

from dotenv import load_dotenv
from pydantic import BaseModel, Field

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "munim", ".env"))

# Same models as demo.py. If one model's daily free limit is over, the next one is used.
# Start on another model with: GEMINI_MODELS=gemini-3.5-flash-lite python parchi_json.py samples/parchi1.jpg
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
if os.environ.get("GEMINI_MODELS"):
    MODELS = [m.strip() for m in os.environ["GEMINI_MODELS"].split(",") if m.strip()]
MODEL = MODELS[0]  # the model in use; changes only when a daily limit is over
PROMPT = (
    "This is a photo of a handwritten bill (parchi) from a small Indian kirana shop. "
    "Read every line: what was bought and the rupee amount of that line. "
    "Also read the customer name and the total written on the parchi, if any. "
    "Do not add anything up. If a value is not written, use an empty string or 0."
)


class Item(BaseModel):
    item: str = Field(description="What was bought, as written, for example 'aata 5 kg'.")
    amount: int = Field(description="Rupee amount of this line, a whole number.")


class Parchi(BaseModel):
    customer: str = Field(description="Customer name written on the parchi, or empty string.")
    items: list[Item] = Field(description="Every line of the parchi, top to bottom.")
    likha_hua_total: int = Field(description="Total written on the parchi, or 0 if none.")


def build_request(photo_bytes: bytes, mime: str) -> dict:
    return {
        "model": MODEL,
        "input": [
            {"type": "text", "text": PROMPT},
            {"type": "image", "data": base64.b64encode(photo_bytes).decode("utf-8"), "mime_type": mime},
        ],
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": Parchi.model_json_schema(),
        },
    }


def api_error(e):
    """(HTTP status, the error dict from the response body) of a Gemini API error; (None, {}) otherwise."""
    code = getattr(e, "status_code", None) or getattr(e, "code", None)
    body = getattr(e, "body", None) or getattr(e, "details", None)
    if isinstance(body, list) and body:
        body = body[0]
    err = body.get("error", body) if isinstance(body, dict) else {}
    return (code if isinstance(code, int) else None), err


def quota(err):
    """For a 429: ("day" or "minute", the server's retryDelay in seconds or None). Same rule as demo.py."""
    ids, delay = [], None
    for d in err.get("details") or []:
        ids += [v.get("quotaId") or "" for v in d.get("violations") or []]
        try:
            delay = float(str(d["retryDelay"]).rstrip("s")) if d.get("retryDelay") else delay
        except ValueError:
            pass
    text = (" ".join(ids) if any(ids) else str(err.get("message") or "")).lower()
    return ("day" if "perday" in text or "per day" in text or "daily" in text else "minute"), delay


def read_parchi(client, photo_path: str) -> Parchi:
    """One request. Per-minute limit (429): wait and try again, 3 times at most.
    Daily limit (429) or model not found (404): move to the next model in MODELS and say so in one line."""
    global MODEL
    with open(photo_path, "rb") as f:
        data = f.read()
    mime = mimetypes.guess_type(photo_path)[0] or "image/jpeg"
    waits = 0
    while True:
        try:
            interaction = client.interactions.create(**build_request(data, mime))
            return Parchi.model_validate_json(interaction.output_text)
        except Exception as e:
            code, err = api_error(e)
            msg = str(err.get("message") or "").lower()
            if code == 429:
                kind, delay = quota(err)
                if kind == "minute" and waits < 3:
                    waits += 1
                    wait = int(min(delay + 2, 70)) if delay is not None else 30
                    print("  (free tier: 5 requests/min, %d s ruk raha hoon)" % wait, flush=True)
                    time.sleep(wait)
                    continue
                why = "ki daily free limit khatam" if kind == "day" else "ki per-minute limit nahi khuli"
            elif code == 404 or ("model" in msg and ("not found" in msg or "not supported" in msg)):
                why = "nahi mila (not found)"
            else:
                raise
            if MODEL not in MODELS or MODEL == MODELS[-1]:
                raise  # no model left: the short error message at the bottom
            old, MODEL = MODEL, MODELS[MODELS.index(MODEL) + 1]
            waits = 0
            print("  (%s %s, ab %s)" % (old, why, MODEL), flush=True)


def main(photo_path: str, client=None):
    if client is None:
        from google import genai

        client = genai.Client()  # reads GOOGLE_API_KEY from the environment
    parchi = read_parchi(client, photo_path)
    print("gemini (structured output):")
    print(json.dumps(parchi.model_dump(), ensure_ascii=False, indent=2))
    total = sum(i.amount for i in parchi.items)
    print("python total: %d" % total)
    if parchi.likha_hua_total:
        same = "match" if parchi.likha_hua_total == total else "DOES NOT MATCH"
        print("written on parchi: %d -> %s" % (parchi.likha_hua_total, same))
    print("model used: %s" % MODEL)
    return parchi, total


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python parchi_json.py <parchi photo .jpg/.png>")
    try:
        main(sys.argv[1])
    except Exception as e:
        if not type(e).__module__.startswith("google.genai"):
            raise
        # Two short lines instead of a long traceback (429 = free limit reached, 503 = Gemini is busy).
        code, err = api_error(e)
        text = str(err.get("message") or getattr(e, "message", None) or e).strip().split("\n")[0][:150]
        print("\nGemini API error %s: %s\nWait a minute and run again: python parchi_json.py %s" % (
            code if code is not None else "", text, sys.argv[1]))
        raise SystemExit(1)
