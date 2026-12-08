# Familiefilosofi

Liten, privat nettside med filosofiske, vitenskapelige og lekre spørsmål som
familien Vefferstad Ness kan diskutere sammen. Skal ligge på
<https://vness.no/filosofi>.

## Slik henger det sammen

```
sporsmal/                 <- én tekstfil per spørsmål (den skjulte lista, målet er 200)
bygg.py                   <- leser sporsmal/ og lager docs/data/sporsmal.json
tilbakemelding.md         <- tommel opp/ned fra siden (valgfri, brukes av roboten)
docs/                     <- selve nettsiden (dette lastes opp)
  index.html
  stil.css
  app.js
  data/sporsmal.json      <- generert, ikke rediger
  data/sporsmal.js        <- generert, ikke rediger
last-opp.sh               <- bygger og laster opp til webhotellet
.env.eksempel             <- mal for FTP-innstillingene
skript/lag_sporsmal.py    <- lager nye spørsmål med Mistral (samme stil som family-questions)
.github/workflows/        <- publiser ved godkjent PR + morgenjobb som fyller på spørsmål
```

## Slik fungerer siden

- Det ligger en **skjult liste med spørsmål** i `sporsmal/` (målet er 200 filer).
- Hver dag velger `bygg.py` ut **20 synlige spørsmål** (fast utvalg per dato,
  så alle i familien ser de samme samme dag). **Tilfeldig utvalg** henter 20
  andre fra lista.
- Man kan **krysse av** et spørsmål når man er ferdig med det, og gi **tommel
  opp** 👍 for spesielt bra spørsmål eller **tommel ned** 👎 for dårlige.
  Hver enhet har sin egen tilstand i nettleseren (localStorage), mens
  **telleverket (✅/👍/👎) er felles for alle** og lagres av `docs/svar.php`
  i `docs/svar.json` på webhotellet (krever PHP, som domene.no har).
- **Kopier tilbakemelding** lager en markdown-tekst med alle tommel opp/ned.
  Lim den inn i `tilbakemelding.md` i repoet – da bruker roboten den når nye
  spørsmål skal lages (unngå dårlige, lag flere gode).

## Legge til et spørsmål manuelt

Lag en ny fil i `sporsmal/`, f.eks. `sporsmal/filosofi-21.md`:

```
---
kategori: gate
opprettet: 2026-12-08
svar: Vann, for eksempel en elv.
---

Hva kan løpe, men har ikke noen bein?
```

`kategori` må være én av `filosofi`, `naturvitenskap`, `etikk`, `logikk`, `gate`.
`svar` er valgfri: når den finnes, kan man trykke på spørsmålet på siden for å
se svaret. Bruk den for spørsmål med et tydelig svar (særlig logikk og gåter,
men også naturfag). Filosofi- og etikkspørsmål skal ikke ha svar – de er til
diskusjon.
Deretter `python3 bygg.py` og `./last-opp.sh`. Slett filen for å fjerne spørsmålet.

## Nye spørsmål automatisk når lista går tom

To mekanismer:

1. **Hver morgen kl. 06 (norsk tid)** kjører `.github/workflows/fyll-sporsmal.yml`:
   den laster først ned `svar.json` (telleverket) fra webhotellet via FTP, sjekker
   hvor mange spørsmål som ligger i `sporsmal/`, og hvis det er færre enn 200 lager
   den nye med Mistral (`skript/lag_sporsmal.py --fyll-opp`), i samme stil som
   skillen `/family-questions`. **Tilbakemeldinger (👍/👎) fra telleverket** gjøres
   automatisk om til tekst som Mistral får beskjed om å ta hensyn til –
   «Kopier tilbakemelding»/`tilbakemelding.md` er bare et supplement nå.
   Deretter bygges siden, endringen committes og lastes opp til vness.no.
   Kan også startes manuelt under
   **Actions → Fyll på spørsmål hver morgen → Run workflow**.
2. Når `svar.json` finnes lokalt, hopper `bygg.py` over spørsmål som er krysset
   av på minst `SPORSMAL_FERDIG_TERSKEL` enheter (standard 2) i dagens utvalg.
   Både `publiser.yml` og `fyll-sporsmal.yml` laster ned filen før bygging.
3. `bygg.py` skriver en **advarsel** hver gang den skjulte lista har færre enn
   200 spørsmål, så det oppdages også ved vanlig bygging.

For å lage nye spørsmål manuelt:

```bash
export MISTRAL_API_KEY=...
python3 skript/lag_sporsmal.py --antall 20      # eller --fyll-opp til målet
python3 bygg.py
```

Les alltid gjennom nye spørsmål før de publiseres – språkmodeller kan bomme.

## Se siden lokalt

```bash
python3 bygg.py
python3 -m http.server -d docs 8000
```

Åpne så <http://localhost:8000>. Du kan også dobbeltklikke på
`docs/index.html`: spørsmålene følger med i `docs/data/sporsmal.js`, så siden
virker rett fra disk. Husk å kjøre `python3 bygg.py` etter endringer.

## Legge endringene ut på nett

Første gang:

1. Logg inn på domene.no → Mine sider → finn FTP-brukeren din.
2. `cp .env.eksempel .env` og fyll inn vert, brukernavn, passord og riktig mappe
   (`/www/filosofi`).
3. Installer lftp én gang: `sudo apt install lftp`.
4. `chmod +x last-opp.sh`

Deretter hver gang noe er endret:

```bash
./last-opp.sh
```

Scriptet bygger og speiler `docs/` opp til webhotellet (med `--delete`).
`.env` ligger i `.gitignore` og blir aldri lastet opp.

Har webhotellet SSH: `rsync -av --delete docs/ bruker@vness.no:/www/filosofi/`.

## GitHub

Koden ligger på <https://github.com/torbjone/familiefilosofi>.

```bash
python3 bygg.py
git add -A
git commit -m "Nytt spørsmål"
git push
```

Når en pull request godtas inn i `main`, starter
`.github/workflows/publiser.yml` automatisk: den bygger siden, committer
`docs/` hvis bygget ga endringer, speiler `docs/` opp til vness.no via FTP og
kommenterer i pull requesten.

### Engangsoppsett (secrets)

Under **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Verdi |
| --- | --- |
| `MISTRAL_API_KEY` | API-nøkkel fra <https://console.mistral.ai> |
| `FTP_VERT` | Samme som i `.env` |
| `FTP_BRUKER` | Samme som i `.env` |
| `FTP_PASSORD` | Samme som i `.env` |
| `FJERNMAPPE` | Valgfri. Standard er `/www/filosofi` |

Sjekk også at **Settings → Actions → General → Workflow permissions** står på
*Read and write permissions*.
