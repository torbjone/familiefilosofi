#!/usr/bin/env python3
"""Lager nye spørsmålsfiler i sporsmal/ med Mistral, i samme stil som
"family-questions"-skillen: norske spørsmål for barn 8-12 innen filosofi,
naturvitenskap, etikk, logikk og gåter.

Bruk:
    MISTRAL_API_KEY=... python3 skript/lag_sporsmal.py --antall 20
    MISTRAL_API_KEY=... python3 skript/lag_sporsmal.py --fyll-opp   # til målet (200)

--fyll-opp gjør ingenting hvis den skjulte lista allerede har nok spørsmål.
Tilbakemeldinger (tommel opp/ned) leses fra tilbakemelding.md i rotmappen,
hvis filen finnes.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import date

ROT = pathlib.Path(__file__).resolve().parent.parent
SPORSMAL = ROT / "sporsmal"
TILBAKEMELDING = ROT / "tilbakemelding.md"
SVAR_FIL = ROT / "svar.json"  # lastes ned fra webhotellet av fyll-sporsmal.yml

API_URL = "https://api.mistral.ai/v1/chat/completions"
MODELL = os.environ.get("MISTRAL_MODELL", "mistral-large-latest")

MAL_ANTALL = int(os.environ.get("SPORSMAL_MAL", "200"))
MAKS_PER_KJOR = 60

GYLDIG_KATEGORI = {"filosofi", "naturvitenskap", "etikk", "logikk", "gate"}

SYSTEMPROMPT = """\
Du lager spørsmål for en familienettside, på samme måte som skillen
"family-questions": tankevekkende spørsmål og gåter for barn i alderen 8-12,
som en forelder bruker sammen med barna sine.

Regler:
- Skriv på norsk bokmål, enkelt og barnevennlig, uten faguttrykk.
- Kun spørsmålene – aldri svar, hint eller forklaringer.
- Hver kategori skal være godt representert: filosofi, naturvitenskap, etikk,
  logikk og gate (gåter med et bestemt svar).
- Korte spørsmål, én til tre setninger hver.
- Konkrete og lekne: bruk situasjoner, dyr, hverdagslige ting og "hva om".
- Vanskelighetsgrad som passer for 8-12 år.
- Unngå mørke, skumle eller voksne temaer.
- Ikke gjenta spørsmål som allerede er laget.
- Inkluder et kort «svar» (én setning) for kategoriene logikk, gate og
  naturvitenskap, der spørsmålet har et tydelig svar. For filosofi og etikk
  skal det ikke være noe svar – de er til diskusjon.

