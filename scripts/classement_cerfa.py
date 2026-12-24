#!/usr/bin/env python3
"""Classement CERFA d'explorer.html, produit depuis les fichiers par code (donnees/assistant/cerfa/<code>.json).

Depuis le 23 décembre 2026 (consigne C2, décision 4), les fichiers par code sont la source : chacun porte son analyse
(« analyse.ligne », la ligne du bloc data-cerfa) et, s'il a été examiné, sa décision de classement (« classement.decision »).
Le script LIT les décisions, il ne les décide pas ; il calcule la volumétrie (telechargements_dila.csv), les gains
(gain par téléchargement × téléchargements) et les totaux, puis écrit : le bloc data-cerfa et le résumé d'explorer.html,
la ligne de chaque fichier analysé, le détail du calcul (classement_cerfa_detail.csv) et l'export des décisions
(bloc « statuts » de donnees/gains/classement_cerfa_statuts.json, qui garde aussi le calibrage et le volume d'avant).
Le script est rejouable : relancé, il ne change plus rien.

    python3 scripts/classement_cerfa.py
    python3 scripts/classement_cerfa.py --check   # n'écrit rien, sort en erreur (1) si la page, les fichiers ou l'export s'écartent
    python3 scripts/classement_cerfa.py --check --statuts <fichier>   # contrôle d'autres décisions (cas faux), sans rien écrire

Contrôle CE1 : un formulaire retiré parce qu'il est déjà en ligne (catégorie « en_ligne ») doit porter un motif et
le lien de son équivalent (champ « equivalent » : id, titre, url en https). Sinon le script s'arrête en ÉCHEC.
"""
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "assistant"))
import cerfa_fichiers as CF  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
PAGE = RACINE / "explorer.html"
STATUTS = RACINE / "donnees/gains/classement_cerfa_statuts.json"
SORTIE = RACINE / "donnees/gains/classement_cerfa_detail.csv"
TELECHARGEMENTS = RACINE / "donnees/gains/telechargements_dila.csv"
UNITAIRES = RACINE / "donnees/gains/classement_cerfa_unitaires.json"
RESUME = re.compile(r'(<script type="application/json" id="data-cerfa-resume">)(.*?)(</script>)', re.S)
GAINS = ["gain_admin_bas", "gain_admin_central", "gain_admin_haut", "gain_usagers_demat",
         "gain_usagers_preremplissage_bas", "gain_usagers_preremplissage_central", "gain_usagers_preremplissage_haut"]
TOTAUX = ["total_bas", "total_central", "total_haut"]
# Textes et code de la page qui n'existent que dans explorer.html : leur perte doit faire échouer le contrôle.
PRESENTS = ["cerfaRetire", "CERFA_RESUME", "Un ordre de priorité, pas une mesure", "Un biais de canal", "Téléchargements annuels", "cerfa-retires",
            "surtout un volume en ligne", "Équivalent en ligne"]
ABSENTS = ["Dossiers cumulés", "Volumétrie DILA", "cumul sur la période"]
BLOC = re.compile(r'(<script type="application/json" id="data-cerfa">)(.*?)(</script>)', re.S)


