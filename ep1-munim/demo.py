"""demo.py: Agent Banake Dekha 1/5 (MUNIM). One command, from this folder:

    python demo.py

Sends 3 shopkeeper messages to the Munim agent (ADK + Gemini API) and prints every tool call, tool result and reply.
Writes terminal.txt (this console output). Needs munim/.env with your own GOOGLE_API_KEY from Google AI Studio.
Starts from an empty khata each time (deletes munim/khata.db). Toy version: fake names only.
"""
import asyncio
import datetime
import json
import logging
import os
import platform

from dotenv import load_dotenv

logging.disable(logging.CRITICAL)  # keep ADK's internal log lines off the screen

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, "munim", ".env"))

import google.adk  # noqa: E402
from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from google.adk.models import Gemini  # noqa: E402

from munim.agent import DB, root_agent  # noqa: E402

# Gemini sometimes answers "503 high demand". Retry each request quietly (up to 6 tries) instead of crashing.
MODEL = root_agent.model
root_agent.model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=6, initial_delay=2, max_delay=20))

TURNS = [
    "Ramesh ne 250 ka aata liya udhaar pe",
    "Ramesh ka kitna baaki?",
    "Suresh ne doodh liya",
]
OUT = []


def say(s=""):
    print(s, flush=True)
    OUT.append(s)


async def main():
    if os.path.exists(DB):
        os.remove(DB)
    say("$ python demo.py")
    say("munim · ADK %s · model %s · python %s · %s" % (
        google.adk.__version__, MODEL, platform.python_version(), datetime.date.today().isoformat()))
    runner = InMemoryRunner(agent=root_agent, app_name="munim")
    session = await runner.session_service.create_session(app_name="munim", user_id="dukaan")
    for text in TURNS:
        say()
        say("> " + text)
        msg = types.Content(role="user", parts=[types.Part(text=text)])
        async for ev in runner.run_async(user_id="dukaan", session_id=session.id, new_message=msg):
            for call in ev.get_function_calls():
                say("  tool call:   %s(%s)" % (call.name, json.dumps(call.args, ensure_ascii=False)))
            for res in ev.get_function_responses():
                say("  tool result: %s" % json.dumps(res.response, ensure_ascii=False))
            if ev.is_final_response() and ev.content and ev.content.parts:
                reply = "".join(p.text or "" for p in ev.content.parts).strip()
                if reply:
                    say("  munim:       " + reply)
    with open(os.path.join(HERE, "terminal.txt"), "w") as f:
        f.write("\n".join(OUT) + "\n")


if __name__ == "__main__":
    from google.genai import errors

    try:
        asyncio.run(main())
    except errors.APIError as e:
        # One clear line instead of a long traceback (for example 503 = Gemini is busy, 429 = free limit reached).
        print("\nGemini API error %s: %s\nWait a minute and run again: python demo.py" % (e.code, e.message))
        raise SystemExit(1)
