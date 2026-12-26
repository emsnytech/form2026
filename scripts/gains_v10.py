#!/usr/bin/env python3
"""Gains de la dématérialisation, version 10 (décembre 2026) : calcul, propagation et contrôle.

    python3 scripts/gains_v10.py                     # contrôle seul : aucune écriture, bibliothèque standard, lancé en CI
    python3 scripts/gains_v10.py --propager          # récrit, depuis le CSV v10, les gains de app_demarches_*.json,
                                                    # app_organismes_gains.json et les coefficients du simulateur et du compteur
    python3 scripts/gains_v10.py --construire [--form-duckdb …] [--v8 …]
        récrit demarches_gains_v10.csv : demande la commande duckdb et form.duckdb (champs de l'extraction d'activité au
        28/09/2026, hors dépôt). Le CSV v8 est lu dans l'historique git (V8_REF) si --v8 n'est pas donné.

Deux corrections par rapport à la v8, toutes deux du 26 décembre 2026 :
1. le préremplissage (version 9, d'où les colonnes *_v9, inchangées depuis) ;
2. l'étape « Ressaisir son identité » (0,5 min) retirée de l'hypothèse haute (version 10) : ce temps était déjà compté dans le
   préremplissage. Les temps hauts passent de 9,5 / 14,5 / 26,5 à 9 / 14 / 26 minutes.

Ce que la plateforme remplit vraiment, par dossier :
- identité, personne morale : 6 informations (60 s), moins celles que le formulaire redemande ensuite ;
- identité, particulier : 3 informations (30 s), pour la part des usagers passant par FranceConnect (30 ou 60 %) ;
- champs Siret, RNA, RNF et annuaire de l'éducation : les informations ramenées par la source ;
- champ Adresse : code postal et commune.
Une information vaut 10 s, moitié moins si le champ est facultatif. Le réalisé est plafonné à la durée du formulaire.
Les champs que la v8 comptait comme réalisés parce qu'une API pourrait les fournir passent dans le potentiel, hors total.
Le détail par démarche est dans le CSV (colonnes *_s_v9) : le contrôle refait donc tous les montants sans form.duckdb.

Contrôles : GV1 montants par démarche refaits depuis les secondes ; GV2 totaux égaux aux montants validés ; GV3 catalogue et
organismes égaux au CSV ; GV4 coefficients du simulateur et du compteur ; GV5 textes de la note, de la notice, de l'accueil,
du compteur et de l'exemple d'agent-public.html ; GV6 plus aucun ancien montant hors des passages de correction ; GV7 cas faux : le contrôle voit une erreur ;
GV8 (--copie-de-travail <JSON>, et à chaque mise à jour mensuelle) : la copie de travail porte les gains du CSV ; GV9 minutes et
rapports avec la mise en place : temps_par_etape.csv, parametres_v10.csv et cout_horaire_sensibilite.csv égaux au calcul.
"""
import argparse, csv, io, json, re, subprocess, sys, tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CSV_GAINS = RACINE / "donnees/gains/demarches_gains_v10.csv"
HYP = RACINE / "donnees/hypotheses"
SQL = RACINE / "scripts/gains/preremplissage_v9.sql"
V8_REF = "6cc313e:donnees/gains/demarches_gains_v8.csv"
TAUX = {True: 7.28, False: 44.70}
ADMIN = {"bas": 6.79, "central": 8.96, "haut": 10.70}
DEMAT = {"bas": {"simple": 2, "modere": 4, "complexe": 8}, "haut": {"simple": 9, "modere": 14, "complexe": 26}}
NIVEAUX = ("simple", "modere", "complexe")
COUT = 18220327 * 1600000 / 4300000
# montants validés par l'auteur le 26 décembre 2026 (euros)
VALIDES = {"realise_30": 6274608, "realise_60": 6499984, "potentiel": 5584743, "bas": 160030395, "haut": 305327799}
# limites chiffrées, au plus (rapport du 26 décembre 2026) : champs reliés et adresse face à « remplir un PDF » (refait par GV5) ;
# étapes sur les pièces comptées dans des démarches sans champ de pièce (form.duckdb, hors dépôt) : joindre (bas et haut), relances (haut)
LIMITES = {"relies": 1785237, "sans_piece_bas": 1425326, "sans_piece_relances": 1197136, "dossiers_sans_piece": 2140348}
# mise en place : jours par démarche et par niveau ; 7 h par jour ; traitement seul, mélange B / A par niveau (cout_horaire_sensibilite.csv)
JOURS = {"bas": (.5, 2.5, 7.5), "centre": (1, 5, 15), "haut": (4.2, 9.1, 20)}
HB, HA = 479 * 4.92278 / 151.67, 610 * 4.92278 / 151.67   # indices de mi-carrière : milieu des grilles B (366 à 592) et A (390 à 830)
TRAITEMENT = (.7 * HB + .3 * HA, .5 * HB + .5 * HA, .3 * HB + .7 * HA)
COLONNES = ["demarche", "titre", "organisme", "for_individual", "niveau_brut", "duree_estimee_totale_s_v7",
            "identite_s_v9", "identite_redemandee_s_v9", "champs_relies_s_v9", "adresse_s_v9",
            "duree_realise_s_v9_30", "duree_realise_s_v9_60", "duree_potentiel_s_v9", "ratio_realise_v9_30", "ratio_realise_v9_60",
            "nb_dossiers", "gain_admin_bas", "gain_admin_central", "gain_admin_haut",
            "gain_usagers_realise_v9_30", "gain_usagers_realise_v9_60", "gain_usagers_potentiel_v9",
            "gain_usagers_demat_bas", "gain_usagers_demat_haut", "gain_total_bas", "gain_total_haut"]
