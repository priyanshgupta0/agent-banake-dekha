"""check.py: checks Munim's maths without Gemini and without an API key.

    python check.py

Calls the Python tools directly on a fresh sample khata and checks every total.
It deletes and refills munim/khata.db (the same sample data as demo.py).
"""
from demo import SEED, seed
from munim.agent import baaki_batao, jama_karo, sabka_baaki, udhaar_likho


class FakeContext:
    """Stands in for ADK's ToolContext: the tools only use .state here."""

    def __init__(self):
        self.state = {}


def main():
    seed()
    ctx = FakeContext()
    checks = []

    def check(name, cond):
        checks.append((name, bool(cond)))
        print("%-55s %s" % (name, "ok" if cond else "FAIL"))

    check("Ramesh starts at 250", baaki_batao("Ramesh", ctx)["total_due"] == 250)
    r = jama_karo("Ramesh", 100, ctx)
    check("Ramesh pays 100 -> 150 due", r["status"] == "success" and r["total_due"] == 150)
    check("state remembers the last customer", ctx.state.get("aakhri_customer") == "Ramesh")
    r = jama_karo("suresh ", 500, ctx)
    check("Suresh pays 500 but owes 167 -> refused", r["status"] == "error" and r["total_due"] == 167)
    check("refused payment saved nothing", baaki_batao("Suresh", ctx)["total_due"] == 167)
    check("amount 0 refused", jama_karo("Raju", 0, ctx)["status"] == "error")
    check("amount over 100000 refused", udhaar_likho("Raju", 100001, "", ctx)["status"] == "error")
    r = sabka_baaki()
    dues = [c["total_due"] for c in r["customers"]]
    check("sabka_baaki sorted, highest first", dues == sorted(dues, reverse=True))
    check("Pooja owes the most (451)", r["customers"][0] == {"customer": "Pooja", "total_due": 451})
    check("grand total = 12 entries - 100 paid = 1908", r["grand_total"] == sum(a for _, a, _ in SEED) - 100 == 1908)
    r = udhaar_likho("ramesh", 40, "chini", ctx)
    check("names are cleaned (ramesh -> Ramesh), 150 + 40 = 190", r["customer"] == "Ramesh" and r["total_due"] == 190)

    seed()  # leave the sample khata as demo.py expects it
    failed = [n for n, ok in checks if not ok]
    print("\n%d/%d checks ok" % (len(checks) - len(failed), len(checks)))
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
