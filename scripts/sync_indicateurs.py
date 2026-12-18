#!/usr/bin/env python3
"""Produit, depuis la source unique donnees/indicateurs/, tout ce qui en dérive pour la page des indicateurs des services en ligne.

La source, éditée à la main, est dans donnees/indicateurs/ (LISEZMOI.md) :
    services.csv     une ligne par service, dans l'ordre d'affichage : opérateur, public, méthode beta, les onze cases,
                     l'accessibilité, la fraîcheur ;
    notes_cases.csv  les notes de case affichées au survol (service, code d'indicateur, note) ;
    grille.json      la grille des indicateurs (GRID) et les colonnes de la matrice (COLS).

Ce script en est la seule voie vers la page. Il écrit :
    - dans indicateurs-services-en-ligne.html, le bloc de données (GRID, COLS, SVC, ACC, NOTE, FRESH) entre
      <!-- indicateurs:début --> et <!-- indicateurs:fin -->, chaque chiffre de texte entre <!--i:clé--> et <!--/i-->,
      et les balises meta description et og:description (lues sans JavaScript) ;
    - donnees/accessibilite/accessibilite_services_form2026.csv, le jeu publié (même chemin, même format : BOM, CRLF, « ; ») ;
    - le nombre de services de la description de la page dans ressources.json (puis sync_accueil.py pour l'accueil) ;
    - le titre et la ligne « Totaux de cette version » de donnees/accessibilite/CORRECTIONS_accessibilite.md, journal
      éditorial dont le reste s'écrit à la main.

    python3 scripts/sync_indicateurs.py           # écrit
    python3 scripts/sync_indicateurs.py --check   # n'écrit rien, sort en erreur si une sortie diffère ou si un chiffre
                                                  # de la page est écrit en dur hors des zones produites (I4)

Contrôles de la source (I1 forme, I2 jointures) : bloquants. I3 (statut et taux d'accessibilité) : alerte, jamais blocage,
la règle 2 de CORRECTIONS_accessibilite.md faisant foi (« le statut est celui que déclare l'opérateur »).
Tests et cas faux : scripts/test_indicateurs.py.
"""
import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAGE = "indicateurs-services-en-ligne.html"
CSV_PUBLIE = "donnees/accessibilite/accessibilite_services_form2026.csv"
CORRECTIONS = "donnees/accessibilite/CORRECTIONS_accessibilite.md"
RESSOURCES = "ressources.json"
SOURCE = "donnees/indicateurs"
DEBUT, FIN = "<!-- indicateurs:début -->", "<!-- indicateurs:fin -->"
MARQUE = re.compile(r"<!--i:([a-z_]+)(?::(lettres|Lettres))?-->(.*?)<!--/i-->", re.S)

CASES = {"g", "o", "r", "n"}
STATUTS = {"TC", "PC", "NC", "ND"}
FRAICHEURS = {"g", "o", "r"}
PUBLICS = {"usager", "agent", "usager agent"}
NON_AUDITE = "non audité"
# Le public « usagers et agents » se lit sous le nom de l'opérateur, dans la page seulement (pas dans le jeu publié).
SUFFIXE_PUBLIC = {"usager agent": " · usagers et agents"}
VIDE_PUBLIE = "–"   # une valeur vide de taux, de date ou de source s'écrit « – » dans le jeu publié
COLONNES_PUBLIEES = ["service", "operateur", "public", "methode_beta", "transparence_verts", "transparence_cases",
                     "accessibilite_statut", "accessibilite_taux", "perimetre", "date", "source"]

META_DESCRIPTION = ('<meta name="description" content="Une grille commune d\'indicateurs d\'activité pour les services publics en ligne, '
                    'confrontée à {services} services : ce qui est publié, ce qui manque, la fraîcheur des données et le cas des '
                    'produits conçus selon la méthode beta.gouv.fr.">')
META_OG = ('<meta property="og:description" content="{services} services, {colonnes} indicateurs : ce qui est publié et ce qui pourrait '
           'l\'être. Une grille commune et une matrice de ce que l\'État publie vraiment sur l\'usage de ses services en ligne.">')
