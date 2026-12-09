# Ep 1: Munim

Ek chhota udhaar (shop credit) agent. Aap likhte ho "Ramesh ne 250 ka aata liya udhaar pe", Gemini samajhta hai ki
kaunsa function chalana hai, aur Python function SQLite khate mein likhta hai. "Ramesh ka kitna baaki?" poochho to
doosra function jod ke batata hai. Rakam na bolo to agent poochta hai, khud se nahi bharta.

Gemini sirf chunta hai. Likhna aur jodna code karta hai.

## Chalane ke liye

Python 3.11 ya naya chahiye.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r munim/requirements.txt
cp munim/.env.example munim/.env
```

`munim/.env` mein apni Gemini API key daalo ([Google AI Studio](https://aistudio.google.com/apikey), free tier chalega).
Key ko kabhi git, screenshot ya chat mein mat daalo.

Browser mein:

```
adk web --port 8000
```

phir http://127.0.0.1:8000 kholo aur `munim` chuno.

Ya ek command mein teen message:

```
python demo.py
```

Gemini kabhi kabhi "503 high demand" bolta hai; `demo.py` khud dobara try karta hai.

## Files

- `munim/agent.py`: agent aur do tools (`udhaar_likho`, `baaki_batao`)
- `demo.py`: teen message bhejta hai aur har tool call print karta hai
- `munim/.env.example`: key ka khaali namoona

Toy version: nakli naam, ek SQLite file, koi login nahi.
