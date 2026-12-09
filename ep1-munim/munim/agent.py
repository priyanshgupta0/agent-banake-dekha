"""Munim: an udhaar khata (credit ledger) agent for a small shop.
Episode 1 of "Gemini se AI agent banake dekha".

Built with Agent Development Kit (ADK) for Python and the Gemini API.
Gemini reads the shopkeeper's Hinglish sentence and decides which tool to call.
The tools below are plain Python: they do the writing and the adding up, not the model.
Toy version: one SQLite file, one shop, no login. Do not put real customer data here.
"""
import os
import sqlite3

from google.adk.agents.llm_agent import Agent

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khata.db")


def _db():
    con = sqlite3.connect(DB)
    con.execute(
        "CREATE TABLE IF NOT EXISTS khata ("
        " id INTEGER PRIMARY KEY,"
        " customer TEXT NOT NULL,"
        " amount INTEGER NOT NULL,"
        " item TEXT,"
        " created_at TEXT DEFAULT (datetime('now', 'localtime')))"
    )
    return con


def _clean(name: str) -> str:
    return " ".join(name.split()).title()


def udhaar_likho(customer: str, amount: int, item: str = "") -> dict:
    """Writes a new credit (udhaar) entry in the shop's khata.

    Use this only when the shopkeeper clearly says a customer took goods on credit
    and clearly says the amount in rupees.

    Args:
        customer: The customer's name, for example "Ramesh".
        amount: The amount in whole rupees, for example 250.
        item: Optional. What was bought, for example "aata aur tel".

    Returns:
        The saved entry and the customer's new total.
    """
    name = _clean(customer)
    if not name:
        return {"status": "error", "message": "customer name is empty"}
    if amount <= 0 or amount > 100000:
        return {"status": "error", "message": "amount must be between 1 and 100000 rupees"}
    con = _db()
    with con:
        con.execute("INSERT INTO khata (customer, amount, item) VALUES (?, ?, ?)", (name, amount, item))
    total = con.execute("SELECT COALESCE(SUM(amount), 0) FROM khata WHERE customer = ?", (name,)).fetchone()[0]
    con.close()
    return {"status": "success", "customer": name, "added": amount, "item": item, "total_due": total}


def baaki_batao(customer: str) -> dict:
    """Tells how much a customer owes in total, with their entries.

    Args:
        customer: The customer's name, for example "Ramesh".

    Returns:
        The total due and the list of entries for that customer.
    """
    name = _clean(customer)
    con = _db()
    rows = con.execute(
        "SELECT amount, item, created_at FROM khata WHERE customer = ? ORDER BY id", (name,)
    ).fetchall()
    con.close()
    entries = [{"amount": a, "item": i, "date": d} for a, i, d in rows]
    return {"status": "success", "customer": name, "total_due": sum(a for a, _, _ in rows), "entries": entries}


root_agent = Agent(
    model="gemini-4-hydrogen",
    name="munim",
    description="Udhaar khata agent for a small shop.",
    instruction=(
        "You are Munim, the udhaar khata helper of a small kirana shop in India. "
        "The shopkeeper writes in Hinglish (Hindi in Roman script mixed with English). "
        "When a customer takes goods on credit, call udhaar_likho. "
        "When asked how much someone owes, call baaki_batao. "
        "Never guess a name or an amount: if either is missing, ask one short question. "
        "Never add up money yourself: always use the total_due the tool returns. "
        "Reply in short, simple Hinglish, one or two lines, with the rupee amount."
    ),
    tools=[udhaar_likho, baaki_batao],
)