TITRE_CORRECTIONS = "# Accessibilité des {services} services : relevé et corrections"
TOTAUX_CORRECTIONS = ("- **Totaux de cette version** : {acc_tc} conformes, {acc_pc} partiellement conformes, {acc_nc} non conformes "
                      "(dont {acc_nc_non_audite} faute d'audit), {acc_nd} non trouvés, soit {acc_etablis} services sur {services} "
                      "avec un niveau établi.")

# ---------- nombres en lettres (table de correspondance, orthographe traditionnelle)
_U = "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
_D = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def lettres(n):
    if not 0 <= n <= 100: raise ValueError(f"nombre en lettres hors de la table : {n}")
    if n == 100: return "cent"
    if n < 17: return _U[n]
    if n < 20: return "dix-" + _U[n - 10]
    if n < 70:
        d, u = divmod(n, 10)
        return _D[d] + ("" if u == 0 else " et un" if u == 1 else "-" + _U[u])
    if n < 80: return "soixante" + (" et " if n == 71 else "-") + lettres(n - 60)
    if n == 80: return "quatre-vingts"
    return "quatre-vingt-" + lettres(n - 80)


# ---------- lecture de la source
def lire(racine=RACINE):
    src = Path(racine) / SOURCE
    grille = json.loads((src / "grille.json").read_text(encoding="utf-8"))
    with open(src / "services.csv", encoding="utf-8", newline="") as f:
        services = list(csv.DictReader(f, delimiter=";"))
    with open(src / "notes_cases.csv", encoding="utf-8", newline="") as f:
        notes = list(csv.DictReader(f, delimiter=";"))
    return {"grille": grille["grille"], "colonnes": grille["colonnes"], "services": services, "notes": notes}


def cles(d):
    """Code de chaque colonne de la matrice, tel qu'il nomme les colonnes de services.csv (« serie » pour la série ouverte)."""
    return [c[0] or "serie" for c in d["colonnes"]]


def valider(d):
    """I1 forme et I2 jointures. Liste vide : la source est conforme."""
    e, K = [], cles(d)
    attendues = ["service", "operateur", "public", "methode_beta", *K, "accessibilite_statut", "accessibilite_taux", "perimetre",
                 "date", "source", "fraicheur", "fraicheur_libelle", "fraicheur_nom", "fraicheur_rang"]
    if d["services"] and list(d["services"][0]) != attendues:
        e.append(f"I1 colonnes de services.csv : {list(d['services'][0])} au lieu de {attendues}")
        return e
    noms = [s["service"] for s in d["services"]]
    for n, k in Counter(noms).items():
        if k > 1: e.append(f"I2 service en double : {n} ({k} lignes)")
    rangs = []
    for s in d["services"]:
        n = s["service"]
        if not n.strip(): e.append("I1 service sans nom")
        if None in s or any(v is None for v in s.values()): e.append(f"I1 {n} : nombre de champs différent de l'en-tête")
        if s["public"] not in PUBLICS: e.append(f"I1 {n} : public « {s['public']} » inconnu ({sorted(PUBLICS)})")
        if s["methode_beta"] not in ("0", "1"): e.append(f"I1 {n} : methode_beta « {s['methode_beta']} » (0 ou 1)")
        for k in K:
            if s.get(k) not in CASES: e.append(f"I1 {n} : case {k} « {s.get(k)} » hors de g o r n")
        if s["accessibilite_statut"] not in STATUTS: e.append(f"I1 {n} : statut d'accessibilité « {s['accessibilite_statut']} » hors de TC PC NC ND")
        if not s["fraicheur"]: e.append(f"I2 {n} : service sans fraîcheur")
        elif s["fraicheur"] not in FRAICHEURS: e.append(f"I1 {n} : fraîcheur « {s['fraicheur']} » hors de g o r")
        if s["fraicheur"] and not s["fraicheur_libelle"].strip(): e.append(f"I2 {n} : fraîcheur sans libellé")
        if not re.fullmatch(r"[1-9]\d*", s["fraicheur_rang"] or ""): e.append(f"I1 {n} : fraicheur_rang « {s['fraicheur_rang']} » (entier à partir de 1)")
        else: rangs.append(int(s["fraicheur_rang"]))
        for champ, v in s.items():
            if v and "</" in v: e.append(f"I1 {n} : « </ » dans {champ} (fermerait le bloc de script)")
    if rangs and sorted(rangs) != list(range(1, len(d["services"]) + 1)):
        e.append(f"I1 fraicheur_rang : les rangs doivent aller de 1 à {len(d['services'])}, une fois chacun")
    vus = set()
    for x in d["notes"]:
        if x["service"] not in noms: e.append(f"I2 note pour un service inexistant : {x['service']}")
        if x["indicateur"] not in K: e.append(f"I2 note de {x['service']} : indicateur « {x['indicateur']} » inconnu ({K})")
        if (x["service"], x["indicateur"]) in vus: e.append(f"I2 deux notes pour {x['service']} / {x['indicateur']}")
        vus.add((x["service"], x["indicateur"]))
        if not (x.get("note") or "").strip(): e.append(f"I1 note vide : {x['service']} / {x['indicateur']}")
    return e


