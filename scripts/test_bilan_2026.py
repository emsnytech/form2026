#!/usr/bin/env python3
"""Contrôles de la page « Bilan 2026 » (bilan-2026.html), sans navigateur. Chaque contrôle est aussi lancé sur un cas faux, qu'il doit voir.

B1 page et donnees/bilan-2026/bilan.json identiques, aucun chiffre écrit en dur hors des zones produites
B2 somme des mois = total annuel (dossiers déposés, dossiers supprimés, démarches créées et closes) ; 2026 et 2025
B3 somme des années = démarches actives ; même population dans les champs reliés, le croisement et la carte
B4 titres du graphique (« neuf mois sur douze »…) recomptés depuis les séries
B5 constats écrits en lettres (« une sur trois », « un quart »…) encore vrais, et présents dans la page
B6 aucune adresse électronique ni aucun téléphone ; ni vidéoprotection, ni comptes créés avec FranceConnect, ni source interne
B7 chaque jeu de bilan.json porte une source, une adresse, une date et une réserve (vide si aucune)
B8 accessibilité écrite : boutons avec aria-pressed, un tableau par graphique et un pour la carte, listes de choix étiquetées
B9 instances-ds.html, tant que son relevé date du même jour, donne les mêmes dossiers et démarches que l'encart, balise de partage comprise
"""
import copy, json, re, sys
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
import bilan_2026 as b  # noqa: E402
from sync_cadre import CENTRE  # noqa: E402

PAGE = b.PAGE.read_text(encoding="utf-8"); B = json.loads(b.DONNEES.read_text(encoding="utf-8"))
LETTRES = {"neuf": 9, "dix": 10, "onze": 11, "huit": 8, "sept": 7}
texte = lambda p: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->|<head>.*?</head>|<script.*?</script>", "", p, flags=re.S)).replace("\u00a0", " "))
v = lambda B, c: B["jeux"][c]["valeurs"]


def b1(P, B): return ([] if b.remplir(P, B) == P else ["page différente de bilan.json"]) + [f"en dur : {d}" for d in b.en_dur(P)]
def b2(P, B): return [f"{c} {a} : {sum(v(B, 'mois_' + c)[a])} ≠ {v(B, 'annee_' + c)[a]}" for c in ("deposes", "supprimes", "creees", "closes") for a in ("2025", "2026") if sum(v(B, "mois_" + c)[a]) != v(B, "annee_" + c)[a] or len(v(B, "mois_" + c)[a]) != 12]


def b3(P, B):
    A, X = v(B, "actives"), v(B, "croisement"); n = A["demarches"]; T = X["totaux"]["*"]; e = []
    if sum(x["demarches"] for x in A["par_annee"].values()) != n: e.append("somme des années ≠ démarches actives")
    if sum(x["dossiers"] for x in A["par_annee"].values()) != T["*"][1]: e.append("dossiers par année ≠ dossiers du croisement")
    if not n == v(B, "champs_relies")["actives"] == T["*"][0] == sum(T[str(i)][0] for i in range(7)): e.append("populations différentes")
    if T["*"][1] != v(B, "listes")["actives"]["total"]: e.append("dossiers des démarches actives : deux totaux")
    for m, nat in X["departements"].items():
        for k, D in nat.items():
            t = X["totaux"][m][k]
            if any(sum(x[i] for x in D.values()) + t[3 + i] != t[i] for i in (0, 1)): e.append(f"carte {m}/{k} : situées + non situées ≠ total")
    return e


def b4(P, B):
    e = []; T = re.findall(r'class="vue(?: on)?" data-titre="([^"]+)"', P)
    for t, c in zip(T, ("deposes", "supprimes", "publiees", "closes", "siret")):
        S = v(B, "mois_" + c); n = sum(y > x for x, y in zip(S["2025"], S["2026"])); m = re.search(r"(\w+) mois sur douze", t)
        if (LETTRES.get(m[1]) if m else 12 if re.search("chaque mois", t, re.I) else None) != n: e.append(f"« {t} » : {n} mois sur douze dans la série")
    return e if len(T) == 5 else ["cinq séries attendues"]


