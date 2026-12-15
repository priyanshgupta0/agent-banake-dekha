# Ep 4: Phone

Teen episode tak Munim sirf Mac ki screen pe chala (`http://127.0.0.1:8000`). Dukaan pe Mac nahi hota, phone hota hai.
Is episode mein wahi Munim Mac pe chalta hai, aur use ghar ke Wi-Fi pe phone ke browser se kholte hain. Bina cloud,
bina billing, bina deploy.

Naya code kuch nahi hai. Yeh folder Ep 3 ([ep3-parchi](../ep3-parchi/)) ki copy hai, taaki akela chal sake: same code
as ep3, only the run command changes. Bas `adk web` ko `--host 0.0.0.0` diya jaata hai, taaki Wi-Fi pe doosra device
(aapka phone) usse khol sake.

Phone pe likha "Ramesh ne 250 ka aata liya", Mac pe wahi `udhaar_likho` function chala, aur khaali khate pe
`total_due: 250` aaya.

## Pehle yeh padho: koi login nahi hai

ADK ka `adk web` ek dev server hai. Usme koi login ya password nahi hota. `--host 0.0.0.0` dene pe ADK khud start pe
warning deta hai: jo bhi is address tak pahunch sakta hai, woh sessions padh, badal aur mita sakta hai. Matlab aapke
Wi-Fi pe jo bhi device hai, woh Munim khol sakta hai aur khate mein likh sakta hai, aapki Gemini key ke kharche pe.

Isliye:

1. **Sirf apne ghar ka Wi-Fi.** Office, cafe, hostel, hotel ya kisi bhi public/shared Wi-Fi pe kabhi mat chalao.
2. **Sirf nakli naam aur sample data.** Asli customer ka naam, number ya hisaab mat daalo.
3. **Kaam hote hi band karo:** terminal mein `Ctrl+C`. Mac band ya server band = Munim band.
4. **Router pe port forward mat karo**, aur ise internet pe mat kholo. Internet pe daalna (login, HTTPS ke saath) alag
   kahaani hai, yeh woh setup nahi hai.

## Chalane ke liye

Python 3.11 ya naya chahiye. Is folder (`ep4-phone`) ke andar:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r munim/requirements.txt
cp munim/.env.example munim/.env
```

(`munim/requirements.txt` mein sirf `google-adk==2.16.0` hai, Ep 3 jaisa.)

`munim/.env` mein apni Gemini API key daalo ([Google AI Studio](https://aistudio.google.com/apikey), free tier chalega).
Key ko kabhi git, screenshot ya chat mein mat daalo.

Pehle bina key ke tools check karo (Ep 3 wala check, koi Gemini call nahi):

```
python check.py
```

## Phone se chalao

1. Khaali khate se shuru karo (pehle ka toy data hat jaayega, taaki total 250 aaye):

   ```
   rm -f munim/khata.db
   ```

2. Model chuno aur server chalao, `--host 0.0.0.0` ke saath:

   ```
   export GEMINI_MODELS=gemini-3.5-flash-lite
   adk web --host 0.0.0.0 --port 8000
   ```

   Terminal mein ADK ki "no authentication" wali WARNING aur `Uvicorn running on http://0.0.0.0:8000` dikhega.
   Terminal chalta chhod do.

   `--host 0.0.0.0` zaroori hai. Iske bina ADK sirf `127.0.0.1` pe sunta hai aur phone se aayi request mana kar deta
   hai ("host not allowed").

3. Mac ka Wi-Fi IP nikalo (doosre terminal mein):

   ```
   ipconfig getifaddr en0
   ```

   Isse Mac ka local Wi-Fi IP aayega (char numbers, beech mein dot). Blank aaye to System Settings > Wi-Fi > Details mein dekho. Linux pe
   `hostname -I` chalega.

4. Phone ko **usi** ghar ke Wi-Fi pe rakho (mobile data nahi, guest network nahi). Phone ke browser mein kholo:

   ```
   http://<your-mac-ip>:8000
   ```

   `munim` chuno.

5. Likho:

   ```
   Ramesh ne 250 ka aata liya
   ```

   Munim `udhaar_likho(customer="Ramesh", amount=250, item="aata")` chalata hai. Function call wale event pe tap karo:
   khaali khate pe `total_due: 250` dikhega. Phir poocho "Ramesh ka kitna baaki?".

## Band kaise karein

Jis terminal mein `adk web` chal raha hai, wahan `Ctrl+C`. Phir phone pe page refresh karo: ab nahi khulna chahiye.
Kaam khatam hote hi yeh karo, server chalta mat chhodo.

## Phone pe nahi khul raha?

- **Same Wi-Fi?** Phone aur Mac dono ek hi Wi-Fi pe hon. Mobile data band karke dekho. Guest network aksar devices ko
  aapas mein baat nahi karne deta.
- **`--host 0.0.0.0` diya?** Bina iske sirf Mac pe khulega.
- **IP sahi?** `ipconfig getifaddr en0` dobara chalao; Wi-Fi badalne pe IP badal sakta hai.
- **macOS firewall:** pehli baar "accept incoming network connections" (Python ke liye) pooche to Allow karo. Pehle
  Deny kar diya ho to System Settings > Network > Firewall > Options mein Python ko allow karo.
- **VPN ya iCloud Private Relay:** phone ya Mac pe VPN on ho to band karke dekho. iPhone pe us Wi-Fi ke liye Private
  Relay / Limit IP Address Tracking bhi band karke dekho.
- **`http` likho, `https` nahi.** Yeh dev server HTTPS nahi deta. Browser khud `https://` lagaye to haath se
  `http://` likho.
- **Gemini ka error / limit:** free tier ki limit lagi ho to thodi der ruko, ya doosra model chuno:
  `export GEMINI_MODELS=gemini-3.1-flash-lite` aur server dobara chalao.

## Files

Sab Ep 3 jaisa, ek bhi line badli nahi:

- `munim/agent.py`: agent aur chhe tools (`udhaar_likho`, `jama_karo`, `baaki_batao`, `sabka_baaki`, `parchi_jodo`,
  `parchi_save`)
- `check.py`: bina key ke parchi tools check karta hai
- `demo.py`, `parchi_json.py`, `samples/`: Ep 3 ka terminal demo aur sample parchiyan (photo wala kaam phone se bhi
  chalta hai, details [ep3-parchi](../ep3-parchi/) mein)
- `munim/.env.example`: key ka khaali namoona

## Seedhi baat

Toy version: nakli naam, ek SQLite file, koi login nahi. Yeh sirf apne ghar ke Wi-Fi pe, apne phone se try karne ke
liye hai. Dukaan mein asli use ke liye login, HTTPS aur sahi hosting chahiye, jo is episode mein nahi hai.