def taux(t):
    m = re.fullmatch(r"(\d+(?:,\d+)?)\s*%", t.strip())
    return float(m.group(1).replace(",", ".")) if m else None


def alertes_i3(d):
    """I3 cohérence statut / taux (TC = 100 %, NC < 50 % ou non audité, PC entre les deux) : alerte, jamais blocage."""
    a = []
    for s in d["services"]:
        st, brut = s["accessibilite_statut"], s["accessibilite_taux"].strip()
        if st == "ND": continue
        if brut == NON_AUDITE:
            if st != "NC": a.append(f"{s['service']} : déclaré {st}, mais « non audité »")
            continue
        t = taux(brut)
        if t is None: a.append(f"{s['service']} : {st} sans taux lisible (« {brut} »)"); continue
        ok = {"TC": t == 100, "PC": 50 <= t < 100, "NC": t < 50}[st]
        if not ok: a.append(f"{s['service']} : déclaré {st} à {s['accessibilite_taux']}")
    return a


# ---------- comptes
def comptes(d):
    K, S = cles(d), d["services"]
    cases = [s[k] for s in S for k in K]
    beta = [s for s in S if s["methode_beta"] == "1"]
    autres = [s for s in S if s["methode_beta"] != "1"]

    def pct(groupe):
        c = [s[k] for s in groupe for k in K if s[k] != "n"]
        return int(100 * c.count("g") / len(c) + 0.5) if c else 0
    st = Counter(s["accessibilite_statut"] for s in S)
    return {
        "grille": sum(1 for r in d["grille"] if len(r) > 2), "colonnes": len(d["colonnes"]), "services": len(S),
        "beta": len(beta), "hors_beta": len(autres), "cases": len(cases), "verts": cases.count("g"), "rouges": cases.count("r"),
        "frais": sum(1 for s in S if s["fraicheur"] == "g"), "pct_verts_beta": pct(beta), "pct_verts_autres": pct(autres),
        "acc_tc": st["TC"], "acc_pc": st["PC"], "acc_nc": st["NC"], "acc_nd": st["ND"], "acc_etablis": st["TC"] + st["PC"] + st["NC"],
        "acc_nc_non_audite": sum(1 for s in S if s["accessibilite_statut"] == "NC" and s["accessibilite_taux"].strip() == NON_AUDITE),
    }


# ---------- sorties
def js(v, compact=True):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":") if compact else None)


