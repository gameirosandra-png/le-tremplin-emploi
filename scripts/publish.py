"""Le Tremplin : recherche web hebdomadaire des offres, registre et édition datée.

Remis en service le 16/12/2026 : la tâche planifiée Claude ne peut pas ouvrir
les pages web sans quelqu'un pour approuver. La lecture des sites passe donc
par ce script (API OpenAI, outil web_search), comme LE SIGNAL.
"""
import datetime as dt
import html
import json
import os
import pathlib
import re
import sys
import urllib.request
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://api.openai.com/v1/responses"
TODAY = dt.datetime.now(ZoneInfo("Europe/Paris")).date()
DATE = TODAY.isoformat()
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
JOURS = ["LUNDI", "MARDI", "MERCREDI", "JEUDI", "VENDREDI", "SAMEDI", "DIMANCHE"]
DATE_FR = f"{TODAY.day} {MOIS[TODAY.month - 1]} {TODAY.year}"
CATEGORIES = {
    "product": "Product Builder / No-Code",
    "ops": "Product Ops / projet",
    "automation": "Automatisation / IA",
    "implementation": "Implémentation / Customer Success",
    "training": "Formation / tutorat",
    "health": "Santé numérique",
    "creator": "Creator Economy",
}
# Référentiel « Sources de veille » (Airtable, sources actives au 14/12/2026).
SOURCES = [
    "remotefr.com", "jobgether.com/remote-jobs/france",
    "welcometothejungle.com/fr/pages/emploi-teletravail", "hiddenjobs.substack.com",
    "collective.work", "jobs.makesense.org", "jeremote.com", "hellowork.com",
    "workingnomads.com/jobs", "remotive.com", "free-work.com",
    "linkingtalents.fr/emplois-full-teletravail", "theworkflowsjobs.substack.com",
    "weworkremotely.com", "apec.fr", "euremotejobs.com", "fr.indeed.com",
    "jobs.lever.co", "boards.greenhouse.io", "jobs.ashbyhq.com", "apply.workable.com",
    "welcometothejungle.com/fr/companies/resilience/jobs",
    "welcometothejungle.com/fr/companies/omnidoc/jobs",
    "welcometothejungle.com/fr/companies/doctolib/jobs",
    "careers.hublo.com", "jobs.lever.co/pigment",
]
FIELDS = ("entreprise", "titre", "url", "categorie", "contrat", "teletravail", "preuve",
          "langue", "compatibilite", "score", "missions", "vigilance", "salaire",
          "date_publication", "source")


def read(path):
    return json.loads((ROOT / path).read_text())


def save(path, value):
    (ROOT / path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def norm(url):
    p = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(p.query)
                       if not k.startswith("utm_") and k not in ("from", "source", "ref")])
    host = p.netloc.lower().removeprefix("www.")
    return urlunsplit(("https", host, p.path.rstrip("/"), query, ""))


def research(prompt):
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-5.4-mini"),
        "reasoning": {"effort": "low"},
        "tools": [{"type": "web_search"}], "tool_choice": "auto",
        "include": ["web_search_call.action.sources"], "max_tool_calls": 30,
        "max_output_tokens": 20000, "store": False,
        "instructions": "Tu fais une veille emploi factuelle. Après tes recherches, termine par un seul objet JSON {\"annonces\": [...], \"synthese\": \"...\"}.",
        "input": prompt,
    }
    request = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bearer " + os.environ["OPENAI_API_KEY"], "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            result = json.load(response)
    except HTTPError as error:
        raise RuntimeError(f"API OpenAI : HTTP {error.code}") from None
    if result.get("status") != "completed":
        raise ValueError("Recherche incomplète : " + str((result.get("incomplete_details") or {}).get("reason", result.get("status"))))
    evidence, texts, searched = set(), [], False
    for item in result["output"]:
        if item["type"] == "web_search_call" and item.get("status") == "completed":
            searched = True
            action = item.get("action", {})
            for url in [s.get("url", "") for s in action.get("sources", [])] + [action.get("url", "")]:
                if url:
                    evidence.add(norm(url))
        if item["type"] == "message":
            for part in item["content"]:
                if part["type"] == "output_text":
                    texts.append(part["text"])
                    evidence.update(norm(a["url"]) for a in part.get("annotations", []) if a.get("url"))
    if not searched:
        raise ValueError("La recherche web n'a pas été exécutée.")
    raw = "\n".join(texts).strip()
    match = re.search(r"\{.*\}", raw, re.S)
    if not match:
        raise ValueError("Réponse sans JSON.")
    return json.loads(match.group(0)), evidence


