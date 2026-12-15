# REEDCOM claim hosting pack

Dono free hosting version ready hain. **Ek hi chalana** — aur jab
koi ek chalu ho jaye to fryday ko bol dena, wo apni taraf wala
auto-claim band kar degi. Warna do jagah se ek hi address pe claim
try hoga aur ek hamesha cooldown me waste jayega.

Sirf **public address** use hota hai. Private key / seed phrase
kahin mat daalna — na script me, na GitHub pe, na Render pe.

## Option A — GitHub Actions (recommended, bilkul free)

1. GitHub pe ek **naya public repo** banao (jaise `reedcom-claim`).
   Public repo me Actions minutes free hote hain.
2. Is pack ki saari files repo me upload karo — khaas karke
   `.github/workflows/reedcom-claim.yml` usi path pe honi chahiye.
3. Repo ke **Actions** tab me jao, workflow enable karo agar pooche.
4. Test ke liye **Run workflow** dabao (abhi cooldown hai, to
   "already claimed" aayega — matlab sab sahi chal raha hai).
5. Phir schedule khud chalega: **01:46, 07:46, 13:46, 19:46 IST**
   (cooldown khulne ke ~10 minute baad). GitHub kabhi-kabhi kuch
   minute late start karta hai, ye theek hai.
6. Har run ka `claim.log` Actions run ke Artifacts me milega.

Dhyaan: public repo me 60 din tak koi activity na ho to GitHub
scheduled workflow band kar deta hai — kabhi-kabhi ek manual run
kar dena ya repo me chhota commit kar dena.

## Option B — Render free Web Service

1. Is pack ko ek GitHub repo me daalo.
2. Render dashboard → **New → Blueprint** → wo repo select karo.
   `render.yaml` khud free Docker web service bana dega.
3. Deploy ke baad service ka URL milega.
4. **Keepalive zaroor lagana:** free service ~15 minute bina traffic
   ke so jata hai, aur sote hue claim nahi hoga. URL ko har ~10
   minute me ping karna hoga (jaise flix-osint ka keepalive chalta
   hai). Bina ping ke ye option reliable nahi hai.
5. 512 MB RAM me Chromium tight padta hai; kabhi claim fail ho to
   loop 30 minute me khud dobara try karta hai.

## Timing note

Aakhri claim 15 Dec 2026 subah ~07:36 IST hua tha, to agla window
**~13:36 IST** khulega. GitHub wala schedule 13:46 IST pe pehla
claim try karega — bilkul sahi time pe. Fryday wala purana schedule
12:07 pe try karke cooldown me jayega, phir 18:07 pe claim karega,
isliye hosting chalu karte hi fryday wala band karwana zaroori hai
taaki timing kharab na ho.

## Pool note

15 Dec subah faucet pool me sirf **~5,131 RDM** bache the — 50 RDM
per claim ke hisaab se kul ~102 claim aur. Pool khatm ho sakta hai,
isliye har window pe time se claim karna hi fayda hai. RDM abhi
early/unlisted test token hai, guaranteed value nahi hai.