def b5(P, B):
    t = texte(P); A = v(B, "actives"); an = A["par_annee"]; n = A["demarches"]; L = v(B, "listes"); W = v(B, "retours")["2026"]; I = v(B, "instances"); C = v(B, "champs"); pol = v(B, "politiques"); R = v(B, "rdv")["service_public_seul_millions"]; M = v(B, "rdv")["planifies_millions"]
    dos = {x["numero"]: x["dossiers"] for x in L["actives"]["demarches"]}; vieux = sum(x["demarches"] for a, x in an.items() if a <= "2021") / n; total = sum(i["dossiers"] for i in I); h = lambda c, k: v(B, c)["2026"][k] / v(B, c)[min(v(B, c))][k]
    F = [("Une démarche active sur trois date de 2026", .31 < an["2026"]["demarches"] / n < .35), ("Une sur cinq date de 2021 ou avant", .19 < vieux < .215), ("réunissent près d'un quart des dossiers", .235 < L["actives"]["part"] / 100 < .25),
         ("la médaille du travail représente un tiers des dossiers de l'année 2023", .32 < dos[69348] / an["2023"]["dossiers"] < .36), ("la consultation du Domaine un quart de ceux de 2020", .24 < dos[29928] / an["2020"]["dossiers"] < .27),
         ("Une démarche sur sept peut éviter une ressaisie", .135 < v(B, "champs_relies")["demarches"] / n < .15), ("Deux sur trois portent sur une préfecture", .64 < W["prefecture_ou_sejour"] / W["total"] < .69),
         ("d'abord sur la réactivité", max(W["negatifs"], key=W["negatifs"].get) == "Réactivité"), ("près de 25 millions de dossiers", 24.5e6 < total < 25e6), ("soit un dossier sur vingt", .045 < 1 - I[0]["dossiers"] / total < .055),
         ("dossiers déposés depuis l'ouverture des sept instances", len(I) == 7), ("sans baisse", C["2026"]["a_tous"] >= C["2025"]["a_tous"]), ("plus encore de démarches closes", v(B, "annee_closes")["2026"] / v(B, "annee_closes")["2025"] > v(B, "annee_creees")["2026"] / v(B, "annee_creees")["2025"] > 1),
         ("démarche publiée la veille", date.fromisoformat(pol["naissance"]["premiere"]) + timedelta(1) == date(2026, 7, 1)), ("premier formulaire ouvert le 11", pol["casi"]["premiere"] == "2026-09-11"),
         ("ouvert en octobre 2025", pol["detr"]["premiere"][:7] == "2025-10"), ("nationale depuis mai 2026", pol["education_routiere"]["premiere"][:7] == "2026-05"), ("C'est la démarche ouverte en 2026 qui a reçu le plus de dossiers", L["2026"]["demarches"][0]["numero"] == 140542),
         ("soit environ un quart de plus", .2 < M["2026"] / M["2025"] - 1 < .3),
         ("À l'échelle de la plateforme, environ un dossier sur huit et un quart des démarches ne figurent pas dans le descriptif (ordre de grandeur, relevé du 24 octobre 2026).", all(x in CENTRE for x in ("environ un dossier sur huit", "environ un quart des démarches", "24 octobre 2026"))),
         ("les rendez-vous ont plus que doublé", R["2026"] > 2 * R["2025"]), ("progresse plus vite que l'ensemble", all(h(c, "connexions") > h(c, "total") for c in ("franceconnect", "proconnect"))),
         ("la plateforme gagne des places", all(v(B, c)["2026"]["rang"] < v(B, c)[min(v(B, c))]["rang"] for c in ("franceconnect", "proconnect"))), ("autant de nouveaux venus", abs(v(B, "annee_siret")["nouveaux"]["2026"] / v(B, "annee_siret")["nouveaux"]["2025"] - 1) < .05)]
    return [f"{'absent' if p not in t else 'faux'} : « {p} »" for p, ok in F if p not in t or not ok]


INTERDITS = {"adresse électronique": r"[\w.+-]+@[\w-]+\.\w+", "téléphone": r"(?<!\d)0[1-9](?:[ .\u00a0-]?\d{2}){4}(?!\d)|\+33", "vidéoprotection": r"vid[ée]o[- ]?protection", "source interne": r"metabase",
             "comptes FranceConnect": r"comptes? [^.]{0,40}FranceConnect|cr[ée]+s? avec FranceConnect", "formule écartée": r"ne conserve pas les donn|preuve de s[ée]curit"}
def b6(P, B):
    t = P + json.dumps(B, ensure_ascii=False); return [nom for nom, r in INTERDITS.items() if re.search(r, t, re.I)]
def b7(P, B): return [f"{k} : source, adresse, date ou réserve absente" for k, x in B["jeux"].items() if not (x.get("source") and str(x.get("url", "")).startswith("https://") and re.fullmatch(r"\d{4}-\d\d-\d\d", x.get("date", "")) and isinstance(x.get("reserve"), str))]


def b8(P, B):
    corps = re.sub(r"<script.*?</script>", "", P, flags=re.S); e = []
    if any('type="button"' not in x or "aria-pressed=" not in x for x in re.findall(r"<button[^>]*>", corps)): e.append("bouton sans type ou sans aria-pressed")
    for x in re.findall(r'<div class="vue[^"]*" data-titre.*?</details>', corps, re.S):
        if x.count("<tr>") != 13: e.append("série sans son tableau de douze mois")
    if len(re.findall(r'<tr><th scope="row">[^<]+ \(\w+\)</th>', corps)) != 107: e.append("tableau par département incomplet")
    for i in re.findall(r'<select id="(\w+)"', corps):
        if f'for="{i}"' not in corps: e.append(f"liste {i} sans étiquette")
    if corps.count("<svg") != corps.count('role="img" aria-label='): e.append("graphique sans texte de remplacement")
    return e



