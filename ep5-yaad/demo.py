"""demo.py: Agent Banake Dekha 5/5 (YAAD). One command, from this folder:

    python demo.py              # the episode run, writes terminal.txt
    python demo.py --seed-only  # only refill munim/khata.db with the sample khata (for adk web and adk eval)

Fills the khata with the Ep 2 sample (fake names) plus Ramesh's payment of 100, then sends 2 messages to
Munim (ADK + Gemini API): a reminder request and a sentence without an amount. Prints every tool call,
tool result and reply, and the WhatsApp link. Needs munim/.env with your own GOOGLE_API_KEY.
Then run the test:  adk eval munim munim/munim.evalset.json --config_file_path=munim/test_config.json
"""
import asyncio
import datetime
import json
import logging
import os
import platform
import sys
import time

from dotenv import load_dotenv

logging.disable(logging.CRITICAL)  # keep ADK's internal log lines off the screen

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "munim", ".env"))

import google.adk  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import errors, types  # noqa: E402

from google.adk.models import Gemini  # noqa: E402

from munim.agent import DB, _db, root_agent  # noqa: E402

# Free tier = 5 requests per minute, and a daily limit per model. If one model's daily limit is over, use the next one.
# Start on another model with: GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite python demo.py
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
if os.environ.get("GEMINI_MODELS"):
    MODELS = [m.strip() for m in os.environ["GEMINI_MODELS"].split(",") if m.strip()]
PER_MINUTE = 4  # stay under the limit: at most 4 model requests in any 60 s
SENT = []  # time of each recent model request (stamped when its turn ends, so the count errs on the safe side)


def quota(e):
    """For a 429: ("day" or "minute", the server's retryDelay in seconds or None)."""
    err = e.details.get("error", e.details) if isinstance(e.details, dict) else {}
    ids, delay = [], None
    for d in err.get("details") or []:
        ids += [v.get("quotaId") or "" for v in d.get("violations") or []]
        try:
            delay = float(str(d["retryDelay"]).rstrip("s")) if d.get("retryDelay") else delay
        except ValueError:
            pass
    text = (" ".join(ids) if any(ids) else e.message or "").lower()
    return ("day" if "perday" in text or "per day" in text or "daily" in text else "minute"), delay


class FallbackGemini(Gemini):
    """Gemini that handles a 429 itself: on a per-minute limit it waits and tries again (3 times at most),
    on a daily limit (or a model that is not found) it moves to the next model in MODELS and stays there.
    Caught here, before ADK gets the response: a 429 or 404 comes before any part of the answer is yielded."""

    async def generate_content_async(self, llm_request, stream=False):
        waits = 0
        while True:
            llm_request.model = self.model  # the same request (contents, tools) goes to the model in use
            started = False
            try:
                async for response in super().generate_content_async(llm_request, stream):
                    started = True
                    yield response
                return
            except errors.ClientError as e:
                msg = (e.message or "").lower()
                if started:
                    raise
                if e.code == 429:
                    kind, delay = quota(e)
                    if kind == "minute" and waits < 3:
                        waits += 1
                        wait = min(delay + 2, 70) if delay is not None else 30
                        print("  (free tier: per-minute limit, %d s ruk raha hoon)" % wait, flush=True)
                        await asyncio.sleep(wait)
                        continue
                    why = "ki daily free limit khatam" if kind == "day" else "ki per-minute limit nahi khuli"
                elif e.code == 404 or e.status == "NOT_FOUND" or (
                        "model" in msg and ("not found" in msg or "not supported" in msg)):
                    why = "nahi mila (not found)"
                else:
                    raise
                if self.model not in MODELS or self.model == MODELS[-1]:
                    raise  # no model left: the short error message below
                old, self.model = self.model, MODELS[MODELS.index(self.model) + 1]
                SENT.clear()  # the new model has its own per-minute limit
                waits = 0
                print("  (%s %s, ab %s)" % (old, why, self.model), flush=True)