APP = {"duree_realise_s_30": "duree_realise_s_v9_30", "duree_realise_s_60": "duree_realise_s_v9_60",
       "ratio_realise_30": "ratio_realise_v9_30", "ratio_realise_60": "ratio_realise_v9_60",
       "gain_usagers_realise_30": "gain_usagers_realise_v9_30", "gain_usagers_realise_60": "gain_usagers_realise_v9_60",
       "gain_usagers_potentiel_v7": "gain_usagers_potentiel_v9", "gain_usagers_demat_haut_v7": "gain_usagers_demat_haut"}
ORG = {"gain_usagers_30": "gain_usagers_realise_v9_30", "gain_usagers_60": "gain_usagers_realise_v9_60",
       "gain_potentiel": "gain_usagers_potentiel_v9"}


def lignes(texte): return list(csv.DictReader(io.StringIO(texte)))
def f(x): return float(x or 0)
def pp(r): return r["for_individual"] == "True"
def centime(x): return round(x * 100) / 100   # même arrondi que niveau_estime.py et que les colonnes de la version 8


def realise(r, part):
    """Secondes évitées par dossier, plafonnées à la durée du formulaire."""
    identite = f(r["identite_s_v9"]) * (part if pp(r) else 1) - f(r["identite_redemandee_s_v9"])
    return min(f(r["duree_estimee_totale_s_v7"]), identite + f(r["champs_relies_s_v9"]) + f(r["adresse_s_v9"]))


def montants(r):
    """Tous les montants d'une démarche, non arrondis, depuis ses secondes, ses dossiers et son niveau."""
    nd = f(r["nb_dossiers"]); e = nd * TAUX[pp(r)] / 3600
    r30, r60 = realise(r, .3), realise(r, .6)
    demat = {k: nd * DEMAT[k][r["niveau_brut"]] / 60 * TAUX[pp(r)] for k in DEMAT}
    tot = f(r["duree_estimee_totale_s_v7"])
    return {"duree_realise_s_v9_30": r30, "duree_realise_s_v9_60": r60,
            "ratio_realise_v9_30": r30 / tot if tot else 0, "ratio_realise_v9_60": r60 / tot if tot else 0,
            "gain_admin_bas": nd * ADMIN["bas"], "gain_admin_central": nd * ADMIN["central"], "gain_admin_haut": nd * ADMIN["haut"],
            "gain_usagers_realise_v9_30": r30 * e, "gain_usagers_realise_v9_60": r60 * e,
            "gain_usagers_potentiel_v9": f(r["duree_potentiel_s_v9"]) * e,
            "gain_usagers_demat_bas": demat["bas"], "gain_usagers_demat_haut": demat["haut"],
            "gain_total_bas": nd * ADMIN["bas"] + demat["bas"] + r30 * e, "gain_total_haut": nd * ADMIN["haut"] + demat["haut"] + r60 * e}


