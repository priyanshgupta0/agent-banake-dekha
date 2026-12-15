"""Munim: an udhaar khata (credit ledger) agent for a small shop.
Episode 5 of "Gemini se Agent Banake Dekha": YAAD.

Built with Agent Development Kit (ADK) for Python and the Gemini API; runs locally with
`adk web` (Episode 4: from a phone on home Wi-Fi). New in this episode: yaad_dilao writes a polite
WhatsApp reminder with the exact amount from the khata and a click-to-chat link
(https://wa.me/?text=...). The link has no phone number: WhatsApp asks whom to send it to,
and the shopkeeper still presses send. The agent is tested with `adk eval` (munim/*.evalset.json).
Every rupee is added or subtracted here, in Python and SQLite, never by the model.
Toy version: one SQLite file, one shop, no login. Do not put real customer data here.
"""
import os
import re
import sqlite3
from urllib.parse import quote

from google.adk.agents.llm_agent import Agent
from google.adk.tools.tool_context import ToolContext

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khata.db")
MAX_AMOUNT = 100000
MAX_ITEMS = 30
YES = {"haan", "han", "ha", "haa", "yes", "ok", "okay", "theek", "thik", "sahi", "likh", "likho", "kar"}
NO = {"nahi", "nahin", "na", "no", "mat", "galat", "ruko"}
SHOP = "Apni Dukaan"  # the shop name in the reminder; change it to your (fake) shop name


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


def parchi_jodo(
    customer: str, items: list[str], amounts: list[int], likha_hua_total: int, tool_context: ToolContext
) -> dict:
    """Adds up the lines of a handwritten parchi (bill) photo. Does NOT save anything.

    Use this when the shopkeeper sends a photo of a parchi. Read every line of the photo,
    top to bottom. Do not add the amounts yourself.

    Args:
        customer: The customer's name, from the shopkeeper's message or the parchi.
        items: What was bought on each line, as written, for example ["aata 5 kg", "chini 1 kg"].
        amounts: The rupee amount of each line, in the same order as items, for example [210, 45].
        likha_hua_total: The total written on the parchi, or 0 if no total is written.

    Returns:
        The lines, the total added by Python, and whether it matches the written total.
        The shopkeeper must confirm before parchi_save is called.
    """
    name = _clean(customer)
    if not name:
        return {"status": "error", "message": "customer name is missing; ask the shopkeeper"}
    if not items or len(items) > MAX_ITEMS:
        return {"status": "error", "message": "a parchi needs 1 to %d lines" % MAX_ITEMS}
    if len(items) != len(amounts):
        return {"status": "error", "message": "%d items but %d amounts; read the parchi again" % (len(items), len(amounts))}
    for item, amount in zip(items, amounts):
        if amount <= 0 or amount > MAX_AMOUNT:
            return {"status": "error", "message": "line '%s' has a wrong amount %d" % (item, amount)}
    total = sum(amounts)
    lines = [{"item": i, "amount": a} for i, a in zip(items, amounts)]
    pending = {"customer": name, "items": lines, "total": total}
    tool_context.state["parchi_pending"] = pending
    result = {"status": "needs_confirmation", **pending}
    if likha_hua_total:
        result["likha_hua_total"] = likha_hua_total
        result["total_matches_parchi"] = likha_hua_total == total
    return result


def parchi_save(tool_context: ToolContext) -> dict:
    """Saves the parchi that parchi_jodo prepared, as udhaar entries for that customer.

    Call this only after the shopkeeper has clearly said yes ("haan", "theek hai", "likh do")
    to the items and total you showed. It takes no arguments: it saves exactly what
    parchi_jodo kept, so nothing can change between the check and the save.

    Returns:
        The saved total and the customer's new total due.
    """
    pending = tool_context.state.get("parchi_pending")
    if not pending:
        return {"status": "error", "message": "no parchi is waiting; send the photo first"}
    msg = tool_context.user_content
    said = " ".join(p.text or "" for p in (msg.parts or [])) if msg else ""
    words = set(re.findall(r"[a-z]+", said.lower()))
    if not words & YES or words & NO:
        return {"status": "needs_confirmation", "message": "the shopkeeper has not said yes yet"}
    name = pending["customer"]
    con = _db()
    with con:
        con.executemany(
            "INSERT INTO khata (customer, kind, amount, item) VALUES (?, 'udhaar', ?, ?)",
            [(name, i["amount"], "parchi: " + i["item"]) for i in pending["items"]],
        )
    total = _due(con, name)
    con.close()
    tool_context.state["parchi_pending"] = None
    tool_context.state["aakhri_customer"] = name
    return {"status": "success", "customer": name, "saved": pending["total"], "total_due": total}


