/* Filosofi – dagens spørsmål, avkryssing og tommel opp/ned. */

const ANTALL_SYNLIGE = 20;
const LAGRINGSNOKKEL = "filosofi.svar";
const ENHET_NOKKEL = "filosofi.enhet";

const KATEGORINAVN = {
  filosofi: "Filosofi",
  naturvitenskap: "Naturvitenskap",
  etikk: "Etikk",
  logikk: "Logikk",
  gate: "Gåte",
};

const el = (id) => document.getElementById(id);

let data = null;
let alle = [];
let utvalg = [];
let visFerdige = false;
let svar = lesSvar();
let teller = {};   // felles telleverk fra svar.php: {slug: {ferdig, opp, ned}}
let enhet = lesEnhet();

/* ---------- lagring ---------- */

function lesSvar() {
  try {
    const lagret = JSON.parse(localStorage.getItem(LAGRINGSNOKKEL));
    if (lagret && typeof lagret === "object" && !Array.isArray(lagret)) return lagret;
  } catch (e) {
    /* localStorage kan være utilgjengelig, f.eks. i privat modus. */
  }
  return {};
}

function lagreSvar() {
  try {
    localStorage.setItem(LAGRINGSNOKKEL, JSON.stringify(svar));
  } catch (e) {
    /* Svarene virker videre i minnet selv om de ikke kan lagres. */
  }
}

function hentSvar(slug) {
  return svar[slug] || { ferdig: false, tommel: null };
}

function lesEnhet() {
  try {
    let id = localStorage.getItem(ENHET_NOKKEL);
    if (!id) {
      id = (crypto.randomUUID ? crypto.randomUUID() : String(Math.random()).slice(2)) + "-" + Date.now().toString(36);
      localStorage.setItem(ENHET_NOKKEL, id);
    }
    return id;
  } catch (e) {
    return "enhet-" + Math.random().toString(36).slice(2);
  }
}

async function hentTeller() {
  if (location.protocol === "file:") return;
  try {
    const r = await fetch("svar.php", { cache: "no-cache" });
    if (r.ok) teller = await r.json();
  } catch (e) {
    /* teller blir tom; siden fungerer fortsatt med lokal tilstand */
  }
}

async function lagrePaaServer(slug) {
  if (location.protocol === "file:") return;
  const s = hentSvar(slug);
  try {
    const r = await fetch("svar.php", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enhet, slug, ferdig: s.ferdig, tommel: s.tommel }),
    });
    if (r.ok) {
      const t = await r.json();
      teller[slug] = t;
    }
  } catch (e) {
    /* prøv igjen ved neste endring */
  }
}

/* ---------- visning ---------- */

function bland(liste) {
  const kopi = liste.slice();
  for (let i = kopi.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [kopi[i], kopi[j]] = [kopi[j], kopi[i]];
  }
  return kopi;
}

function tegnListe() {
  const liste = el("sporsmal-liste");
  liste.replaceChildren();

  const synlige = utvalg.filter((s) => visFerdige || !hentSvar(s.slug).ferdig);
  let ferdige = 0;

  for (const spm of utvalg) {
    if (hentSvar(spm.slug).ferdig) ferdige++;
  }

  for (const spm of synlige) {
    const s = hentSvar(spm.slug);
    const li = document.createElement("li");
    li.className = "sporsmal" + (s.ferdig ? " sporsmal--ferdig" : "");

    const hoved = document.createElement("div");
    hoved.className = "sporsmal__hoved";
    const merke = document.createElement("span");
    merke.className = "merke merke--" + spm.kategori;
    merke.textContent = KATEGORINAVN[spm.kategori] || spm.kategori;
    let tekst;
    if (spm.svar) {
      tekst = document.createElement("button");
      tekst.type = "button";
      tekst.className = "sporsmal__tekst sporsmal__tekst--knapp";
      tekst.dataset.svar = spm.slug;
      tekst.setAttribute("aria-expanded", "false");
      tekst.title = "Trykk for å se svaret";
      tekst.textContent = spm.tekst;
    } else {
      tekst = document.createElement("p");
      tekst.className = "sporsmal__tekst";
      tekst.textContent = spm.tekst;
    }
    hoved.append(merke, tekst);
    if (spm.svar) {
      const svar = document.createElement("p");
      svar.className = "sporsmal__svar skjult";
      svar.id = "svar-" + spm.slug;
      svar.textContent = spm.svar;
      hoved.appendChild(svar);
    }
    const t = teller[spm.slug] || { ferdig: 0, opp: 0, ned: 0 };
    if (t.ferdig + t.opp + t.ned > 0) {
      const telle = document.createElement("p");
      telle.className = "sporsmal__teller";
      telle.textContent = `✅ ${t.ferdig} · 👍 ${t.opp} · 👎 ${t.ned}`;
      hoved.appendChild(telle);
    }

    const knapper = document.createElement("div");
    knapper.className = "sporsmal__knapper";

    const ferdig = document.createElement("label");
    ferdig.className = "avkryssing";
    const boks = document.createElement("input");
    boks.type = "checkbox";
    boks.checked = s.ferdig;
    boks.dataset.funksjon = "ferdig";
    boks.dataset.slug = spm.slug;
    const ferdigTekst = document.createElement("span");
    ferdigTekst.textContent = "Ferdig";
    ferdig.append(boks, ferdigTekst);

    const opp = document.createElement("button");
    opp.type = "button";
    opp.className = "tommel" + (s.tommel === "opp" ? " tommel--valgt-opp" : "");
    opp.dataset.funksjon = "tommel-opp";
    opp.dataset.slug = spm.slug;
    opp.title = "Tommel opp – spesielt bra spørsmål";
    opp.setAttribute("aria-label", "Tommel opp: " + spm.tekst);
    opp.setAttribute("aria-pressed", s.tommel === "opp");
    opp.textContent = "👍";

    const ned = document.createElement("button");
    ned.type = "button";
    ned.className = "tommel" + (s.tommel === "ned" ? " tommel--valgt-ned" : "");
    ned.dataset.funksjon = "tommel-ned";
    ned.dataset.slug = spm.slug;
    ned.title = "Tommel ned – dårlig spørsmål";
    ned.setAttribute("aria-label", "Tommel ned: " + spm.tekst);
    ned.setAttribute("aria-pressed", s.tommel === "ned");
    ned.textContent = "👎";

    knapper.append(ferdig, opp, ned);
    li.append(hoved, knapper);
    liste.appendChild(li);
  }

  el("status-tekst").textContent =
    `${ferdige} av ${utvalg.length} ferdige` +
    (synlige.length < utvalg.length ? ` · ${utvalg.length - synlige.length} skjult` : "");
}