def construire(form, v8):
    texte = Path(v8).read_text(encoding="utf-8") if v8 else subprocess.run(
        ["git", "show", V8_REF], cwd=RACINE, capture_output=True, check=True).stdout.decode()
    with tempfile.TemporaryDirectory() as d:
        p8, sortie = Path(d, "v8.csv"), Path(d, "secondes.csv")
        p8.write_text(texte, encoding="utf-8")
        sql = (f"ATTACH '{form}' AS f (READ_ONLY);\nCREATE TEMP VIEW csv AS SELECT * FROM read_csv('{p8}',header=true,sample_size=-1);\n"
               + SQL.read_text(encoding="utf-8").replace("@SORTIE@", str(sortie)))
        subprocess.run(["duckdb", "-bail"], input=sql, text=True, check=True, stdout=subprocess.DEVNULL)
        S = {r["demarche"]: r for r in lignes(sortie.read_text(encoding="utf-8"))}
    with open(CSV_GAINS, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, COLONNES, extrasaction="ignore", lineterminator="\n"); w.writeheader()
        for r in lignes(texte):
            s = S[r["demarche"]]
            r.update(identite_s_v9=f"{f(s['identite']):.0f}", identite_redemandee_s_v9=f"{f(s['redemandee']):.0f}",
                     champs_relies_s_v9=f(s["champs"]), adresse_s_v9=f(s["adresse"]),
                     duree_potentiel_s_v9=round(f(r["duree_potentiel_s_v6"]) + f(s["potentiel_ajoute"]), 4))
            m = montants(r)
            for k in COLONNES:
                if k == "gain_usagers_demat_haut": r[k] = centime(m[k])
                elif k in m and not k.startswith(("gain_admin", "gain_usagers_demat")): r[k] = round(m[k], 2)
            w.writerow(r)
    print(f"écrit : {CSV_GAINS.relative_to(RACINE)}")


def coefficients(G):
    """€ par dossier, par niveau : {niveau: {"pp": {30, 60}, "pm", "pot_pp", "pot_pm"}}."""
    def moy(l, k): return round(sum(f(r[k]) for r in l) / sum(f(r["nb_dossiers"]) for r in l), 4)
    out = {}
    for n in NIVEAUX:
        a, b = [r for r in G if r["niveau_brut"] == n and pp(r)], [r for r in G if r["niveau_brut"] == n and not pp(r)]
        out[n] = {"pp30": moy(a, "gain_usagers_realise_v9_30"), "pp60": moy(a, "gain_usagers_realise_v9_60"), "pm": moy(b, "gain_usagers_realise_v9_30"),
                  "pot_pp": moy(a, "gain_usagers_potentiel_v9"), "pot_pm": moy(b, "gain_usagers_potentiel_v9")}
    return out


def blocs(C):
    """Lignes de paramètres attendues dans le simulateur et le compteur."""
    q = lambda x: f"{x:.4f}"
    pre = ",\n".join(f"    {n}:{{pp:{{30:{q(C[n]['pp30'])},60:{q(C[n]['pp60'])}}}, pm:{q(C[n]['pm'])}}}" for n in NIVEAUX)
    pot = ", ".join(f"{n}:{{pp:{q(C[n]['pot_pp'])},pm:{q(C[n]['pot_pm'])}}}" for n in NIVEAUX)
    cpt = ",".join(f"{n}:[{q(C[n]['pp30'])},{q(C[n]['pm'])}]" for n in NIVEAUX)
    return {"simulateur-gains-dematerialisation.html": [(r"(?<=FranceConnect\n)    simple:\{pp.*?(?=\n  \};)", pre), (r"var POT = \{.*?\};", f"var POT = {{{pot}}};")],
            "compteur-roi.html": [(r"pre:\{simple.*?\},", f"pre:{{{cpt}}},")]}


def catalogue(): return [(RACINE / f"app_demarches_{i}.json") for i in range(4)]


def estime_haut(x): return centime(x["nb_dossiers"] * DEMAT["haut"][x["niveau_estime"]] / 60 * TAUX[bool(x["for_individual"])])


