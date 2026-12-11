"""Munim: an udhaar khata (credit ledger) agent for a small shop.
Episode 2 of "Gemini se Agent Banake Dekha": HISAAB.

Built with Agent Development Kit (ADK) for Python and the Gemini API.
Rule of this episode: Gemini only chooses the tool and fills the arguments.
Every rupee is added or subtracted here, in Python and SQLite, never by the model.
Toy version: one SQLite file, one shop, no login. Do not put real customer data here.
"""
import os
import sqlite3

from google.adk.agents.llm_agent import Agent
from google.adk.tools.tool_context import ToolContext

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khata.db")
MAX_AMOUNT = 100000


def _db():
    con = sqlite3.connect(DB)
    con.execute(
        "CREATE TABLE IF NOT EXISTS khata ("
        " id INTEGER PRIMARY KEY,"
        " customer TEXT NOT NULL,"
        " kind TEXT NOT NULL CHECK (kind IN ('udhaar', 'jama')),"
        " amount INTEGER NOT NULL,"
        " item TEXT,"
        " created_at TEXT DEFAULT (datetime('now', 'localtime')))"
    )
    return con


def _clean(name: str) -> str:
    return " ".join(name.split()).title()


def _due(con, name: str) -> int:
    """Udhaar minus jama for one customer, added up by SQLite."""
    return con.execute(
        "SELECT COALESCE(SUM(CASE kind WHEN 'udhaar' THEN amount ELSE -amount END), 0)"
        " FROM khata WHERE customer = ?",
        (name,),
    ).fetchone()[0]


def _bad_amount(amount: int):
    if amount <= 0 or amount > MAX_AMOUNT:
        return {"status": "error", "message": "amount must be between 1 and %d rupees" % MAX_AMOUNT}
    return None


def udhaar_likho(customer: str, amount: int, item: str, tool_context: ToolContext) -> dict:
    """Writes a new credit (udhaar) entry in the shop's khata.

    Use this only when the shopkeeper clearly says a customer took goods on credit
    and clearly says the amount in rupees.

    Args:
        customer: The customer's name, for example "Ramesh".
        amount: The amount in whole rupees, for example 250.
        item: What was bought, for example "aata". Use "" if not said.

    Returns:
        The saved entry and the customer's new total due.
    """
    name = _clean(customer)
    if not name:
        return {"status": "error", "message": "customer name is empty"}
    bad = _bad_amount(amount)
    if bad:
        return bad
    con = _db()
    with con:
        con.execute(
            "INSERT INTO khata (customer, kind, amount, item) VALUES (?, 'udhaar', ?, ?)", (name, amount, item)
        )
    total = _due(con, name)
    con.close()
    tool_context.state["aakhri_customer"] = name
    return {"status": "success", "customer": name, "added": amount, "item": item, "total_due": total}


def jama_karo(customer: str, amount: int, tool_context: ToolContext) -> dict:
    """Records money the customer paid back (jama) against their udhaar.

    Use this when the shopkeeper says a customer paid, gave or returned money,
    for example "Ramesh ne 100 diye".

    Args:
        customer: The customer's name, for example "Ramesh".
        amount: The amount paid, in whole rupees, for example 100.

    Returns:
        The payment and the customer's new total due. If the payment is more than
        what the customer owes, nothing is saved and an error explains why.
    """
    name = _clean(customer)
    bad = _bad_amount(amount)
    if bad:
        return bad
    con = _db()
    due = _due(con, name)
    if amount > due:
        con.close()
        return {
            "status": "error",
            "customer": name,
            "message": "payment %d is more than the total due %d; nothing was saved" % (amount, due),
            "total_due": due,
        }
    with con:
        con.execute("INSERT INTO khata (customer, kind, amount, item) VALUES (?, 'jama', ?, '')", (name, amount))
    total = _due(con, name)
    con.close()
    tool_context.state["aakhri_customer"] = name
    return {"status": "success", "customer": name, "paid": amount, "total_due": total}


def baaki_batao(customer: str, tool_context: ToolContext) -> dict:
    """Tells how much one customer owes in total, with their entries.

    Args:
        customer: The customer's name, for example "Ramesh".

    Returns:
        The total due and the list of entries for that customer.
    """
    name = _clean(customer)
    con = _db()
    rows = con.execute(
        "SELECT kind, amount, item, created_at FROM khata WHERE customer = ? ORDER BY id", (name,)
    ).fetchall()
    total = _due(con, name)
    con.close()
    tool_context.state["aakhri_customer"] = name
    entries = [{"kind": k, "amount": a, "item": i, "date": d} for k, a, i, d in rows]
    return {"status": "success", "customer": name, "total_due": total, "entries": entries}


def sabka_baaki() -> dict:
    """Lists every customer who still owes money, highest due first, with the grand total.

    Use this for questions like "sabse zyada kiska baaki hai?" or "kul kitna udhaar hai?".

    Returns:
        A list of customers with their total due, sorted from highest to lowest,
        and the grand total of all dues.
    """
    con = _db()
    rows = con.execute(
        "SELECT customer, SUM(CASE kind WHEN 'udhaar' THEN amount ELSE -amount END) AS due"
        " FROM khata GROUP BY customer HAVING due > 0 ORDER BY due DESC, customer"
    ).fetchall()
    con.close()
    return {
        "status": "success",
        "customers": [{"customer": c, "total_due": d} for c, d in rows],
        "grand_total": sum(d for _, d in rows),
    }


root_agent = Agent(
    model=(os.environ.get("GEMINI_MODELS") or "gemini-4-hydrogen").split(",")[0].strip(),
    name="munim",
    description="Udhaar khata agent for a small shop.",
    instruction=(
        "You are Munim, the udhaar khata helper of a small kirana shop in India. "
        "The shopkeeper writes in Hinglish (Hindi in Roman script mixed with English). "
        "When a customer takes goods on credit, call udhaar_likho. "
        "When a customer pays money back, call jama_karo. "
        "When asked how much one person owes, call baaki_batao. "
        "When asked who owes the most, or the total of all udhaar, call sabka_baaki. "
        "The customer talked about last is: {aakhri_customer?}. "
        "If the shopkeeper says 'usne', 'uska' or 'unka', it means that customer. "
        "Never guess a name or an amount: if either is missing, ask one short question. "
        "Never add, subtract or total money yourself: only repeat the numbers the tools return. "
        "If a tool returns an error, explain it in one short line and ask what to do. "
        "Reply in short, simple Hinglish, one or two lines, with the rupee amount."
    ),
    tools=[udhaar_likho, jama_karo, baaki_batao, sabka_baaki],
)