def build_prompt(registry):
    history = [{"url": x["url"], "titre": x.get("titre", ""), "entreprise": x.get("entreprise", "")}
               for x in registry["items"]]
    since = (TODAY - dt.timedelta(days=10)).isoformat()
    return f"""Veille emploi « Le Tremplin » du {DATE} pour Sandra : ex-infirmière (néonatologie), puis directrice des opérations / COO dans le numérique, Product Builder No-Code certifiée (École Cube, 2026), outils Airtable, Make, n8n, Supabase, Lovable, Claude. Anglais professionnel, pas bilingue.

Métiers visés : Product Builder no-code / IA, Product Ops, Product Owner junior, chef de projet déploiement / Implementation Manager, Customer Success / onboarding, consultante automatisation no-code / IA, formation. Secteurs favoris : santé numérique, formation, SaaS.
NON NÉGOCIABLE : 100 % télétravail depuis la France (quelques jours de présence par mois acceptés). CDI, CDD ou freelance. Exclure : développeur, data, sécurité, commercial pur, stage, alternance, offres réservées à un autre pays, postes exigeant 5 ans et plus dans le même métier.

Recherche web OBLIGATOIRE, avec au moins 15 recherches variées, en priorité sur ces sites : {", ".join(SOURCES)}.
Ne garde que des offres ACTIVES publiées depuis le {since} environ, dont tu as ouvert la page (ATS ou page carrières de préférence ; agrégateur à défaut). Le champ url doit être l'adresse exacte de la page d'offre que tu as consultée, jamais une page d'accueil ni une page de liste.
Exclure les offres déjà présentées (même URL, même entreprise + intitulé, ou même besoin reformulé) : {json.dumps(history, ensure_ascii=False)}

Classement : A = télétravail intégral depuis la France ET français confirmés par l'annonce ; B = à confirmer ou candidature au culot ; ne retourne pas les offres incompatibles. Score /100 : adéquation métier 25, compétences transférables 20, télétravail et pays 20, langue 15, séniorité 10, rémunération et contrat 10.
Toute information inconnue reste « À confirmer ». N'invente ni lien, ni date, ni salaire. Zéro offre est un résultat valable : pas de remplissage.

Chaque annonce est un objet avec uniquement ces clés texte : entreprise, titre, url, categorie (une clé parmi {json.dumps(CATEGORIES, ensure_ascii=False)}), contrat, teletravail (« 100 % remote confirmé » seulement si l'annonce le dit, sinon « À confirmer »), preuve (court extrait de l'annonce sur le télétravail / pays), langue, compatibilite (A ou B), score (nombre entier en texte), missions (2 phrases), vigilance (écarts à vérifier), salaire (tel qu'affiché, sinon « Non affiché »), date_publication (AAAA-MM-JJ ou « À confirmer »), source (nom du site où tu l'as trouvée).
synthese : 2 phrases en français sur la semaine."""


def validate(data, evidence, registry):
    known = {norm(x["url"]) for x in registry["items"]}
    identities = {(x.get("entreprise", "").casefold(), x.get("titre", "").casefold()) for x in registry["items"]}
    jobs, stats = [], {"recus": 0, "doublons": 0, "invalides": 0, "non_verifies": 0}
    for a in data.get("annonces", []):
        stats["recus"] += 1
        if not isinstance(a, dict):
            stats["invalides"] += 1
            continue
        a = {k: str(a.get(k, "") if a.get(k) is not None else "").strip() for k in FIELDS}
        if a["categorie"] in CATEGORIES.values():
            a["categorie"] = next(k for k, v in CATEGORIES.items() if v == a["categorie"])
        parts = urlsplit(a["url"])
        if (not a["entreprise"] or not a["titre"] or parts.scheme != "https" or parts.path in ("", "/")
                or a["categorie"] not in CATEGORIES or a["compatibilite"] not in ("A", "B")):
            stats["invalides"] += 1
            continue
        n = norm(a["url"])
        if n in known or (a["entreprise"].casefold(), a["titre"].casefold()) in identities:
            stats["doublons"] += 1
            continue
        if n not in evidence:
            stats["non_verifies"] += 1
            continue
        if a["compatibilite"] == "A" and a["teletravail"] != "100 % remote confirmé":
            a["compatibilite"] = "B"
        a["score"] = re.sub(r"\D", "", a["score"])[:3] or "?"
        known.add(n)
        identities.add((a["entreprise"].casefold(), a["titre"].casefold()))
        jobs.append(a)
    jobs.sort(key=lambda j: (j["compatibilite"], -int(j["score"]) if j["score"].isdigit() else 0))
    return jobs, stats