def propager(G, copie=None):
    P = {int(r["demarche"]): r for r in G}
    def ecrire(p, d): p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8"); print("écrit :", p.name)
    for p in [Path(copie).expanduser()] if copie else catalogue():
        d = json.loads(p.read_text(encoding="utf-8"))
        for x in d:
            if x.get("gain_usagers_realise_30") is None: continue
            for a, b in APP.items(): x[a] = f(P[x["demarche"]][b])
        for x in d:   # démarches en attente : gain de dématérialisation estimé, mêmes minutes
            if x.get("gain_demat_haut_estime") is not None: x["gain_demat_haut_estime"] = estime_haut(x)
        ecrire(p, d)
    if copie: return
    p = RACINE / "donnees/assistant/codification_nouvelles.json"; E = {f"DN-{x['demarche']}": x for q in catalogue() for x in json.loads(q.read_text(encoding="utf-8"))}
    d = json.loads(p.read_text(encoding="utf-8"))
    for i, v in d.items():
        if "gain_demat_haut_estime" in v: v["gain_demat_haut_estime"]["valeur"] = E[i]["gain_demat_haut_estime"]
    p.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()) + "\n}\n", encoding="utf-8")
    print("écrit :", p.name)
    p = RACINE / "app_organismes_gains.json"; d = json.loads(p.read_text(encoding="utf-8"))
    for l in d.values():
        for x in l:
            for a, b in ORG.items(): x[a] = round(f(P[x["demarche"]][b]))
    ecrire(p, d)
    for nom, rs in blocs(coefficients(G)).items():
        p = RACINE / nom; t = p.read_text(encoding="utf-8")
        for motif, neuf in rs:
            t, n = re.subn(motif, lambda m: neuf, t, count=1, flags=re.S)
            if n != 1: sys.exit(f"{nom} : bloc de coefficients introuvable")
        p.write_text(t, encoding="utf-8"); print("écrit :", nom)


def ecarts(G):
    """GV1 : lignes dont un montant ne se refait pas depuis les secondes."""
    out = []
    for r in G:
        for k, v in montants(r).items():
            if abs(f(r[k]) - v) > .0101: out.append((r["demarche"], k, r[k], round(v, 3)))
    return out


def totaux(G):
    s = lambda k: sum(f(r[k]) for r in G)
    return {"realise_30": s("gain_usagers_realise_v9_30"), "realise_60": s("gain_usagers_realise_v9_60"),
            "potentiel": s("gain_usagers_potentiel_v9"), "bas": s("gain_total_bas"), "haut": s("gain_total_haut"),
            "coef": coefficients(G)["simple"], "admin_bas": s("gain_admin_bas"), "admin_haut": s("gain_admin_haut")}


def ecarts_fichiers(G, cat, org):
    """GV3 : montants du catalogue et des organismes différents du CSV."""
    P = {int(r["demarche"]): r for r in G}
    out = [(x["demarche"], a) for x in cat if x.get("gain_usagers_realise_30") is not None
           for a, b in APP.items() if x["demarche"] not in P or x.get(a) != f(P[x["demarche"]][b])]
    return out + [(x["demarche"], a) for l in org.values() for x in l
                  for a, b in ORG.items() if x["demarche"] not in P or x.get(a) != round(f(P[x["demarche"]][b]))]


def ecarts_copie(G, cat):
    """GV8 : gains de la copie de travail (<carto>/app/app_demarches.json) différents du CSV, ou absents. La mise à jour
    mensuelle recopie ce fichier dans le catalogue publié : update_demarches_catalog.py s'arrête s'il reste un écart."""
    P = {int(r["demarche"]) for r in G}
    sans = [(x["demarche"], "gains absents") for x in cat if x["demarche"] in P and x.get("gain_usagers_realise_30") is None]
    return ecarts_fichiers(G, cat, {}) + sans