def bloc_donnees(d):
    K = cles(d)
    svc = [[s["service"], s["operateur"] + SUFFIXE_PUBLIC.get(s["public"], ""), s["public"], int(s["methode_beta"]),
            " ".join(s[k] for k in K)] for s in d["services"]]
    acc = {s["service"]: [s["accessibilite_statut"], s["accessibilite_taux"], s["perimetre"], s["date"], s["source"]] for s in d["services"]}
    note = {}
    for x in d["notes"]:
        note.setdefault(x["service"], {})[str(K.index(x["indicateur"]))] = x["note"]
    note = {n: dict(sorted(v.items(), key=lambda kv: int(kv[0]))) for n, v in note.items()}   # services dans l'ordre du fichier
    fresh = [[s["fraicheur"], s["fraicheur_nom"] or s["service"], s["fraicheur_libelle"]]
             for s in sorted(d["services"], key=lambda s: int(s["fraicheur_rang"]))]
    lignes = lambda L: "[\n" + ",\n".join("  " + js(r) for r in L) + "\n]"
    return "\n".join([
        DEBUT, "<script>",
        "// Produit par scripts/sync_indicateurs.py depuis donnees/indicateurs/ : ne pas modifier à la main.",
        "// Grille : code, indicateur, définition, groupe",
        f"const GRID = {lignes(d['grille'])};",
        f"const COLS = {js(d['colonnes'])};",
        "// Matrice : service, opérateur, public, méthode beta, cases (g vert, o orange, r rouge, n sans objet)",
        f"const SVC = {lignes(svc)};",
        "// Accessibilité : statut (TC conforme, PC partiel, NC non conforme, ND non trouvé), taux, périmètre, date, source.",
        "// N'entrent pas dans les totaux de la matrice.",
        f"const ACC = {js(acc, False)};",
        "// Notes par case : origine d'un orange (annuel, image, ponctuel), affichées au survol",
        f"const NOTE = {js(note, False)};",
        "// Fraîcheur : couleur, service, âge de la donnée (ordre d'affichage : fraicheur_rang)",
        f"const FRESH = {lignes(fresh)};",
        "</script>", FIN])


def valeur(c, cle, forme):
    if cle not in c: raise KeyError(cle)
    v = c[cle]
    if forme == "lettres": return lettres(v)
    if forme == "Lettres": w = lettres(v); return w[0].upper() + w[1:]
    return str(v)


def page(texte, d, c):
    if texte.count(DEBUT) != 1 or texte.count(FIN) != 1:
        raise SystemExit(f"{PAGE} : marqueurs {DEBUT} / {FIN} absents ou en double")
    texte = re.sub(re.escape(DEBUT) + ".*?" + re.escape(FIN), lambda m: bloc_donnees(d), texte, count=1, flags=re.S)
    inconnues = [m.group(1) for m in MARQUE.finditer(texte) if m.group(1) not in c]
    if inconnues: raise SystemExit(f"{PAGE} : clés inconnues dans les marqueurs : {sorted(set(inconnues))} (connues : {sorted(c)})")
    texte = MARQUE.sub(lambda m: f"<!--i:{m.group(1)}{':' + m.group(2) if m.group(2) else ''}-->{valeur(c, m.group(1), m.group(2))}<!--/i-->", texte)
    for motif, gabarit in ((r'<meta name="description" content="[^"]*">', META_DESCRIPTION), (r'<meta property="og:description" content="[^"]*">', META_OG)):
        if len(re.findall(motif, texte)) != 1: raise SystemExit(f"{PAGE} : balise {motif[:30]}… absente ou en double")
        texte = re.sub(motif, lambda m: gabarit.format(**c), texte, count=1)
    return texte


def csv_publie(d):
    K = cles(d)
    o = io.StringIO()
    w = csv.writer(o, delimiter=";", lineterminator="\r\n")
    w.writerow(COLONNES_PUBLIEES)
    for s in d["services"]:
        cases = [s[k] for k in K]
        v = lambda champ: s[champ] if s[champ].strip() else VIDE_PUBLIE
        w.writerow([s["service"], s["operateur"], s["public"], s["methode_beta"], cases.count("g"), sum(1 for x in cases if x != "n"),
                    s["accessibilite_statut"], v("accessibilite_taux"), s["perimetre"], v("date"), v("source")])
    return "﻿" + o.getvalue()


def ressources(texte, c):
    motif = re.compile(r'("url": "' + re.escape(PAGE) + r'"[^\n]*?"description": "[^"\n]*?confrontée à )\d+( services)')
    if len(motif.findall(texte)) != 1: raise SystemExit(f"{RESSOURCES} : description de {PAGE} sans « confrontée à N services »")
    return motif.sub(lambda m: f"{m.group(1)}{c['services']}{m.group(2)}", texte)


def corrections(texte, c):
    L = texte.split("\n")
    t = [i for i, l in enumerate(L) if l.startswith("# Accessibilité des ")]
    k = [i for i, l in enumerate(L) if l.startswith("- **Totaux de cette version** :")]
    if len(t) != 1 or len(k) != 1: raise SystemExit(f"{CORRECTIONS} : titre ou ligne « Totaux de cette version » absent ou en double")
    L[t[0]], L[k[0]] = TITRE_CORRECTIONS.format(**c), TOTAUX_CORRECTIONS.format(**c)
    return "\n".join(L)