esc = lambda x: html.escape(str(x), quote=True)


def card(j):
    tag = ('<span class="tag direct">A — Candidater maintenant</span>' if j["compatibilite"] == "A"
           else '<span class="tag verify">B — Au culot / à qualifier</span>')
    tt = ('<span class="yes">100 % remote confirmé</span>' if j["teletravail"] == "100 % remote confirmé"
          else '<span>Télétravail : ' + esc(j["teletravail"] or "À confirmer") + "</span>")
    pub = "" if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", j["date_publication"]) else "Publiée le " + j["date_publication"] + " · "
    return ('<article class="job-card">' + tag + "<h3>" + esc(j["titre"] + " — " + j["entreprise"]) + "</h3>"
            '<div class="job-meta"><span>' + esc(j["contrat"] or "À confirmer") + "</span>" + tt
            + "<span>Langue : " + esc(j["langue"] or "À confirmer") + "</span></div>"
            '<p class="score">' + esc(j["score"]) + "/100</p>"
            '<div class="detail-grid"><div><h4>Missions</h4><p>' + esc(j["missions"]) + "</p></div>"
            "<div><h4>Preuve télétravail / pays</h4><p>" + esc(j["preuve"] or "À confirmer") + "</p></div>"
            "<div><h4>Écarts / vigilance</h4><p>" + esc(j["vigilance"] or "À confirmer") + "</p></div>"
            "<div><h4>Rémunération et notes</h4><p>" + esc(j["salaire"] or "Non affiché") + "</p></div></div>"
            '<a href="' + esc(j["url"]) + '">Ouvrir l’offre</a>'
            '<p class="source-date">' + esc(pub + "découverte le " + DATE + " · source : " + (j["source"] or "recherche web")
                                             + " (robot GitHub) · statut : nouvelle, à confirmer sur l’annonce") + ".</p></article>")


def replace_section(page, key, new):
    page, n = re.subn(r'<section class="section" id="' + key + r'">.*?</section>', lambda m: new, page, count=1, flags=re.S)
    if n != 1:
        raise ValueError("Rubrique introuvable dans le modèle : " + key)
    return page


def render(base, jobs, synthese, stats):
    nA = sum(j["compatibilite"] == "A" for j in jobs)
    nB = len(jobs) - nA
    best = ", ".join(j["entreprise"] for j in jobs[:3])
    intro = (f"{len(jobs)} nouvelle(s) offre(s) A/B repérée(s) par la recherche web ({nA} A, {nB} B)."
             + (f" Les pistes les plus solides : {best}." if jobs else " Aucune nouvelle offre compatible cette semaine : c’est un résultat, pas une panne."))
    hero = ('<header class="hero"><div class="eyebrow">LE TREMPLIN · ' + JOURS[TODAY.weekday()] + " " + DATE_FR.upper()
            + '</div><h1>Veille emploi remote du ' + esc(DATE_FR) + '</h1><p class="intro">' + esc(intro) + "</p>"
            '<p><span class="tag spont">Product Builder / IA</span> <span class="tag direct">Opérations / Customer Success</span> '
            '<span class="tag verify">Remote depuis la France</span></p><a href="/archives.html">Toutes les éditions</a></header>')
    page = re.sub(r'<header class="hero">.*?</header>', lambda m: hero, base, count=1, flags=re.S)
    overview = ('<section class="section" id="overview"><h2>Vue d’ensemble</h2><div class="summary-grid">'
                f'<div class="metric"><b>{len(jobs)}</b><span>nouvelles offres A/B</span></div>'
                f'<div class="metric"><b>{nA}</b><span>classée(s) A</span></div>'
                f'<div class="metric"><b>{nB}</b><span>pistes B à qualifier</span></div>'
                f'<div class="metric"><b>{stats["doublons"]}</b><span>doublons écartés</span></div></div>'
                '<div class="notice"><strong>Synthèse :</strong> ' + esc(synthese or "—") + "</div>"
                "<p><strong>Contraintes appliquées :</strong> télétravail intégral depuis la France · hybride ponctuel accepté (quelques jours par mois) · français de préférence, offres « remote Europe » en B si l’anglais courant est exigé.</p>"
                "<p><strong>Contrôle :</strong> seules les offres dont la page a été consultée pendant la recherche sont gardées ; "
                f'{stats["non_verifies"]} offre(s) sans page vérifiée et {stats["invalides"]} incomplète(s) ont été écartées.</p></section>')
    page = replace_section(page, "overview", overview)
    for key, title in CATEGORIES.items():
        selected = [j for j in jobs if j["categorie"] == key]
        body = "".join(card(j) for j in selected) or '<article class="card"><p>Aucune nouvelle offre compatible cette semaine.</p></article>'
        page = replace_section(page, key, '<section class="section" id="' + key + '"><h2>' + title + "</h2>" + body + "</section>")
    questions = "".join("<li>" + esc(j["entreprise"] + " : " + j["vigilance"]) + "</li>" for j in jobs if j["compatibilite"] == "B" and j["vigilance"])
    messages = ('<section class="section" id="messages"><h2>Messages</h2><article class="card template"><h3>Questions de qualification</h3>'
                + ("<ul>" + questions + "</ul>" if questions else "<p>Rien à qualifier cette semaine.</p>")
                + '<p class="muted">Aucun message ni candidature n’est envoyé automatiquement.</p></article></section>')
    page = replace_section(page, "messages", messages)
    sources = ('<section class="section" id="sources"><h2>Sources</h2><article class="card"><h3>Méthode — veille du ' + esc(DATE_FR) + "</h3>"
               "<p>Recherche web automatique (robot GitHub) sur les sites du référentiel : " + esc(", ".join(SOURCES)) + ".</p>"
               "<p>Les informations restent à confirmer sur chaque annonce avant candidature. Aucune donnée privée, aucun e-mail ni aucune candidature n’est publié ou envoyé.</p></article></section>")
    page = replace_section(page, "sources", sources)
    page = re.sub(r"<footer>.*?</footer>", "<footer>Le Tremplin · " + DATE_FR + " · Publication sans e-mail · Aucun contact ni candidature envoyé.</footer>", page, flags=re.S)
    return page, nA, nB