def mise_en_place(G):
    """Rapport gains / coûts quand le temps de mise en place des services est imputé à la plateforme : {scénario: valeurs}."""
    n = [sum(r["niveau_brut"] == k for r in G) for k in NIVEAUX]; T = totaux(G); out = {}
    for nom, taux in [("coefficient 1,5", [1.5 * t for t in TRAITEMENT]), ("coefficient 2,0", [2 * t for t in TRAITEMENT]),
                      ("valorisation retenue (44,70 €/h)", [44.70] * 3)]:
        c = {k: sum(a * j * t * 7 for a, j, t in zip(n, v, taux)) for k, v in JOURS.items()}
        out[nom] = {"mise_en_place_bas_MEUR": c["bas"] / 1e6, "mise_en_place_centre_MEUR": c["centre"] / 1e6, "mise_en_place_haut_MEUR": c["haut"] / 1e6,
                    "rapport_gains_couts_min": T["bas"] / (COUT + c["haut"]), "rapport_gains_couts_max": T["haut"] / (COUT + c["bas"]),
                    "rapport_apparie_bas": T["bas"] / (COUT + c["bas"]), "rapport_apparie_haut": T["haut"] / (COUT + c["haut"])}
    return out


def ecarts_hypotheses(G, etapes, parametres, sensibilite):
    """GV9 : minutes des étapes et des paramètres, et rapports avec la mise en place, différents du calcul."""
    lire = lambda t: list(csv.DictReader(io.StringIO(t), delimiter=";")); q = lambda x, k: f"{x:.{k}f}".replace(".", ",")
    U = [r for r in lire(etapes) if r["cote"] == "usager"]; out = []
    for i, k in enumerate(("simple_min", "moderee_min", "complexe_min")):
        s = sum(f(r[k]) for r in U if ":" not in r["etape"]); h = next(f(r[k]) for r in U if r["etape"].startswith("Haut"))
        if not s == h == DEMAT["haut"][NIVEAUX[i]]: out.append(("temps_par_etape.csv", k, s, h))
    p = next(r["valeur"] for r in lire(parametres) if r["parametre"] == "temps_evite_usager_demat_haut")
    if p != " / ".join(str(DEMAT["haut"][n]) for n in NIVEAUX): out.append(("parametres_v10.csv", p))
    L = {r["scenario"]: r for r in lire(sensibilite)}
    return out + [(s, k, L[s][k], q(x, 1 if "MEUR" in k else 2)) for s, v in mise_en_place(G).items() for k, x in v.items() if L[s][k] != q(x, 1 if "MEUR" in k else 2)]


def coefficients_absents(G, textes):
    """GV4 : lignes de coefficients attendues et absentes des pages."""
    return [(nom, neuf[:60]) for nom, rs in blocs(coefficients(G)).items() for _, neuf in rs if neuf not in textes[nom]]


def exemple(c):
    """Exemple d'agent-public.html (5 000 dossiers simples, 66 % de particuliers, 30 % de FranceConnect), formules du simulateur."""
    k = lambda x: round(x / 1000); heure = .66 * TAUX[True] + .34 * TAUX[False]; pre = 5000 * (.66 * c["pp30"] + .34 * c["pm"])
    b, h = [5000 * DEMAT[s]["simple"] / 60 * heure for s in ("bas", "haut")]; tb, th = 5000 * ADMIN["bas"] + b + pre, 5000 * ADMIN["haut"] + h + pre
    cout = 5000 * 1600000 / 4300000
    return [f"{k(b)} k€ à {k(h)} k€", f"{k(tb)} k€ à {k(th)} k€ par an", f"{round(tb / cout)} à {round(th / cout)} € de gains</td>"]


