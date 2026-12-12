"""check.py: checks the parchi tools without Gemini and without an API key.

    python check.py

Calls parchi_jodo and parchi_save directly, the way ADK would after Gemini reads a photo.
Deletes munim/khata.db at the start and at the end.
"""
import os

from google.genai import types

from munim.agent import DB, baaki_batao, parchi_jodo, parchi_save

ITEMS = ["aata 5 kg", "chini 1 kg", "tel 1 L"]
AMOUNTS = [210, 45, 85]


class FakeContext:
    """Stands in for ADK's ToolContext: the tools use .state and .user_content."""

    def __init__(self):
        self.state = {}
        self.user_content = None

    def says(self, text):
        self.user_content = types.Content(role="user", parts=[types.Part(text=text)])


def main():
    if os.path.exists(DB):
        os.remove(DB)
    ctx = FakeContext()
    checks = []

    def check(name, cond):
        checks.append(bool(cond))
        print("%-58s %s" % (name, "ok" if cond else "FAIL"))

    ctx.says("Ramesh ki parchi hai, khate mein likh do")
    r = parchi_jodo("Ramesh", ITEMS, AMOUNTS, 340, ctx)
    check("parchi total added by Python: 210 + 45 + 85 = 340", r["total"] == 340 and r["status"] == "needs_confirmation")
    check("written total 340 matches", r["total_matches_parchi"] is True)
    check("nothing saved before yes", baaki_batao("Ramesh", ctx)["total_due"] == 0)
    check("wrong written total is flagged", parchi_jodo("Ramesh", ITEMS, AMOUNTS, 350, ctx)["total_matches_parchi"] is False)
    check("line with amount 0 refused", parchi_jodo("Ramesh", ["x"], [0], 0, ctx)["status"] == "error")
    check("3 items but 2 amounts refused", parchi_jodo("Ramesh", ITEMS, [210, 45], 0, ctx)["status"] == "error")
    check("empty parchi refused", parchi_jodo("Ramesh", [], [], 0, ctx)["status"] == "error")
    parchi_jodo("Ramesh", ITEMS, AMOUNTS, 340, ctx)
    ctx.says("nahi, ruko")
    check("'nahi, ruko' does not save", parchi_save(ctx)["status"] == "needs_confirmation")
    ctx.says("Suresh ka kitna baaki?")
    check("an unrelated message does not save", parchi_save(ctx)["status"] == "needs_confirmation")
    ctx.says("haan")
    r = parchi_save(ctx)
    check("'haan' saves 340, Ramesh owes 340", r["status"] == "success" and r["total_due"] == 340)
    check("pending parchi cleared after save", ctx.state["parchi_pending"] is None)
    check("saving twice does nothing", parchi_save(ctx)["status"] == "error")
    check("3 lines saved as entries", len(baaki_batao("Ramesh", ctx)["entries"]) == 3)

    os.remove(DB)
    print("\n%d/%d checks ok" % (sum(checks), len(checks)))
    raise SystemExit(0 if all(checks) else 1)


if __name__ == "__main__":
    main()
