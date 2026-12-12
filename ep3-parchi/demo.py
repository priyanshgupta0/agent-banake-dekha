"""demo.py: Agent Banake Dekha 3/5 (PARCHI). One command, from this folder:

    python demo.py samples/parchi1.jpg

Starts from an empty khata, sends the parchi photo to Munim (ADK + Gemini API) with one line of text,
then answers "haan", then asks for the total. Prints every tool call, tool result and reply,
and writes terminal.txt. Needs munim/.env with your own GOOGLE_API_KEY from Google AI Studio.
Use a parchi you wrote yourself with fake items. Toy version: fake names only.
"""
import asyncio
import datetime
import json
import logging
import mimetypes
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

import httpx  # noqa: E402

from munim.agent import DB, MODELS, root_agent  # noqa: E402

# MODELS (the model chain) lives in munim/agent.py, so demo.py and `adk web` use the same model.
# Start on another model with: export GEMINI_MODELS=gemini-3.1-flash-lite
PER_MINUTE = 20  # Flash free tier allows more per minute; stay under it: at most 20 model requests in any 60 s
RETRIES = 2  # at most 2 visible retries per model, then the next model in MODELS, then a clear exit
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
    """Gemini that handles errors itself, always with a printed line (never a silent wait):
    per-minute limit (429), busy (5xx) or no answer in 60 s: wait, say so, try again (RETRIES times at most).
    Daily limit, model not found, or retries used up: move to the next model in MODELS.
    No model left: one clear line and exit. Caught before any part of the answer is yielded."""

    async def generate_content_async(self, llm_request, stream=False):
        tries = 0
        while True:
            llm_request.model = self.model  # the same request (contents, tools) goes to the model in use
            if llm_request.config:  # 60 s per request, so a slow model can never hang silently
                llm_request.config.http_options = types.HttpOptions(timeout=60_000)
            started = False
            wait = 10
            try:
                async for response in super().generate_content_async(llm_request, stream):
                    started = True
                    yield response
                return
            except (errors.APIError, httpx.TimeoutException) as e:
                if started:
                    raise
                code = getattr(e, "code", None)
                msg = (getattr(e, "message", None) or "").lower()
                if code == 429:
                    kind, delay = quota(e)
                    why = "ki daily free limit khatam" if kind == "day" else "ki per-minute limit nahi khuli"
                    wait = min(delay + 2, 65) if delay is not None else 30
                    retry = kind == "minute"
                elif code == 404 or getattr(e, "status", None) == "NOT_FOUND" or (
                        "model" in msg and ("not found" in msg or "not supported" in msg)):
                    why, retry = "nahi mila (not found)", False
                elif isinstance(e, httpx.TimeoutException) or (isinstance(code, int) and code >= 500):
                    why, retry = "busy / jawab nahi aaya (%s)" % (code or "timeout"), True
                else:
                    raise
            if retry and tries < RETRIES:
                tries += 1
                print("  (%s %s, %d s ruk raha hoon, phir try %d/%d)" % (self.model, why, wait, tries, RETRIES),
                      flush=True)
                await asyncio.sleep(wait)
                print("  (dobara try kar raha hoon: %s ...)" % self.model, flush=True)
                continue
            if self.model not in MODELS or self.model == MODELS[-1]:
                raise SystemExit("\n(%s %s, aur koi model nahi bacha. 1 minute ruko, phir: python demo.py %s)" % (
                    self.model, why, sys.argv[-1]))
            old, self.model = self.model, MODELS[MODELS.index(self.model) + 1]
            SENT.clear()  # the new model has its own per-minute limit
            tries = 0
            print("  (%s %s, ab %s)" % (old, why, self.model), flush=True)


# attempts=1: no quiet retries inside the SDK; FallbackGemini retries visibly instead.
root_agent.model = FallbackGemini(model=MODELS[0], retry_options=types.HttpRetryOptions(attempts=1))

FIRST = "Ramesh ki parchi hai, khate mein likh do"
TURNS = ["haan", "Ramesh ka kitna baaki?"]
OUT = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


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
        print("  (free tier: %d requests/min, %d s ruk raha hoon)" % (PER_MINUTE, wait), flush=True)
        await asyncio.sleep(wait)


async def ask(runner, session_id, parts, cost=2):
    # cost = model requests this turn will make: 2 with a tool call (call + answer), 1 without
    await pace(cost)
    msg = types.Content(role="user", parts=parts)
    used = 0
    async for ev in runner.run_async(user_id="dukaan", session_id=session_id, new_message=msg):
        if ev.content and ev.author != "user" and not ev.get_function_responses():
            used += 1  # one model response = one model request
        for call in ev.get_function_calls():
            say("  tool call:   %s(%s)" % (call.name, json.dumps(call.args, ensure_ascii=False)))
        for res in ev.get_function_responses():
            say("  tool result: %s" % json.dumps(res.response, ensure_ascii=False))
        if ev.is_final_response() and ev.content and ev.content.parts:
            reply = "".join(p.text or "" for p in ev.content.parts).strip()
            if reply:
                say("  munim:       " + reply)
    SENT.extend([time.monotonic()] * max(cost, used))


async def main(photo):
    with open(photo, "rb") as f:
        data = f.read()
    mime = mimetypes.guess_type(photo)[0] or "image/jpeg"
    if os.path.exists(DB):
        os.remove(DB)
    say("$ python demo.py " + os.path.relpath(photo, HERE))
    say("munim · ADK %s · model %s · python %s · %s" % (
        google.adk.__version__, root_agent.model.model, platform.python_version(), datetime.date.today().isoformat()))
    say("khata: empty · photo: %s (%s, %d KB)" % (os.path.basename(photo), mime, len(data) // 1024))
    runner = InMemoryRunner(agent=root_agent, app_name="munim")
    session = await runner.session_service.create_session(app_name="munim", user_id="dukaan")
    say()
    say("> [photo] " + FIRST)
    await ask(runner, session.id, [types.Part(text=FIRST), types.Part.from_bytes(data=data, mime_type=mime)])
    for text in TURNS:
        say()
        say("> " + text)
        await ask(runner, session.id, [types.Part(text=text)])
    say()
    say("model used: %s" % root_agent.model.model)
    with open(os.path.join(HERE, "terminal.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python demo.py <parchi photo .jpg/.png>")
    from google.genai import errors

    try:
        asyncio.run(main(sys.argv[1]))
    except errors.APIError as e:
        # Two short lines instead of a long traceback (429 = free limit reached, 503 = Gemini is busy).
        print("\nGemini API error %s: %s\nWait a minute and run again: python demo.py %s" % (
            e.code, (e.message or "").strip().split("\n")[0][:150], sys.argv[1]))
        raise SystemExit(1)
