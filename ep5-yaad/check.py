"""check.py: checks the reminder tool without Gemini and without an API key.

    python check.py

Fills the sample khata, calls yaad_dilao directly and checks the amount and the WhatsApp link.
Also checks that the eval set file is valid for ADK. Leaves the sample khata in munim/khata.db.
"""
import json
import os
from urllib.parse import parse_qs, urlparse

from google.adk.evaluation.eval_set import EvalSet

from demo import seed
from munim.agent import yaad_dilao


class FakeContext:
    def __init__(self):
        self.state = {}


def main():
    seed()
    ctx = FakeContext()
    checks = []

    def check(name, cond):
        checks.append(bool(cond))
        print("%-58s %s" % (name, "ok" if cond else "FAIL"))

    r = yaad_dilao("ramesh", ctx)
    check("Ramesh owes 250 - 100 = 150", r["total_due"] == 150)
    check("message has the amount from the khata", "Rs 150" in r["message"])
    link = urlparse(r["whatsapp_link"])
    check("link is https://wa.me/?text=... (no phone number)", link.netloc == "wa.me" and link.path == "/")
    check("link text decodes back to the message", parse_qs(link.query)["text"][0] == r["message"])
    check("someone who owes nothing gets no reminder", yaad_dilao("Nobody", ctx)["status"] == "error")
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "munim", "munim.evalset.json")) as f:
        es = EvalSet.model_validate(json.load(f))
    check("munim.evalset.json is a valid ADK EvalSet with 5 cases", len(es.eval_cases) == 5)
    print("\nexample link:", r["whatsapp_link"])
    print("\n%d/%d checks ok" % (sum(checks), len(checks)))
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