# 429 is not in this list (FallbackGemini handles it); 503 busy etc. are retried quietly, waiting 10, 20, 40, 60... s.
root_agent.model = FallbackGemini(model=MODELS[0], retry_options=types.HttpRetryOptions(
    attempts=8, initial_delay=10, max_delay=60, http_status_codes=[408, 500, 502, 503, 504]))

SEED = [  # same fake sample as Ep 2: (customer, kind, amount, item)
    ("Ramesh", "udhaar", 250, "aata"), ("Suresh", "udhaar", 120, "doodh"), ("Meena", "udhaar", 289, "chawal"),
    ("Raju", "udhaar", 75, "biscuit"), ("Pooja", "udhaar", 333, "tel"), ("Meena", "udhaar", 147, "daal"),
    ("Kavita", "udhaar", 96, "chai patti"), ("Imran", "udhaar", 412, "ghee"), ("Kavita", "udhaar", 58, "sabun"),
    ("Raju", "udhaar", 63, "namkeen"), ("Pooja", "udhaar", 118, "chini"), ("Suresh", "udhaar", 47, "bread"),
    ("Ramesh", "jama", 100, ""),
]
TURNS = ["Ramesh ko yaad dila do", "Suresh ne doodh liya"]
OUT = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def seed():
    if os.path.exists(DB):
        os.remove(DB)
    con = _db()
    with con:
        con.executemany("INSERT INTO khata (customer, kind, amount, item) VALUES (?, ?, ?, ?)", SEED)
    con.close()


async def pace(cost):
    """Waits (and says so) until `cost` more model requests fit in the last 60 s."""
    cost = min(cost, PER_MINUTE)
    while True:
        now = time.monotonic()
        SENT[:] = [t for t in SENT if now - t < 60]
        extra = len(SENT) + cost - PER_MINUTE
        if extra <= 0:
            return
        wait = int(SENT[extra - 1] + 60 - now) + 1
        print("  (free tier: 5 requests/min, %d s ruk raha hoon)" % wait, flush=True)
        await asyncio.sleep(wait)


async def main():
    seed()
    say("$ python demo.py")
    say("munim · ADK %s · model %s · python %s · %s" % (
        google.adk.__version__, root_agent.model.model, platform.python_version(), datetime.date.today().isoformat()))
    say("khata: Ep 2 sample + Ramesh paid 100 (fake names)")
    runner = InMemoryRunner(agent=root_agent, app_name="munim")
    session = await runner.session_service.create_session(app_name="munim", user_id="dukaan")
    for text in TURNS:
        say()
        say("> " + text)
        await pace(2)  # a turn with a tool call = 2 model requests (call + answer)
        msg = types.Content(role="user", parts=[types.Part(text=text)])
        used = 0
        async for ev in runner.run_async(user_id="dukaan", session_id=session.id, new_message=msg):
            if ev.content and ev.author != "user" and not ev.get_function_responses():
                used += 1  # one model response = one model request
            for call in ev.get_function_calls():
                say("  tool call:   %s(%s)" % (call.name, json.dumps(call.args, ensure_ascii=False)))
            for res in ev.get_function_responses():
                say("  tool result: %s" % json.dumps(res.response, ensure_ascii=False))
                if res.response.get("whatsapp_link"):
                    say("  link:        " + res.response["whatsapp_link"])
            if ev.is_final_response() and ev.content and ev.content.parts:
                reply = "".join(p.text or "" for p in ev.content.parts).strip()
                if reply:
                    say("  munim:       " + reply)
        SENT.extend([time.monotonic()] * max(2, used))
    say()
    say("model used: %s" % root_agent.model.model)
    with open(os.path.join(HERE, "terminal.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")
    seed()  # leave the sample khata ready for adk eval


if __name__ == "__main__":
    if "--seed-only" in sys.argv:
        seed()
        print("khata.db refilled with the sample khata (%d entries)" % len(SEED))
    else:
        from google.genai import errors

        try:
            asyncio.run(main())
        except errors.APIError as e:
            # Two short lines instead of a long traceback (429 = free limit reached, 503 = Gemini is busy).
            print("\nGemini API error %s: %s\nWait a minute and run again: python demo.py" % (
                e.code, (e.message or "").strip().split("\n")[0][:150]))
            raise SystemExit(1)
