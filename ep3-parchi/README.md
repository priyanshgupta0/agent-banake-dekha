# Ep 3: Parchi

Dukaandaar parchi (kirana ka haath se likha bill) ki photo bhejta hai. Munim ke andar Gemini photo padhta hai (image
understanding, Google ADK agent ke andar) aur har line ek fixed JSON shape mein Python tool `parchi_jodo` ko deta hai:
items ki list, amounts ki list, aur parchi pe likha total. Total Python jodta hai aur likhe hue total se milata hai.
Abhi kuch save nahi hota. Munim padhi hui lines aur total dikhata hai aur poochta hai "khate mein likh doon?".
Aap "haan" bolo tabhi `parchi_save` likhta hai; "nahi" ya koi aur baat ho to kuch save nahi hota.

Saath mein `parchi_json.py`: bina agent ke wahi kaam structured output se. Gemini ko JSON Schema diya jaata hai, jawab
usi shape mein aata hai (customer, items, likha hua total), phir Python jod ke milata hai.

Gemini padhta hai. Hisaab code karta hai.

## Chalane ke liye

Python 3.11 ya naya chahiye.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r munim/requirements.txt
cp munim/.env.example munim/.env
```

(`munim/requirements.txt` mein sirf `google-adk==2.16.0` hai.)

`munim/.env` mein apni Gemini API key daalo ([Google AI Studio](https://aistudio.google.com/apikey), free tier chalega).
Key ko kabhi git, screenshot ya chat mein mat daalo.

Pehle bina key ke parchi wale tools check karo:

```
python check.py
```

Phir poora run (photo + "haan" + "Ramesh ka kitna baaki?"):

```
python demo.py samples/parchi1.jpg
```

Output `terminal.txt` mein bhi likha jaata hai. Structured output wala version:

```
python parchi_json.py samples/parchi1.jpg
```

Browser mein:

```
adk web --port 8000
```

phir http://127.0.0.1:8000 kholo, `munim` chuno, parchi ki photo attach karke likho "Ramesh ki parchi hai, khate mein
likh do".

## Sample parchi

`samples/parchi1.jpg` aur `samples/parchi2.jpg` computer se banayi hui sample parchiyan hain, naam nakli hain (Ramesh,
Suresh). parchi1 mein teen lines aur total 340 hai. parchi2 mein ek line kaati hui hai aur total 463 hai.

## Free tier ki limit

Free tier pe per minute aur har model ki roz ki limit hoti hai. `demo.py` ek minute mein 20 se zyada request nahi
bhejta, limit lage to rukta hai aur batata hai, aur ek model ki roz ki limit khatam ho to agla model le leta hai.
Default chain: pehle `gemini-3.5-flash-lite`, phir `gemini-3.1-flash-lite`. Model khud chunna ho to:

```
GEMINI_MODELS=gemini-3.1-flash-lite python demo.py samples/parchi1.jpg
```

Free tier pe kisi asli customer ka bill mat bhejo. Apni likhi hui, nakli items wali parchi use karo.

## Files

- `munim/agent.py`: agent aur chhe tools (Ep 2 ke chaar, plus `parchi_jodo` aur `parchi_save`)
- `demo.py`: khaali khate se shuru, photo bhejta hai, "haan" bolta hai, phir baaki poochta hai
- `parchi_json.py`: wahi parchi, bina agent ke, structured output (JSON Schema) se
- `check.py`: bina key ke parchi tools check karta hai (jodna, likhe total se milana, "haan" ke bina save nahi)
- `samples/`: do sample parchi photos
- `munim/.env.example`: key ka khaali namoona

## Seedhi baat

Toy version: nakli naam, ek SQLite file, koi login nahi. Haath ki likhawat galat bhi padhi ja sakti hai, isliye Munim
save karne se pehle dikhata hai ki usne kya padha, aur likha hua total Python ke total se na mile to tool yeh flag
karta hai. Munim ko bola gaya hai ki line saaf na ho to andaza na lagaye, pooche. Aakhri check aap karte ho.
