# Ep 5: Yaad

Munim ko naya tool milta hai: `yaad_dilao` (reminder). Aap bolo "Ramesh ko yaad dila do". Kitna baaki hai, yeh khate
se aata hai (sample khate mein Ramesh pe Rs 150 baaki: 250 udhaar, 100 jama). Reminder ka message aur ek
`https://wa.me/?text=...` link Python banata hai. Link mein koi phone number nahi hota: WhatsApp khulta hai, contact aap
chunte ho, aur send bhi aap khud dabate ho. Munim ke jawab mein yeh ek chhote link ki tarah dikhta hai:
"WhatsApp pe bhejo".

Saath mein testing: `adk eval` se 5 sawaal. Har sawaal pe check hota hai ki Munim ne sahi tool sahi values ke saath
chalaya (ya jahan amount nahi bola, wahan koi tool nahi chalaya). Free tier ke liye 3 hisson mein,
`--parallelism 1` ke saath. Mere run mein 5 mein se 5 pass hue.

Amount khate se. Message Python se. Send aap se.

## Chalane ke liye

Python 3.13 chahiye (eval ke liye yahi use kiya). Is folder (`ep5-yaad`) ke andar:

```
python3.13 -m venv .venv
source .venv/bin/activate
pip install "google-adk[eval]==2.16.0"
adk --version
```

Aisa dikhna chahiye: `adk, version 2.16.0`. (`[eval]` se `adk eval` ke liye extra packages aate hain.)

```
cp munim/.env.example munim/.env
```

`munim/.env` mein apni Gemini API key daalo ([Google AI Studio](https://aistudio.google.com/apikey), free tier chalega).
Key ko kabhi git, screenshot ya chat mein mat daalo.

Pehle bina key ke check karo:

```
python check.py
```

Yeh sample khata bharta hai, `yaad_dilao` ko seedha chalata hai (amount 150, link mein number nahi, link wapas wahi
message banta hai) aur eval file check karta hai. Aakhri line `6/6 checks ok` aani chahiye. Koi Gemini call nahi hoti.

## Run

Model chuno (har naye terminal mein; `demo.py` pehla model ki daily limit khatam hone pe agla le leta hai):

```
export GEMINI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite
```

Poora demo (sample khata + "Ramesh ko yaad dila do" + bina amount wala ek message), output `terminal.txt` mein bhi:

```
python demo.py
```

Sirf sample khata dobara bharna ho (adk web aur adk eval se pehle):

```
python demo.py --seed-only
```

Browser mein:

```
adk web --port 8000
```

phir http://127.0.0.1:8000 kholo, `munim` chuno aur likho "Ramesh ko yaad dila do". Jawab mein message aur
"WhatsApp pe bhejo" link aayega. Link dabao, contact chuno, message padho, phir send karo.

## Test: adk eval

`munim/munim.evalset.json` mein 5 sawaal hain, har ek ke saath woh tool call jo hona chahiye:

| Eval | Message | Hona chahiye |
|------|---------|--------------|
| `baaki_ramesh` | Ramesh ka kitna baaki? | `baaki_batao(customer="Ramesh")` |
| `jama_suresh` | Suresh ne 100 diye | `jama_karo(customer="Suresh", amount=100)` |
| `yaad_meena` | Meena ko yaad dila do | `yaad_dilao(customer="Meena")` |
| `no_amount_no_tool` | Suresh ne doodh liya | koi tool nahi (amount nahi bola, Munim poochega) |
| `sabse_zyada` | Sabse zyada kiska baaki hai? | `sabka_baaki()` |

`munim/test_config.json` kehta hai: tool calls bilkul match hone chahiye (`tool_trajectory_avg_score: 1.0`).

Pehle sample khata bharo, phir teen hisse, har hisse ke beech 60 second ruko (free tier ki per-minute limit):

```
python demo.py --seed-only
```

```
adk eval munim munim/munim.evalset.json:baaki_ramesh,jama_suresh --config_file_path=munim/test_config.json --parallelism 1 2>/dev/null
```

```
adk eval munim munim/munim.evalset.json:yaad_meena,no_amount_no_tool --config_file_path=munim/test_config.json --parallelism 1 2>/dev/null
```

```
adk eval munim munim/munim.evalset.json:sabse_zyada --config_file_path=munim/test_config.json --parallelism 1 2>/dev/null
```

`2>/dev/null` ADK ki lambi log lines chhupata hai, par "Eval module is not installed" wala error bhi chhupa deta hai.
Agar kuch bhi print na ho to check karo:

```
pip show pandas tabulate
```

Na mile to `pip install "google-adk[eval]==2.16.0"` dobara chalao (quotes ke saath).

`jama_suresh` khate mein sach mein 100 jama karta hai. Dobara chalana ho to pehle `python demo.py --seed-only`.

## Files

- `munim/agent.py`: agent aur saat tools (Ep 3 ke chhe, plus `yaad_dilao`), aur ek callback jo jawab mein link ko
  hamesha asli "WhatsApp pe bhejo" link banata hai
- `demo.py`: sample khata bharta hai, do message bhejta hai, tool calls aur link dikhata hai; `--seed-only` sirf khata
  bharta hai
- `check.py`: bina key ke reminder tool aur eval file check karta hai
- `munim/munim.evalset.json`: 5 eval sawaal
- `munim/test_config.json`: eval ka pass/fail rule
- `munim/.env.example`: key ka khaali namoona

## Yeh kya nahi karta

- **Link mein phone number nahi hai.** Munim kisi ko kuch nahi bhejta. Link sirf message bhar ke WhatsApp kholta hai;
  contact aap chunte ho, send aap dabate ho.
- **Nakli naam.** Sample khata (Ramesh, Suresh, Meena...) nakli hai. Asli customer ka naam, number ya hisaab mat daalo,
  free tier pe to bilkul nahi.
- **Model galat ho sakta hai**, isliye amount model se nahi aata: `yaad_dilao` khate se Python/SQLite mein jod ke
  amount nikalta hai aur message bhi Python banata hai. Model ne link galat likha to bhi callback asli link lagata hai.
  Phir bhi send karne se pehle message padh lo.
- **5 mein se 5 pass ka matlab "har baar sahi" nahi.** Eval 5 sawaal check karta hai, ek run mein. Doosra model, doosra
  din ya alag shabd ho to nateeja badal sakta hai.
- Toy version: ek SQLite file, ek dukaan, koi login nahi. `adk web` ko phone se kholna ho to Ep 4 ki safety baatein
  yahan bhi lagu hain ([ep4-phone](../ep4-phone/)).
