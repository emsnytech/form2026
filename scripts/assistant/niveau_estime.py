#!/usr/bin/env python3
"""Niveau estimé et gains des démarches en attente d'enrichissement (consigne « niveau estimé et gains », décembre 2026).

    from niveau_estime import charger, regles_admises, niveau_estime, gains_admin, gains_demat
    D = charger()
    admises, mesures = regles_admises(catalogue, D)       # règles à 95 % ou plus (enrichies ET échantillon de 500)
    niveau, regle = niveau_estime(nb_champs, nb_pj, admises, D)   # ("complexe", "R1"), ("simple", "R2") ou (None, None)
    gains_admin(nb_dossiers, D)                          # {"bas", "central", "haut"} : exact, sans niveau
    gains_demat(nb_dossiers, for_individual, niveau, D)  # {"bas", "haut"} : exact si le niveau est connu

Règles, seuil de précision et échantillon : donnees/assistant/niveau_estime.json. Paramètres de gains : lus dans
donnees/gains/parametres_v10.csv (jamais modifié), plus la valeur centrale du gain administration (8,96 €, France Stratégie
2018, tableau 12) ; mêmes formules et même arrondi que le CSV v10 (reproduit au centime sur ses 34 185 lignes, test K18).

Le gain usagers du préremplissage (colonne « Gain usagers » de l'explorateur) n'est PAS calculé : scripts/gains_v10.py ne
couvre que les démarches enrichies. Aucune de ces valeurs ne s'écrit dans un champ d'origine (niveau_brut_v7, gain_*_v7) : elles
n'entrent ni dans le mix ni dans les totaux.

    python3 scripts/assistant/niveau_estime.py [--form <dépôt>]
        précision revérifiée et couverture sur les démarches en attente ; aucune écriture.
"""
import argparse, csv, json, sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DEFINITION = RACINE / "donnees" / "assistant" / "niveau_estime.json"
PARAMETRES = RACINE / "donnees" / "gains" / "parametres_v10.csv"
NIVEAUX = ("simple", "modere", "complexe")
CHAMPS_NIVEAU = ["niveau_estime"]
CHAMPS_GAIN_ADMIN = ["gain_admin_bas_calcule", "gain_admin_central_calcule", "gain_admin_haut_calcule"]
CHAMPS_GAIN_DEMAT = ["gain_demat_bas_estime", "gain_demat_haut_estime"]
CHAMPS = CHAMPS_NIVEAU + CHAMPS_GAIN_ADMIN + CHAMPS_GAIN_DEMAT


def _nombres(texte, sep):
    return [float(x.strip().replace(",", ".")) for x in texte.split(sep)]


@lru_cache(maxsize=4)
def charger(definition=str(DEFINITION), parametres=str(PARAMETRES)):
    d = json.loads(Path(definition).read_text(encoding="utf-8"))
    p = {r["parametre"]: r["valeur"] for r in csv.DictReader(open(parametres, encoding="utf-8"), delimiter=";")}
    bas, haut = _nombres(p["cout_traitement_evite_par_dossier_administration"], "à")
    d["_gains"] = {"admin": {"bas": bas, "central": d["gains"]["admin_central"], "haut": haut},
                   "minutes_bas": dict(zip(NIVEAUX, _nombres(p["temps_evite_usager_demat_bas"], "/"))),
                   "minutes_haut": dict(zip(NIVEAUX, _nombres(p["temps_evite_usager_demat_haut"], "/"))),
                   "taux": {True: _nombres(p["valeur_heure_particulier"], "/")[0],
                            False: _nombres(p["valeur_heure_personne_morale"], "/")[0]}}
    d["_echantillon"] = frozenset(d["echantillon_500"]["ids"])
    return d


def arrondi(x):
    """Au centime, à l'égal le plus proche sur la valeur flottante (comme numpy.round du CSV v10)."""
    return round(x * 100) / 100


def couvre(regle, nb_champs, nb_pj):
    if nb_champs is None or nb_pj is None: return False
    if regle["id"] == "R1": return nb_pj >= regle["nb_pj_min"]
    if regle["id"] == "R2": return nb_champs + 5 * nb_pj <= regle["score_max"] and nb_champs <= regle["nb_champs_max"]
    raise ValueError(f"règle inconnue : {regle['id']}")


def mesurer(rows, D):
    """{id: {"couvertes", "justes", "precision"}} sur des démarches qui ont le niveau d'origine (cible)."""
    out = {}
    for r in D["regles"]:
        c = [x for x in rows if x.get(D["cible"]) in NIVEAUX and couvre(r, x.get("nb_champs"), x.get("nb_pj"))]
        j = sum(1 for x in c if x[D["cible"]] == r["niveau"])
        out[r["id"]] = {"couvertes": len(c), "justes": j, "precision": round(j / len(c), 4) if c else 0.0}
    return out


def regles_admises(catalogue, D):
    """Règles dont la précision stricte atteint precision_min sur les démarches enrichies du catalogue ET sur l'échantillon
    de 500 ; renvoie (ids admis, mesures). Une règle sous le seuil n'est pas appliquée."""
    enr = [x for x in catalogue if not x.get("enrichissement_en_attente")]
    m = {"enrichies": mesurer(enr, D), "echantillon_500": mesurer([x for x in enr if x["demarche"] in D["_echantillon"]], D)}
    admises = {r["id"] for r in D["regles"]
               if all(m[k][r["id"]]["couvertes"] and m[k][r["id"]]["precision"] >= D["precision_min"] for k in m)}
    return admises, m


def niveau_estime(nb_champs, nb_pj, admises, D):
    for r in D["regles"]:
        if r["id"] in admises and couvre(r, nb_champs, nb_pj): return r["niveau"], r["id"]
    return None, None


def gains_admin(nb_dossiers, D):
    return {k: arrondi(nb_dossiers * v) for k, v in D["_gains"]["admin"].items()}


def gains_demat(nb_dossiers, for_individual, niveau, D):
    if niveau not in NIVEAUX or for_individual is None: return None
    g, t = D["_gains"], D["_gains"]["taux"][bool(for_individual)]
    return {"bas": arrondi(nb_dossiers * g["minutes_bas"][niveau] / 60 * t),
            "haut": arrondi(nb_dossiers * g["minutes_haut"][niveau] / 60 * t)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--form", default=str(RACINE))
    ap.add_argument("--fichier", default=str(RACINE / "donnees" / "assistant" / "codification_nouvelles.json"))
    a = ap.parse_args()
    D = charger()
    cat = [x for k in range(4) for x in json.loads((Path(a.form) / f"app_demarches_{k}.json").read_text(encoding="utf-8"))]
    admises, m = regles_admises(cat, D)
    for k, v in m.items():
        for rid, x in v.items(): print(f"{rid} {k} : {x['justes']}/{x['couvertes']} = {x['precision']:.2%}")
    print(f"Règles admises (seuil {D['precision_min']:.0%}) : {sorted(admises)}")
    F = json.loads(Path(a.fichier).read_text(encoding="utf-8"))
    n, d = Counter(), Counter()
    for x in cat:
        if not x.get("enrichissement_en_attente"): continue
        e = F.get(f"DN-{x['demarche']}", {})
        k = "test" if e.get("demarche_test") else (e.get("niveau_estime") or {}).get("regle") or "aucune"
        n[k] += 1; d[k] += x.get("nb_dossiers") or 0
    for k in sorted(n): print(f"{k} : {n[k]} démarches, {d[k]} dossiers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