Svar KUN med gyldig JSON på dette formatet, uten kodeblokk rundt:
{
  "sporsmal": [
    {"kategori": "filosofi", "tekst": "Hva ville du gjort hvis ...?"},
    {"kategori": "gate", "tekst": "Hva kan løpe uten bein?", "svar": "Vann, for eksempel en elv."}
  ]
}
"""


def tekst_fra_innhold(innhold) -> str:
    if isinstance(innhold, str):
        return innhold.strip()
    if isinstance(innhold, list):
        biter = []
        for bit in innhold:
            if isinstance(bit, str):
                biter.append(bit)
            elif isinstance(bit, dict):
                biter.append(str(bit.get("text") or bit.get("content") or ""))
        return "".join(biter).strip()
    if isinstance(innhold, dict):
        return str(innhold.get("text") or innhold.get("content") or "").strip()
    return str(innhold or "").strip()


def kall_mistral(systemprompt: str, bruker: str) -> dict:
    nokkel = os.environ.get("MISTRAL_API_KEY")
    if not nokkel:
        raise SystemExit("Mangler MISTRAL_API_KEY")

    kropp = json.dumps(
        {
            "model": MODELL,
            "temperature": 0.8,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": systemprompt},
                {"role": "user", "content": bruker},
            ],
        }
    ).encode("utf-8")

    forespor = urllib.request.Request(
        API_URL,
        data=kropp,
        headers={
            "Authorization": f"Bearer {nokkel}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(forespor, timeout=300) as svar:
            data = json.loads(svar.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Mistral svarte {e.code}: {e.read().decode('utf-8', 'replace')}")

    innhold = tekst_fra_innhold(data["choices"][0]["message"]["content"])
    innhold = re.sub(r"^```(?:json)?|```$", "", innhold, flags=re.MULTILINE).strip()
    return json.loads(innhold)


def les_eksisterende() -> list[str]:
    tekster = []
    if not SPORSMAL.is_dir():
        return tekster
    for fil in sorted(SPORSMAL.glob("*.md")):
        tekst = fil.read_text(encoding="utf-8")
        deler = tekst.split("---", 2)
        if len(deler) >= 3 and deler[2].strip():
            tekster.append(" ".join(deler[2].split()))
    return tekster


def les_tilbakemelding() -> str:
    if not TILBAKEMELDING.is_file():
        return ""
    return TILBAKEMELDING.read_text(encoding="utf-8").strip()


def les_tekst_per_slug() -> dict[str, str]:
    ut: dict[str, str] = {}
    if not SPORSMAL.is_dir():
        return ut
    for fil in sorted(SPORSMAL.glob("*.md")):
        deler = fil.read_text(encoding="utf-8").split("---", 2)
        if len(deler) >= 3 and deler[2].strip():
            ut[fil.stem] = " ".join(deler[2].split())
    return ut


def les_tilbakemelding_fra_svar() -> str:
    """Gjør svar.json (felles telleverk fra nettsiden) om til tilbakemeldingstekst."""
    if not SVAR_FIL.is_file():
        return ""
    try:
        data = json.loads(SVAR_FIL.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return ""
    if not isinstance(data, dict):
        return ""
    tekster = les_tekst_per_slug()
    opp: list[str] = []
    ned: list[str] = []
    for slug, rad in data.items():
        if slug not in tekster or not isinstance(rad, dict):
            continue
        enheter = rad.get("enheter", {})
        o = sum(1 for s in enheter.values() if isinstance(s, dict) and s.get("tommel") == "opp")
        n = sum(1 for s in enheter.values() if isinstance(s, dict) and s.get("tommel") == "ned")
        if o > n:
            opp.append(f"- {tekster[slug]} (👍 {o})")
        elif n > o:
            ned.append(f"- {tekster[slug]} (👎 {n})")
    if not opp and not ned:
        return ""
    deler = ["Automatisk fra telleverket på vness.no/filosofi:", ""]
    deler += ["## Tommer opp (lag gjerne flere lignende)", ""]
    deler += opp or ["- (ingen ennå)"]
    deler += ["", "## Tommer ned (unngå lignende)", ""]
    deler += ned or ["- (ingen ennå)"]
    return "\n".join(deler)


def neste_nummer(kategori: str) -> int:
    hoyeste = 0
    if SPORSMAL.is_dir():
        for fil in SPORSMAL.glob(f"{kategori}-*.md"):
            tall = re.search(r"-(\d+)\.md$", fil.name)
            if tall:
                hoyeste = max(hoyeste, int(tall.group(1)))
    return hoyeste + 1


def skriv_sporsmal(kategori: str, tekst: str, svar: str = "") -> pathlib.Path:
    SPORSMAL.mkdir(parents=True, exist_ok=True)
    n = neste_nummer(kategori)
    while True:
        mal = SPORSMAL / f"{kategori}-{n:02d}.md"
        if not mal.exists():
            break
        n += 1
    innhold = (
        "---\n"
        f"kategori: {kategori}\n"
        f"opprettet: {date.today().isoformat()}\n"
    )
    if svar:
        innhold += f"svar: {svar}\n"
    innhold += "---\n\n" + f"{tekst}\n"
    mal.write_text(innhold, encoding="utf-8")
    return mal


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--antall", type=int, default=0, help="antall nye spørsmål")
    p.add_argument("--fyll-opp", action="store_true", help=f"fyll opp til {MAL_ANTALL} spørsmål")
    args = p.parse_args()

    eksisterende = les_eksisterende()
    antall = args.antall
    if args.fyll_opp:
        antall = max(0, MAL_ANTALL - len(eksisterende))
        if antall == 0:
            print(f"Lista har allerede {len(eksisterende)} spørsmål – målet er nådd.")
            return 0
        antall = min(antall, MAKS_PER_KJOR)
        print(f"Fyller på med {antall} nye spørsmål ({len(eksisterende)} -> mål {MAL_ANTALL})...")
    if antall <= 0:
        p.error("oppgi --antall eller --fyll-opp")

    bruker = f"Lag {antall} nye spørsmål, jevnt fordelt på kategoriene filosofi, naturvitenskap, etikk, logikk og gate."
    bruker += "\n\nIkke gjenta noen av disse spørsmålene som allerede finnes:\n"
    bruker += "\n".join(f"- {t}" for t in eksisterende[-200:])
    tilbakemelding = (les_tilbakemelding() + "\n" + les_tilbakemelding_fra_svar()).strip()
    if tilbakemelding:
        bruker += (
            "\n\nTilbakemelding fra familien på tidligere spørsmål "
            "(bruk den når du lager nye):\n" + tilbakemelding
        )

    svar = kall_mistral(SYSTEMPROMPT, bruker)
    nye = svar.get("sporsmal") or []
    if not nye:
        print("Mistral svarte uten spørsmål.", file=sys.stderr)
        return 1

    skrevet = 0
    for item in nye:
        kategori = str(item.get("kategori", "")).lower()
        tekst = " ".join(str(item.get("tekst", "")).split())
        svar = " ".join(str(item.get("svar", "")).split())
        if kategori not in GYLDIG_KATEGORI or not tekst:
            continue
        if any(tekst.lower() == e.lower() for e in eksisterende):
            continue
        mal = skriv_sporsmal(kategori, tekst, svar)
        eksisterende.append(tekst)
        skrevet += 1
        print(f"Skrev {mal.relative_to(ROT)}")

    print(f"{skrevet} nye spørsmål lagt til. Totalt nå: {len(eksisterende)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