def notice(title, text):
    clean = str(text).replace("%", "%25").replace("\r", "").replace("\n", "%0A")
    print(f"::notice title={title}::{clean}")


def main():
    test = os.getenv("TREMPLIN_TEST_MODE") == "1"
    catalog, registry = read("editions/index.json"), read("data/annonces.json")
    if not test and any(e["date"] == DATE for e in catalog["editions"]):
        print("Édition du jour déjà publiée : rien à remplacer.")
        return
    data, evidence = research(build_prompt(registry))
    jobs, stats = validate(data, evidence, registry)
    print("Bilan :", json.dumps(stats, ensure_ascii=False), "| retenues :", len(jobs))
    if stats["recus"] and not jobs and stats["invalides"] + stats["non_verifies"] == stats["recus"]:
        raise ValueError("Tous les résultats sont invalides ou non vérifiés : ne pas annoncer un faux zéro.")
    base = (ROOT / catalog["editions"][0]["url"].lstrip("/")).read_text()
    page, nA, nB = render(base, jobs, str(data.get("synthese", "")), stats)
    notice("Bilan", json.dumps(stats, ensure_ascii=False) + f" | retenues {len(jobs)} ({nA} A, {nB} B)")
    for j in jobs[:9]:
        notice(f"{j['compatibilite']} {j['score']}/100", f"{j['titre']} — {j['entreprise']}\n{j['contrat']} · {j['teletravail']} · {j['langue']}\n{j['url']}\nVigilance : {j['vigilance']}")
    if test:
        (ROOT / "test-preview.html").write_text(page)
        print("TEST OK :", len(jobs), "offres")
        return
    (ROOT / "editions" / f"{DATE}.html").write_text(page)
    (ROOT / "index.html").write_text(page)
    catalog["editions"].insert(0, {"date": DATE, "title": "Le Tremplin — " + DATE_FR, "url": f"/editions/{DATE}.html",
                                   "verification": f"{len(jobs)} offres A/B ({nA} A, {nB} B) — recherche web automatique, à confirmer"})
    registry["items"].extend({"entreprise": j["entreprise"], "titre": j["titre"], "url": j["url"], "edition": DATE,
                              "date": j["date_publication"] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", j["date_publication"]) else DATE,
                              "compatibilite": j["compatibilite"]} for j in jobs)
    save("editions/index.json", catalog)
    save("data/annonces.json", registry)
    print("Édition publiée :", DATE, len(jobs), "offres")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # message lisible dans les annotations GitHub
        print(f"::error title=Le Tremplin::{error}")
        sys.exit(1)