def yaad_dilao(customer: str, tool_context: ToolContext) -> dict:
    """Writes a polite WhatsApp reminder for a customer's udhaar, with a click-to-chat link.

    Use this when the shopkeeper asks to remind a customer, for example "Ramesh ko yaad dila do".
    The amount in the message comes from the khata, not from the model. Nothing is sent:
    the shopkeeper opens the link, picks the contact in WhatsApp and presses send.

    Args:
        customer: The customer's name, for example "Ramesh".

    Returns:
        The reminder text, the WhatsApp link and the amount due.
    """
    name = _clean(customer)
    con = _db()
    due = _due(con, name)
    con.close()
    tool_context.state["aakhri_customer"] = name
    if due <= 0:
        return {"status": "error", "customer": name, "message": "%s owes nothing, no reminder needed" % name}
    text = (
        "Namaste %s ji, %s ke khate mein aapke Rs %d baaki hain. "
        "Jab suvidha ho, de dijiyega. Dhanyavaad!" % (name, SHOP, due)
    )
    return {
        "status": "success",
        "customer": name,
        "total_due": due,
        "message": text,
        "whatsapp_link": "https://wa.me/?text=" + quote(text),
    }


# Safeguard: the model once wrote "[WhatsApp Link]({whatsapp_link})" instead of the real link.
# The real link from yaad_dilao is kept per turn (not in state). Whatever the model wrote
# (raw URL, placeholder, any markdown link, nothing), the reply ends up with exactly one
# line "[WhatsApp pe bhejo](<real link>)" where the first link was, or at the end.
_LINKS = {}
_LABEL = "WhatsApp pe bhejo"
_ANY_LINK = re.compile(
    r"\[[^\]\n]*\]\([^)\n]*\)"  # any markdown link: in a reminder reply it can only be this one
    r"|\{\s*whatsapp_link\s*\}"  # the placeholder the model once wrote
    r"|<?https?://(?:api\.)?wa\.me/[^\s>]*>?"  # raw WhatsApp URL
)


def _keep_link(tool, args, tool_context, tool_response):
    if tool.name == "yaad_dilao" and isinstance(tool_response, dict) and tool_response.get("whatsapp_link"):
        _LINKS[tool_context.invocation_id] = tool_response["whatsapp_link"]
    return None


def _fix_link(callback_context, llm_response):
    link = _LINKS.get(callback_context.invocation_id)
    content = llm_response.content
    if not link or not content or not content.parts or any(p.function_call for p in content.parts):
        return None
    texts = [p for p in content.parts if p.text and not p.thought]
    if not texts:
        return None
    old = "".join(p.text for p in texts)
    line = "[%s](%s)" % (_LABEL, link)
    found = []
    new = _ANY_LINK.sub(lambda m: "" if found else (found.append(1) or "\n\n" + line + "\n\n"), old)
    if not found and not llm_response.partial:
        new = new.rstrip() + "\n\n" + line
    new = re.sub(r"\n[ \t]*(?:\n[ \t]*)+", "\n\n", re.sub(r"[ \t]+\n", "\n", new)).strip()
    if new == old:
        return None
    texts[0].text = new
    drop = {id(p) for p in texts[1:]}
    content.parts = [p for p in content.parts if id(p) not in drop]
    return llm_response


root_agent = Agent(
    model=(os.environ.get("GEMINI_MODELS") or "gemini-3.5-flash-lite").split(",")[0].strip(),
    name="munim",
    description="Udhaar khata agent for a small shop.",
    instruction=(
        "You are Munim, the udhaar khata helper of a small kirana shop in India. "
        "The shopkeeper writes in Hinglish (Hindi in Roman script mixed with English). "
        "When a customer takes goods on credit, call udhaar_likho. "
        "When a customer pays money back, call jama_karo. "
        "When asked how much one person owes, call baaki_batao. "
        "When asked who owes the most, or the total of all udhaar, call sabka_baaki. "
        "When the shopkeeper sends a photo of a parchi, read every line and call parchi_jodo. "
        "Then show the lines you read and the total the tool returned, and ask: "
        "'<customer> ke khate mein likh doon?'. If total_matches_parchi is false, say so clearly. "
        "Call parchi_save only after the shopkeeper says yes. If a line is unclear, ask instead of guessing. "
        "When asked to remind a customer about their udhaar, call yaad_dilao, then show the message "
        "exactly as returned. On the next line, on its own, write a markdown link with the text "
        "'WhatsApp pe bhejo' and, as its target, the full link from the tool result (it starts with "
        "https://wa.me/), copied exactly, like [WhatsApp pe bhejo](https://wa.me/?text=...). "
        "Never show the raw URL anywhere else and never write a placeholder. "
        "Say that the shopkeeper must press send. "
        "The customer talked about last is: {aakhri_customer?}. "
        "If the shopkeeper says 'usne', 'uska' or 'unka', it means that customer. "
        "Never guess a name or an amount: if either is missing, ask one short question. "
        "Never add, subtract or total money yourself: only repeat the numbers the tools return. "
        "If a tool returns an error, explain it in one short line and ask what to do. "
        "Reply in short, simple Hinglish, one or two lines, with the rupee amount."
    ),
    tools=[udhaar_likho, jama_karo, baaki_batao, sabka_baaki, parchi_jodo, parchi_save, yaad_dilao],
    after_tool_callback=_keep_link,
    after_model_callback=_fix_link,
)