# ---------- I4 : aucun chiffre recopié hors des zones produites
_MOTS = sorted({lettres(n) for n in range(0, 101)} | {lettres(n).capitalize() for n in range(0, 101)}, key=len, reverse=True)
_NB = r"(?:\d+|" + "|".join(re.escape(m) for m in _MOTS) + r")"
RESIDUS = [re.compile(_NB + p) for p in (
    r"\s+(?:grands\s+)?services\b", r"\s+produits\b", r"\s+cases\b", r"\s+points\s+verts", r",?\s+\d+\s+rouges", r"\s+rouges\b",
    r"\s+(?:partiellement\s+|non\s+)?conformes\b", r"\s+non\s+trouvés", r"\s+faute\s+d'audit", r"\s+indicateurs\s+clés",
    r"\s*/\s*\d+\s+services", r"\s+autres\b(?=\s*[,.:;)])", r"\s+indicateurs\s+attendus", r"\s*%\s+de\s+cases\s+vertes",
    r"\s*%\s+pour\s+les\b")]
# Chiffres qui ne sont pas des décomptes de la source, avec leur raison.
EXCEPTIONS_I4 = {"280 services": "réseau beta.gouv.fr (« des 280 services du réseau »), chiffre externe",
                 "cinq services": "mention datée d'un ajout (« cinq services de la Caisse des Dépôts ajoutés le 18 décembre 2026 »), texte éditorial"}


def residus(html):
    """Chiffres de services, cases, verts, rouges ou statuts restés en dur hors des zones produites."""
    t = re.sub(re.escape(DEBUT) + ".*?" + re.escape(FIN), " ", html, flags=re.S)
    t = MARQUE.sub("#", t)
    t = re.sub(r'<meta (?:name="description"|property="og:description") content="[^"]*">', " ", t)
    t = re.sub(r"<script>.*?</script>", " ", t, flags=re.S)
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))
    vus = []
    for r in RESIDUS:
        vus += [m.group(0) for m in r.finditer(t) if m.group(0) not in EXCEPTIONS_I4]
    return vus


def sorties(racine=RACINE, d=None):
    """{chemin relatif : (contenu actuel, contenu produit)} pour chaque sortie."""
    racine = Path(racine)
    d = d or lire(racine)
    c = comptes(d)
    lu = lambda rel: (racine / rel).read_bytes().decode("utf-8")
    out = {}
    out[PAGE] = (lu(PAGE), page(lu(PAGE), d, c))
    out[CSV_PUBLIE] = (lu(CSV_PUBLIE), csv_publie(d))
    out[RESSOURCES] = (lu(RESSOURCES), ressources(lu(RESSOURCES), c))
    out[CORRECTIONS] = (lu(CORRECTIONS), corrections(lu(CORRECTIONS), c))
    return out


def main(argv=None, racine=RACINE):
    argv = sys.argv[1:] if argv is None else argv
    verifier = "--check" in argv
    d = lire(racine)
    erreurs = valider(d)
    if erreurs:
        print("\n".join(erreurs)); print(f"Source {SOURCE} : {len(erreurs)} erreur(s), rien n'est écrit."); return 1
    for a in alertes_i3(d):
        print(f"ALERTE I3 (non bloquante, le statut déclaré fait foi) : {a}")
    ecarts = []
    for rel, (avant, apres) in sorties(racine, d).items():
        if avant != apres:
            ecarts.append(rel)
            if not verifier: (Path(racine) / rel).write_bytes(apres.encode("utf-8"))
    html = (Path(racine) / PAGE).read_text(encoding="utf-8") if not verifier else sorties(racine, d)[PAGE][0]
    res = residus(html)
    for e in ecarts: print(("à mettre à jour : " if verifier else "écrit : ") + e)
    for r in res: print(f"I4 chiffre écrit en dur hors des zones produites : « {r} »")
    c = comptes(d)
    if (verifier and ecarts) or res: return 1
    print(f"Indicateurs : {c['services']} services ({c['hors_beta']} hors méthode beta, {c['beta']} beta), {c['cases']} cases, "
          f"{c['verts']} vertes, {c['rouges']} rouges ; {', '.join(ecarts) if ecarts else 'aucun écart'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
