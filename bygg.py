#!/usr/bin/env python3
"""Bygger nettsiden: leser sporsmal/ og lager docs/data/sporsmal.json.

Plukker også ut dagens 20 spørsmål (fast utvalg per dato, slik at alle
i familien ser de samme spørsmålene hver dag).

Kjor:  python3 bygg.py
"""

from __future__ import annotations

import json
import os
import pathlib
import random
import sys
from datetime import date

ROT = pathlib.Path(__file__).resolve().parent
SPORSMAL = ROT / "sporsmal"
UT = ROT / "docs" / "data" / "sporsmal.json"
UT_JS = ROT / "docs" / "data" / "sporsmal.js"
SVAR_FIL = ROT / "svar.json"  # lastes ned fra webhotellet av workflowene

# Et spørsmål regnes som globalt ferdig når minst så mange enheter har
# krysset det av (svar.json fra nettsiden).
FERDIG_TERSKEL = int(os.environ.get("SPORSMAL_FERDIG_TERSKEL", "1"))

MAL_ANTALL = 200   # hvor mange spørsmål den skjulte lista bør inneholde
DAGENS_ANTALL = 20  # hvor mange som er synlige på siden hver dag

GYLDIG_KATEGORI = {"filosofi", "naturvitenskap", "etikk", "logikk", "gate"}

KATEGORINAVN = {
    "filosofi": "Filosofi",
    "naturvitenskap": "Naturvitenskap",
    "etikk": "Etikk",
    "logikk": "Logikk",
    "gate": "Gåte",
}


def les_frontmatter(tekst: str, filnavn: str) -> tuple[dict, str]:
    if not tekst.startswith("---"):
        raise ValueError(f"{filnavn}: mangler frontmatter (filen må starte med ---)")
    deler = tekst.split("---", 2)
    if len(deler) < 3:
        raise ValueError(f"{filnavn}: frontmatter er ikke avsluttet med ---")
    felt: dict = {}
    for linje in deler[1].strip().splitlines():
        linje = linje.strip()
        if not linje or linje.startswith("#"):
            continue
        if ":" not in linje:
            raise ValueError(f"{filnavn}: skjønner ikke linjen «{linje}»")
        nokkel, verdi = linje.split(":", 1)
        felt[nokkel.strip()] = verdi.strip().strip("\"'")
    return felt, deler[2].strip()


def dagens_utvalg(slugs: list[str], dag: date) -> list[str]:
    """Fast, tilfeldig utvalg per dato: samme 20 spørsmål hele dagen for alle."""
    rnd = random.Random(dag.strftime("%Y%m%d"))
    utvalg = slugs[:]
    rnd.shuffle(utvalg)
    return utvalg[: min(DAGENS_ANTALL, len(utvalg))]


def ferdige_slugs() -> set[str]:
    """Spørsmål krysset av på minst FERDIG_TERSKEL enheter, hvis svar.json finnes."""
    if not SVAR_FIL.is_file():
        return set()
    try:
        data = json.loads(SVAR_FIL.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return set()
    if not isinstance(data, dict):
        return set()
    ut = set()
    for slug, rad in data.items():
        if not isinstance(rad, dict):
            continue
        enheter = rad.get("enheter", {})
        ferdig = sum(1 for s in enheter.values() if isinstance(s, dict) and s.get("ferdig"))
        if ferdig >= FERDIG_TERSKEL:
            ut.add(slug)
    return ut


def main() -> int:
    if not SPORSMAL.is_dir():
        print(f"Finner ikke mappen {SPORSMAL}", file=sys.stderr)
        return 1

    sporsmal = []
    feil: list[str] = []
    for fil in sorted(SPORSMAL.glob("*.md")):
        try:
            felt, tekst = les_frontmatter(fil.read_text(encoding="utf-8"), fil.name)
        except ValueError as e:
            feil.append(str(e))
            continue

        if not tekst:
            feil.append(f"{fil.name}: mangler spørsmålstekst")
            continue

        kategori = (felt.get("kategori") or "").lower()
        if kategori not in GYLDIG_KATEGORI:
            feil.append(
                f"{fil.name}: ukjent kategori «{kategori}» "
                f"(gyldige: {', '.join(sorted(GYLDIG_KATEGORI))})"
            )
            continue

        sporsmal.append(
            {
                "slug": fil.stem,
                "kategori": kategori,
                "opprettet": felt.get("opprettet", ""),
                "tekst": " ".join(tekst.split()),
                "svar": " ".join(felt.get("svar", "").split()),
            }
        )

    if feil:
        print("Fant feil i spørsmålsfilene:", file=sys.stderr)
        for f in feil:
            print("  - " + f, file=sys.stderr)
        return 1

    if len(sporsmal) < MAL_ANTALL:
        print(
            f"Advarsel: bare {len(sporsmal)} spørsmål i den skjulte lista, "
            f"målet er {MAL_ANTALL}. Kjør: python3 skript/lag_sporsmal.py --fyll-opp",
            file=sys.stderr,
        )

    i_dag = date.today()
    ferdig = ferdige_slugs()
    slugs = [s["slug"] for s in sporsmal]
    aktive = [s for s in slugs if s not in ferdig] or slugs
    data = {
        "dato": i_dag.isoformat(),
        "dagens": dagens_utvalg(aktive, i_dag),
        "sporsmal": sporsmal,
    }

    UT.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=1)
    UT.write_text(payload + "\n", encoding="utf-8")
    # Samme data som vanlig skriptfil, slik at index.html også virker rett fra
    # disk (file://), der nettleseren blokkerer fetch.
    UT_JS.write_text("window.SPORSMAL_DATA = " + payload + ";\n", encoding="utf-8")
    print(
        f"Skrev {len(sporsmal)} spørsmål ({len(data['dagens'])} synlige i dag) "
        f"til {UT.relative_to(ROT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
