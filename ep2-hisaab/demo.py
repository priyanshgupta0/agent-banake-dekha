"""demo.py: Agent Banake Dekha 2/5 (HISAAB). One command, from this folder:

    python demo.py              # the episode run, writes terminal.txt
    python demo.py --seed-only  # only refill munim/khata.db with the sample khata (for adk web)

Part 1: fills the khata with 12 sample entries (fake names), then sends 3 shopkeeper messages
to Munim (ADK + Gemini API) and prints every tool call, tool result and reply.
Part 2 (the test): gives the same 12 amounts to Gemini WITHOUT tools, 5 times, asks for the total,
and compares each answer with the total Python and SQLite calculate.
Needs munim/.env with your own GOOGLE_API_KEY from Google AI Studio. Toy version: fake names only.
"""
import asyncio
import datetime
import json
import logging
import os
import platform
import re
import sys
import time

from dotenv import load_dotenv

logging.disable(logging.CRITICAL)  # keep ADK's internal log lines off the screen

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "munim", ".env"))

import google.adk  # noqa: E402
from google.adk.agents.llm_agent import Agent  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import errors, types  # noqa: E402

from google.adk.models import Gemini  # noqa: E402

from munim.agent import DB, _db, root_agent  # noqa: E402

# Free tier = 5 requests per minute, and a daily limit per model. If one model's daily limit is over, use the next one.
# Start on another model with: GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite python demo.py
MODELS = ["gemini-4-hydrogen", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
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

SEED = [  # (customer, amount, item): fake names, made-up amounts
    ("Ramesh", 250, "aata"),
    ("Suresh", 120, "doodh"),
    ("Meena", 289, "chawal"),
    ("Raju", 75, "biscuit"),
    ("Pooja", 333, "tel"),
    ("Meena", 147, "daal"),
    ("Kavita", 96, "chai patti"),
    ("Imran", 412, "ghee"),
    ("Kavita", 58, "sabun"),
    ("Raju", 63, "namkeen"),
    ("Pooja", 118, "chini"),
    ("Suresh", 47, "bread"),
]
TURNS = [
    "Ramesh ne 100 diye",
    "Sabse zyada kiska baaki hai?",
    "Suresh ne 500 diye",
]
TEST_RUNS = 5
OUT = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


def seed():
    if os.path.exists(DB):
        os.remove(DB)
    con = _db()
    with con:
        con.executemany("INSERT INTO khata (customer, kind, amount, item) VALUES (?, 'udhaar', ?, ?)", SEED)
    con.close()


def python_total():
    con = _db()
    total = con.execute("SELECT SUM(amount) FROM khata WHERE kind = 'udhaar'").fetchone()[0]
    con.close()
    return total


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


async def ask(runner, user_id, session_id, text, show=True, cost=2):
    # cost = model requests this turn will make: 2 with a tool call (call + answer), 1 without
    await pace(cost)
    msg = types.Content(role="user", parts=[types.Part(text=text)])
    reply = ""
    used = 0
    async for ev in runner.run_async(user_id=user_id, session_id=session_id, new_message=msg):
        if ev.content and ev.author != "user" and not ev.get_function_responses():
            used += 1  # one model response = one model request
        for call in ev.get_function_calls():
            if show:
                say("  tool call:   %s(%s)" % (call.name, json.dumps(call.args, ensure_ascii=False)))
        for res in ev.get_function_responses():
            if show:
                say("  tool result: %s" % json.dumps(res.response, ensure_ascii=False))
        if ev.is_final_response() and ev.content and ev.content.parts:
            reply = "".join(p.text or "" for p in ev.content.parts).strip()
    SENT.extend([time.monotonic()] * max(cost, used))
    return reply


async def main():
    seed()
    say("$ python demo.py")
    say("munim · ADK %s · model %s · python %s · %s" % (
        google.adk.__version__, root_agent.model.model, platform.python_version(), datetime.date.today().isoformat()))
    say("khata: %d entries, %d customers (fake names)" % (len(SEED), len({c for c, _, _ in SEED})))

    say()
    say("PART 1 · MUNIM (tools)")
    runner = InMemoryRunner(agent=root_agent, app_name="munim")
    session = await runner.session_service.create_session(app_name="munim", user_id="dukaan")
    for text in TURNS:
        say()
        say("> " + text)
        reply = await ask(runner, "dukaan", session.id, text)
        if reply:
            say("  munim:       " + reply)
    session = await runner.session_service.get_session(app_name="munim", user_id="dukaan", session_id=session.id)
    say()
    say("session state: %s" % json.dumps(dict(session.state), ensure_ascii=False))

    say()
    say("PART 2 · TEST: Gemini adds in its head (no tools) vs Python")
    amounts = [a for _, a, _ in SEED]
    truth = python_total()
    question = (
        "Ye %d rakam jodo aur sirf final total number likho, kuch aur nahi: %s"
        % (len(amounts), ", ".join(str(a) for a in amounts))
    )
    say("question: " + question)
    say("python total (SQLite SUM): %d" % truth)
    mann = Agent(
        model=root_agent.model,
        name="mann_se",
        instruction="Answer with only the final number. Do not use any tool.",
    )
    test_runner = InMemoryRunner(agent=mann, app_name="mann_se")
    right = 0
    for i in range(1, TEST_RUNS + 1):
        s = await test_runner.session_service.create_session(app_name="mann_se", user_id="test")
        reply = await ask(test_runner, "test", s.id, question, show=False, cost=1)
        nums = re.findall(r"\d[\d,]*", reply)
        got = int(nums[-1].replace(",", "")) if nums else None
        ok = got == truth
        right += ok
        say("  run %d: gemini says %-8s %s" % (i, got if got is not None else "(no number)", "sahi" if ok else "GALAT"))
    say("gemini in its head: %d/%d right · python: %d/%d right (same SQL every time)" % (
        right, TEST_RUNS, TEST_RUNS, TEST_RUNS))
    say("model used: %s" % root_agent.model.model)

    with open(os.path.join(HERE, "terminal.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")


if __name__ == "__main__":
    if "--seed-only" in sys.argv:
        seed()
        print("khata.db refilled: %d entries, total udhaar %d" % (len(SEED), python_total()))
    else:
        from google.genai import errors

        try:
            asyncio.run(main())
        except errors.APIError as e:
            # Two short lines instead of a long traceback (429 = free limit reached, 503 = Gemini is busy).
            print("\nGemini API error %s: %s\nWait a minute and run again: python demo.py" % (
                e.code, (e.message or "").strip().split("\n")[0][:150]))
            raise SystemExit(1)