def phrases(T):
    """GV5 : {fichier: textes attendus}, tous écrits depuis les totaux du CSV."""
    m = lambda x: str(round(x / 1e6)); d = lambda x: f"{x / 1e6:.1f}".replace(".", ",")
    total = f"{m(T['bas'])} à {m(T['haut'])} M€"
    us = f"{m(T['bas'] - T['admin_bas'])} à {m(T['haut'] - T['admin_haut'])} M€"
    pre = f"{d(T['realise_30'])} à {d(T['realise_60'])} M€"
    piece = LIMITES["sans_piece_bas"]; haut = piece + LIMITES["sans_piece_relances"]
    limites = [f"{d(LIMITES['relies'])} M€ au plus", f"{LIMITES['dossiers_sans_piece'] / 1e6:.2f} millions de dossiers".replace(".", ","), f"{d(piece)} M€ au plus en bas",
               f"{d(haut)} M€ au plus en haut", f"{m(T['bas'] - piece)} à {m(T['haut'] - LIMITES['relies'] - haut)} M€"]
    fois = f"{round(T['bas'] / COUT)} à {round(T['haut'] / COUT)}"
    return {"note/index.html": [f"<b>{total} de gains cumulés</b>", f"<dd>{total}</dd>", f"<dd>{us}</dd>", f"<dd>{fois} €</dd>", f"<b>{pre}</b>",
                                f"<b>{us}</b>", f"<b>{total}</b>", f"<b>{fois} €</b>", f"<b>{d(T['potentiel'])} M€</b>", *limites],
            "compteur-roi.html": [f"({fois} fois à la référence 2025)", f"1 € investi, {fois} € de gains"],
            "index.html": [f"<b>{total}</b>"], "agent-public.html": ["paramètres version 10", *exemple(T["coef"])],
            "donnees/gains/LISEZMOI_gains.md": [f"préremplissage {pre}", f"**total {d(T['bas'])} à {d(T['haut'])} M€**", f"hors total : {d(T['potentiel'])} M€", *limites]}


# anciens montants (versions 7 à 9) : seulement dans un passage de correction
ANCIENS = re.compile(r"161 à 309|161-309|160 à 308|160,5 à 308,8|160,0 à 308,3|37 à 114|36 à 113|24 à 46|6,8 à 7,1|3,6 M€ du cumul|1,2 à 6,3|"
                     r"9[.,]5 / 14[.,]5|14[.,]5 et 26[.,]5|modere:14\.5|gains_v[89]\b|parametres_v[89]\b|commit 9b42086|[Pp]aramètres (?:des gains : )?v(?:ersion )?[89]\b")
CORRECTION = {"note/index.html": (r'id="correction">', r"Aller plus loin"), "donnees/gains/LISEZMOI_gains.md": (r"## Correction du 26", r"## Date et version")}


def anciens(nom, t):
    """GV6 : anciens montants ou anciens fichiers cités hors du passage de correction."""
    if nom in CORRECTION:
        a, b = CORRECTION[nom]; t = re.sub(f"{a}.*?{b}", "", t, count=1, flags=re.S)
    return ANCIENS.findall(t)


def publies():
    """Textes suivis par git où un ancien montant pourrait rester : pages, notices, scripts (grands jeux de données exclus)."""
    l = subprocess.run(["git", "ls-files", "-z", "--", "*.html", "*.md", "*.py", "*.sh", "*.json", "*.yml"], cwd=RACINE, capture_output=True, check=True).stdout.decode().split("\0")
    exclus = re.compile(r"^(champs_shards/|app_|donnees/assistant/(?!niveau_estime)|artefact/|scripts/gains_v10\.py$)")
    return [x for x in l if x and not exclus.match(x) and (RACINE / x).is_file()]