def lire_telechargements():
    """Téléchargements par numéro de Cerfa : somme des versions du fichier DILA."""
    total = {}
    with open(TELECHARGEMENTS, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            total[r["numero"]] = total.get(r["numero"], 0) + int(r["telechargements"])
    return total


def appliquer_volume(c, retenu, unitaires):
    """Calcule les gains d'un formulaire : gain par téléchargement × téléchargements. Rejouable."""
    c["volumetrie_dila"] = retenu or None
    if c["cerfa"] not in unitaires:
        return
    if not retenu:
        for cle in GAINS + TOTAUX:
            c[cle] = None
        return
    for cle in GAINS:
        c[cle] = round(unitaires[c["cerfa"]][cle] * retenu)
    for scenario in ("bas", "central", "haut"):
        c[f"total_{scenario}"] = c[f"gain_admin_{scenario}"] + c["gain_usagers_demat"] + c[f"gain_usagers_preremplissage_{scenario}"]


def concordance(lignes):
    """Part des paires de formulaires rangées dans le même ordre par les téléchargements et par le volume réel."""
    bonnes = total = 0
    for i, x in enumerate(lignes):
        for y in lignes[i + 1:]:
            total += 1
            bonnes += (x["retenu"] - y["retenu"]) * (x["reel"] - y["reel"]) > 0
    return bonnes, total


def controle_en_ligne(statuts):
    """CE1 : chaque retrait « en_ligne » a un motif et le lien de son équivalent."""
    ecarts = []
    for numero, s in statuts.items():
        if s.get("statut") != "retire" or s.get("categorie") != "en_ligne":
            continue
        eq = s.get("equivalent") or {}
        if not (s.get("motif") or "").strip():
            ecarts.append(f"{numero} retiré pour « en_ligne » sans motif")
        if not (str(eq.get("url", "")).startswith("https://") and (eq.get("titre") or "").strip() and (eq.get("id") or "").strip()):
            ecarts.append(f"{numero} retiré pour « en_ligne » sans lien d'équivalent (id, titre, url en https)")
    return ecarts


def main():
    page = PAGE.read_text(encoding="utf-8")
    bloc = BLOC.search(page)
    fichiers, _ = CF.charger()
    analyses = sorted((f["analyse"]["rang_bloc"], c) for c, f in fichiers.items() if "analyse" in f)
    cerfa = [fichiers[c]["analyse"]["ligne"] for _, c in analyses]
    texte_config = STATUTS.read_text(encoding="utf-8")
    config = json.loads(texte_config)
    config["statuts"] = CF.statuts_depuis_fichiers(fichiers)
    if "--statuts" in sys.argv:   # autres décisions, pour un cas faux : contrôle seulement
        config["statuts"] = json.loads(Path(sys.argv[sys.argv.index("--statuts") + 1]).read_text(encoding="utf-8"))["statuts"]
    statuts = config["statuts"]
    ecarts_ce1 = controle_en_ligne(statuts)
    for e in ecarts_ce1:
        print(f"ÉCHEC   CE1 {e}")
    if ecarts_ce1:
        sys.exit(1)
    telech = lire_telechargements()
    par_numero = {c["cerfa"]: c for c in cerfa}

    inconnus = set(statuts) - set(par_numero)
    assert not inconnus, f"statuts sans formulaire : {sorted(inconnus)}"

    unitaires = json.loads(UNITAIRES.read_text(encoding="utf-8"))
    for c in cerfa:
        c.pop("classement", None)
        c.pop("volume_avant_correction", None)
        appliquer_volume(c, telech.get(c["cerfa"].split("*")[0], 0), unitaires)
        s = statuts.get(c["cerfa"])
        if not s:
            continue
        c["classement"] = {k: v for k, v in s.items() if k != "titre_corrige"}
        if "titre_corrige" in s:
            c["titre"] = s["titre_corrige"]

    classes = {c["cerfa"] for c in cerfa if c["total_central"] is not None
               and c.get("classement", {}).get("statut") != "retire"}
    for numero, s in statuts.items():
        parent = s.get("parent_cerfa")
        if parent and s.get("parent_au_classement"):
            assert parent in classes, f"{numero} : parent {parent} absent du classement"
        if parent and s.get("parent_au_classement") is False:
            assert parent not in classes, f"{numero} : parent {parent} présent au classement"

    avec_gain = [c for c in cerfa if c["total_central"] is not None]
    retires = [c for c in avec_gain if c.get("classement", {}).get("statut") == "retire"]
    gardes = [c for c in avec_gain if c.get("classement", {}).get("statut") != "retire"]

    def somme(lignes, cle):
        return sum(c[cle] for c in lignes)

    ES = json.loads(re.search(r'id="data-essentielles">(.*?)</script>', page, re.S).group(1))
    calibrage = []
    for l in config["calibrage"]["lignes"]:
        options = [x for x in ES if x["nom"].startswith(l["observatoire"]) and isinstance(x["volumetrie_totale"], (int, float))]
        # Plusieurs variantes peuvent porter ce début de titre : sauf mention contraire, on garde la plus volumineuse.
        reel = sum(x["volumetrie_totale"] for x in options) if l.get("additionner") else max(x["volumetrie_totale"] for x in options)
        retenu = telech[l["cerfa"]]
        calibrage.append({"nom": l["nom"], "cerfa": l["cerfa"], "reel": int(reel), "retenu": retenu, "rapport": round(retenu / reel, 2)})
    calibrage.sort(key=lambda x: x["rapport"])
    bonnes, paires = concordance(calibrage)
    resume = {"avant": config["volume_publie_avant"], "calibrage": calibrage, "source_calibrage": config["calibrage"]["source"],
              "concordance": [bonnes, paires], "rapport_min": calibrage[0]["rapport"], "rapport_max": calibrage[-1]["rapport"],
              "apres": {t: somme(gardes, f"total_{t}") for t in ("bas", "central", "haut")}, "formulaires": len(gardes)}

    controle = "--check" in sys.argv or "--statuts" in sys.argv   # d'autres décisions ne réécrivent jamais rien
    if not controle:
        with SORTIE.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["rang", "cerfa", "titre", "telechargements_annuels", "total_bas",
                        "total_central", "total_haut", "statut", "categorie", "motif_ou_mention"])
            rang = {c["cerfa"]: i for i, c in enumerate(sorted(gardes, key=lambda c: -c["total_central"]), 1)}
            for c in sorted(cerfa, key=lambda c: -(c["total_central"] or 0)):
                if c["cerfa"] not in unitaires:
                    continue
                s = c.get("classement", {})
                w.writerow([rang.get(c["cerfa"], ""), c["cerfa"], c["titre"], c["volumetrie_dila"] or "", c["total_bas"] or "",
                            c["total_central"] or "", c["total_haut"] or "", s.get("statut", "classe"), s.get("categorie", ""),
                            s.get("motif") or s.get("mention") or ""])

    texte = json.dumps(cerfa, ensure_ascii=False, separators=(",", ":"))
    assert "</script" not in texte.lower()
    page = page[:bloc.start(2)] + texte + page[bloc.end(2):]
    r = json.dumps(resume, ensure_ascii=False, separators=(",", ":"))
    m = RESUME.search(page)
    page = page[:m.start(2)] + r + page[m.end(2):]
    export = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
    a_ecrire = {}
    for _, c in analyses:
        t = json.dumps(fichiers[c], ensure_ascii=False, indent=1) + "\n"
        if t != (CF.DOSSIER / f"{c}.json").read_text(encoding="utf-8"):
            a_ecrire[c] = fichiers[c]
    if controle:
        ecarts = [f"texte absent : {t}" for t in PRESENTS if t not in page] + [f"texte périmé : {t}" for t in ABSENTS if t in page]
        if page != PAGE.read_text(encoding="utf-8"):
            ecarts.append("les données de la page diffèrent de celles recalculées depuis les sources")
        if a_ecrire:
            ecarts.append(f"fichiers par code à recalculer : {sorted(a_ecrire)[:5]}")
        if "--statuts" not in sys.argv and export != texte_config:
            ecarts.append("l'export classement_cerfa_statuts.json diffère des décisions des fichiers par code")
        for e in ecarts:
            print("ÉCART", e)
        print(f"Classement CERFA : {len(ecarts)} écart(s), total central {resume['apres']['central']:,} €.")
        sys.exit(1 if ecarts else 0)
    PAGE.write_text(page, encoding="utf-8")
    for c, f in a_ecrire.items():
        CF.ecrire(c, f)
    STATUTS.write_text(export, encoding="utf-8")
    print(json.dumps({k: v for k, v in resume.items() if k != "calibrage"}, ensure_ascii=False))
    for l in calibrage:
        print(l)
    for i, c in enumerate(sorted(gardes, key=lambda c: -c["total_central"])[:5], 1):
        print(f"  rang {i} : {c['cerfa']} {c['titre'][:60]} — {c['total_central']:,} €")


if __name__ == "__main__":
    main()