function settUtvalg(slugs) {
  const kart = new Map(alle.map((s) => [s.slug, s]));
  utvalg = slugs.map((slug) => kart.get(slug)).filter(Boolean);
  tegnListe();
}

/* ---------- tilbakemelding ---------- */

function byggTilbakemelding() {
  const opp = [];
  const ned = [];
  for (const spm of alle) {
    const s = hentSvar(spm.slug);
    if (s.tommel === "opp") opp.push(spm.tekst);
    if (s.tommel === "ned") ned.push(spm.tekst);
  }
  const deler = ["# Tilbakemelding på spørsmål", ""];
  deler.push("## Tommer opp (lag gjerne flere lignende)", "");
  deler.push(...(opp.length ? opp.map((t) => "- " + t) : ["- (ingen ennå)"]));
  deler.push("", "## Tommer ned (unngå lignende)", "");
  deler.push(...(ned.length ? ned.map((t) => "- " + t) : ["- (ingen ennå)"]));
  deler.push("");
  return deler.join("\n");
}

async function kopierTilbakemelding() {
  const tekst = byggTilbakemelding();
  const status = el("tilbakemelding-status");
  try {
    await navigator.clipboard.writeText(tekst);
    status.textContent = "Tilbakemeldingen er kopiert – lim den inn i tilbakemelding.md i repoet.";
  } catch (e) {
    status.textContent = "Kunne ikke kopiere automatisk. Marker teksten selv: " + tekst;
  }
  status.classList.remove("skjult");
}

/* ---------- oppstart ---------- */

async function lesData() {
  if (location.protocol !== "file:") {
    try {
      const svar = await fetch("data/sporsmal.json", { cache: "no-cache" });
      if (svar.ok) return await svar.json();
    } catch (e) {
      /* faller tilbake til window.SPORSMAL_DATA under */
    }
  }
  return window.SPORSMAL_DATA || null;
}

async function start() {
  data = await lesData();
  if (!data || !Array.isArray(data.sporsmal) || !data.sporsmal.length) {
    el("feil").textContent = "Fikk ikke lest inn spørsmålene. Kjør python3 bygg.py og prøv igjen.";
    el("feil").classList.remove("skjult");
    return;
  }

  alle = data.sporsmal;
  await hentTeller();
  el("dato-merke").textContent = "Dagens spørsmål · " + data.dato;
  settUtvalg(Array.isArray(data.dagens) && data.dagens.length ? data.dagens : bland(alle).slice(0, ANTALL_SYNLIGE).map((s) => s.slug));

  el("tilfeldig").addEventListener("click", () => {
    settUtvalg(bland(alle).slice(0, ANTALL_SYNLIGE).map((s) => s.slug));
  });

  el("vis-ferdige").addEventListener("click", () => {
    visFerdige = !visFerdige;
    el("vis-ferdige").setAttribute("aria-pressed", String(visFerdige));
    el("vis-ferdige").textContent = visFerdige ? "Skjul ferdige" : "Vis ferdige";
    tegnListe();
  });

  el("kopier-tilbakemelding").addEventListener("click", kopierTilbakemelding);

  el("sporsmal-liste").addEventListener("change", (e) => {
    const boks = e.target.closest('input[data-funksjon="ferdig"]');
    if (!boks) return;
    const slug = boks.dataset.slug;
    svar[slug] = { ...hentSvar(slug), ferdig: boks.checked };
    lagreSvar();
    lagrePaaServer(slug).then(tegnListe);
    tegnListe();
  });

  el("sporsmal-liste").addEventListener("click", (e) => {
    const svarKnapp = e.target.closest("[data-svar]");
    if (svarKnapp) {
      const svar = el("svar-" + svarKnapp.dataset.svar);
      if (!svar) return;
      const skjult = svar.classList.toggle("skjult");
      svarKnapp.setAttribute("aria-expanded", String(!skjult));
      return;
    }
    const knapp = e.target.closest(".tommel");
    if (!knapp) return;
    const slug = knapp.dataset.slug;
    const nå = hentSvar(slug);
    const verdi = knapp.dataset.funksjon === "tommel-opp" ? "opp" : "ned";
    svar[slug] = { ferdig: nå.ferdig, tommel: nå.tommel === verdi ? null : verdi };
    lagreSvar();
    lagrePaaServer(slug).then(tegnListe);
    tegnListe();
  });
}

start();