def controle(G):
    echecs = []
    def verifie(nom, ok, detail=""):
        print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
        if not ok: echecs.append(nom)
    lire = lambda n: (RACINE / n).read_text(encoding="utf-8")
    T = totaux(G)
    e = ecarts(G); verifie(f"GV1 montants refaits depuis les secondes, au centime ({len(G)} démarches)", not e, f"{len(e)} écarts, {e[:3]}")
    e = {k: round(T[k] - v, 2) for k, v in VALIDES.items() if abs(T[k] - v) > 20}
    verifie("GV2 totaux égaux aux montants validés le 26 décembre 2026 (à 20 € près : lignes arrondies au centime)", not e, str(e))
    cat = [x for p in catalogue() for x in json.loads(p.read_text(encoding="utf-8"))]; org = json.loads(lire("app_organismes_gains.json"))
    e = ecarts_fichiers(G, cat, org); verifie("GV3 catalogue et gains par organisme égaux au CSV", not e, f"{len(e)} écarts, {e[:3]}")
    pages = {n: lire(n) for n in blocs(coefficients(G))}
    e = coefficients_absents(G, pages); verifie("GV4 coefficients du simulateur et du compteur égaux au CSV", not e, str(e))
    e = [(n, x) for n, l in phrases(T).items() for x in l if x not in lire(n)]
    verifie("GV5 montants écrits dans la note, le compteur, l'accueil et la notice égaux au CSV", not e, str(e))
    e = [(n, a[:2]) for n in publies() if (a := anciens(n, lire(n)))]
    verifie("GV6 aucun ancien montant hors des passages de correction", not e, str(e[:8]))
    etapes, par, sens = (HYP / "temps_par_etape.csv").read_text(encoding="utf-8"), lire("donnees/gains/parametres_v10.csv"), (HYP / "cout_horaire_sensibilite.csv").read_text(encoding="utf-8")
    e = ecarts_hypotheses(G, etapes, par, sens); verifie("GV9 minutes par étape et rapports avec la mise en place égaux au calcul", not e, str(e[:4]))
    relies = sum(min(f(r["champs_relies_s_v9"]) + f(r["adresse_s_v9"]), 60 * {"simple": 3, "modere": 5, "complexe": 10}[r["niveau_brut"]]) * f(r["nb_dossiers"]) * TAUX[pp(r)] / 3600 for r in G)
    verifie("GV9 bis limite « remplissage et champs reliés » refaite depuis les secondes", abs(relies - LIMITES["relies"]) < 20, f"{relies:.0f}")
    # GV7 cas faux : chaque contrôle doit voir l'erreur qu'on lui montre
    i = next(i for i, r in enumerate(G) if f(r["champs_relies_s_v9"]) and f(r["nb_dossiers"]) > 100)
    faux = G[:i] + [dict(G[i], champs_relies_s_v9=f(G[i]["champs_relies_s_v9"]) + 10)] + G[i + 1:]
    x = next(x for x in cat if x.get("gain_usagers_realise_30"))
    vus = {"GV1": bool(ecarts(faux)), "GV3": bool(ecarts_fichiers(G, [dict(x, gain_usagers_realise_30=x["gain_usagers_realise_30"] + 1)], {})),
           "GV8": bool(ecarts_copie(G, [dict(x, gain_usagers_realise_30=x["gain_usagers_realise_30"] + 1)])) and bool(ecarts_copie(G, [dict(x, gain_usagers_realise_30=None)])),
           "GV4": bool(coefficients_absents(G, {n: t.replace("0.0399", "0.0409") for n, t in pages.items()})),
           "GV5": phrases(T)["index.html"][0] not in "<b>160 à 308 M€</b>",
           "GV6": bool(anciens("note/index.html", lire("note/index.html") + "160 à 308 M€")),
           "GV9": bool(ecarts_hypotheses(G, etapes + "usager;Ressaisir son identité;0.5;0.5;0.5;x\n", par, sens)) and bool(ecarts_hypotheses(G, etapes, par, sens.replace("3,25", "2,84")))}
    verifie("GV7 cas faux vus par GV1, GV3, GV4, GV5, GV6, GV8 et GV9", all(vus.values()), str(vus))
    print(f"\n{len(echecs)} échec(s)" if echecs else "\ngains v10 : tout est conforme")
    return 1 if echecs else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--construire", action="store_true"); ap.add_argument("--propager", action="store_true")
    ap.add_argument("--form-duckdb", default=str(Path.home() / "Documents/cartographie/form.duckdb"), help="base des champs de l'extraction")
    ap.add_argument("--v8", help="CSV v8 (défaut : lu dans l'historique git)")
    ap.add_argument("--copie-de-travail", metavar="JSON", help="seul : contrôle les gains de ce catalogue ; avec --propager : met à jour ce seul catalogue "
                    "(<carto>/app/app_demarches.json, d'où part la mise à jour mensuelle), rien d'autre")
    A = ap.parse_args()
    if A.construire: construire(A.form_duckdb, A.v8)
    G = lignes(CSV_GAINS.read_text(encoding="utf-8"))
    if A.propager: propager(G, A.copie_de_travail)
    if A.construire or A.propager: sys.exit(0)
    if A.copie_de_travail:
        e = ecarts_copie(G, json.loads(Path(A.copie_de_travail).expanduser().read_text(encoding="utf-8")))
        print("OK      GV8 copie de travail : gains égaux au CSV v10" if not e else f"ÉCHEC   GV8 copie de travail : {len(e)} écarts, {e[:3]}")
        sys.exit(1 if e else 0)
    sys.exit(controle(G))
