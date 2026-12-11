# Ep 2: Hisaab

Munim ko do naye tool mile: `jama_karo` (koi paise wapas de to khate se ghatao) aur `sabka_baaki` (sabka baaki, sabse
zyada upar). "Ramesh ne 100 diye" likho, Gemini function chunta hai, Python ghata ke batata hai kitna baaki. Agent
session state mein aakhri customer yaad rakhta hai.

Saath mein ek chhota test: wahi 12 rakam Gemini ko bina tool ke 5 baar jodne do, aur Python ke total se milao.
Mere run mein Gemini 5/5 sahi tha. Phir bhi paisa code hi jodta hai, taaki har rupaya check ho sake.

Gemini chunta hai. Hisaab code karta hai.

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

Pehle bina key ke hisaab check karo:

```
python check.py
```

Phir poora run (3 message + 5 baar wala test):

```
python demo.py
```

Browser mein:

```
python demo.py --seed-only
adk web --port 8000
```

phir http://127.0.0.1:8000 kholo aur `munim` chuno.

## Free tier ki limit

Free tier pe 5 request per minute aur har model ki roz ki limit hoti hai. `demo.py` khud dheere chalta hai (beech mein
rukta hai) aur ek model ki roz ki limit khatam ho to agla model le leta hai. Model khud chunna ho to:

```
GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite python demo.py
```

## Files

- `munim/agent.py`: agent aur chaar tools (Ep 1 ke do, plus `jama_karo` aur `sabka_baaki`)
- `demo.py`: sample khata bharta hai, teen message bhejta hai, phir 5 baar wala test chalata hai
- `check.py`: bina key ke Python ka hisaab check karta hai
- `munim/.env.example`: key ka khaali namoona

Toy version: nakli naam, ek SQLite file, koi login nahi.