INSTANCES = (b.RACINE / "instances-ds.html").read_text(encoding="utf-8")
def b9(P, B, I=INSTANCES):
    I = I or INSTANCES; J = B["jeux"]["instances"]; X = J["valeurs"]
    if f'RELEVE = "{b.jour(J["date"])}"' not in I: return []  # relevé plus récent que le bilan, qui reste figé
    lu = {u: (int(d), int(o)) for u, d, o in re.findall(r'url:"([^"]+)".*?demarches:(\d+), dossiers:(\d+)', I, re.S)}
    e = [f"{x['nom']} : {lu.get(x['url'])} dans instances-ds.html" for x in X if lu.get(x["url"]) != (x["demarches"], x["dossiers"])]
    if len(lu) != len(X): e.append("nombre d'instances différent")
    m = b.fr(int(sum(x["dossiers"] for x in X) / 1e5 + .5) / 10)
    return e + [f"« {m} millions » absent : {ou}" for ou, r in (("og:title", rf'og:title" content="[^"]*{m} millions'), ("chapeau", rf'id="lede-total">{m} millions')) if not re.search(r, I)]


def faux(modif, page=False):
    if page: return modif(PAGE), B
    X = copy.deepcopy(B); modif(X["jeux"]); return PAGE, X
def pose(c, chemin, val):
    def m(J):
        x = J[c]["valeurs"]
        for k in chemin[:-1]: x = x[k]
        x[chemin[-1]] = val
    return m


CAS = [
    ("B1", b1, [("un chiffre changé dans la page", faux(lambda p: p.replace("5\u00a0441\u00a0844", "5\u00a0441\u00a0845", 1), True)), ("un chiffre changé dans la balise de partage", faux(lambda p: re.sub(r'(og:title" content="[^"]*?)5', r"\g<1>6", p, count=1), True)), ("un chiffre ajouté en dur", faux(lambda p: p.replace("<p>Plan annoncé", "<p>12 plans, annoncés", 1), True)), ("bilan.json changé", faux(pose("rdv_lieux", ["lieux"], 3361)))]),
    ("B2", b2, [("un mois de dossiers changé", faux(pose("mois_deposes", ["2026", 3], 1))), ("un total de démarches closes changé", faux(pose("annee_closes", ["2025"], 7016)))]),
    ("B3", b3, [("une année changée", faux(pose("actives", ["par_annee", "2020", "demarches"], 1))), ("un département changé", faux(pose("croisement", ["departements", "*", "1", "44"], [1, 1, 1])))]),
    ("B4", b4, [("« huit mois sur douze » au lieu de neuf", faux(lambda p: p.replace("publiées neuf mois", "publiées huit mois"), True)), ("un mois de la série changé", faux(pose("mois_publiees", ["2026", 4], 9999)))]),
    ("B5", b5, [("moins de démarches de 2026", faux(pose("actives", ["par_annee", "2026", "demarches"], 1500))), ("phrase retirée", faux(lambda p: p.replace("Deux sur trois", "Trois sur quatre"), True)), ("rendez-vous de 2026 changés", faux(pose("rdv", ["planifies_millions", "2026"], 3.2))), ("part absente changée", faux(lambda p: p.replace("un dossier sur huit", "un dossier sur neuf"), True))]),
    ("B6", b6, [("un courriel", faux(lambda p: p + "contact" + "@" + "exemple.fr", True)), ("un téléphone", faux(lambda p: p + "0" + "1 23 45 67 89", True)), ("vidéoprotection", faux(lambda p: p + "Vidéoprotection", True)), ("comptes FranceConnect", faux(lambda p: p + "comptes créés avec FranceConnect", True))]),
    ("B7", b7, [("une source effacée", (PAGE, {**B, "jeux": {**B["jeux"], "rdv": {**B["jeux"]["rdv"], "source": ""}}}))]),
    ("B8", b8, [("un bouton sans état", faux(lambda p: p.replace('<button type="button" aria-pressed="true">', "<button>", 1), True)), ("une liste sans étiquette", faux(lambda p: p.replace('for="dep"', ""), True))]),
    ("B9", b9, [("un nombre de dossiers changé", (PAGE, B, INSTANCES.replace("dossiers:441910", "dossiers:441911"))), ("balise de partage d'octobre", (PAGE, B, INSTANCES.replace("instances : 24,9 millions", "instances : 23,8 millions")))]),
]
echecs = 0
doc = {l[:2]: l[3:] for l in __doc__.splitlines() if re.match(r"B\d ", l)}
for nom, test, mauvais in CAS:
    e = test(PAGE, B); rates = [n for n, x in mauvais if not test(*x)]; echecs += bool(e or rates)
    print(("OK      " if not (e or rates) else "ÉCHEC   ") + f"{nom} {doc[nom]} ; {len(mauvais)} cas faux vus" + "".join(f"\n          {x}" for x in e[:8]) + "".join(f"\n          cas faux non vu : {x}" for x in rates))
sys.exit(1 if echecs else 0)
