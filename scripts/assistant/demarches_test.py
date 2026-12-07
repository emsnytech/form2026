#!/usr/bin/env python3
"""Démarches de test : la définition unique (consigne du 7 décembre 2026).

    from demarches_test import est_demarche_test
    v = est_demarche_test(titre, organisme, dossiers, etat, ident="DN-123")
    v["test"]     -> True si la démarche est écartée (test certain, ou confirmé par l'éditeur)
    v["verdict"]  -> "test" | "revue" (certain mais >= seuil de dossiers, à présenter un par un) | "douteux" | "protegee" | "non"
    v["motif"]    -> identifiant du motif, de la protection ou de la décision (« editeur »)

Motifs, protections, seuil et décisions de l'éditeur : donnees/assistant/demarches_test.json (versionné, lisible). Ce module
n'en contient aucun : build_index.py, codification_regles.py et codification_catalogue.py l'importent ; l'explorateur lit le
champ demarche_test que codification_catalogue.py reporte dans le catalogue.

    python3 scripts/assistant/demarches_test.py [--catalogue <dépôt>] [--tsv <fichier>]
        inventaire sur app_demarches_0..3.json, aucune écriture hors --tsv.
"""
import argparse, json, re, sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
DEFINITION = RACINE / "donnees" / "assistant" / "demarches_test.json"


@lru_cache(maxsize=4)
def charger(chemin=str(DEFINITION)):
    d = json.loads(Path(chemin).read_text(encoding="utf-8"))
    comp = lambda l: [(m["id"], m.get("niveau"), re.compile(m["motif"], re.I), m.get("revue_au_dela_du_seuil", True)) for m in l]
    norm = lambda l: {str(x["id"] if isinstance(x, dict) else x).replace("DN-", "") for x in l}
    return {"seuil": d["seuil_revue_dossiers"], "protections": comp(d["protections"]), "motifs": comp(d["motifs"]),
            "confirmes": norm(d["tests_confirmes"]), "vraies": norm(d["vraies_demarches"])}


def est_demarche_test(titre, organisme=None, dossiers=None, etat=None, ident=None, definition=str(DEFINITION)):
    D = charger(definition)
    t = re.sub(r"\s+", " ", titre or "").strip()
    i = str(ident).replace("DN-", "") if ident is not None else None
    if i in D["confirmes"]: return {"test": True, "verdict": "test", "motif": "editeur", "niveau": "editeur"}
    if i in D["vraies"]: return {"test": False, "verdict": "non", "motif": "editeur", "niveau": "editeur"}
    prot = next((pid for pid, _, r, _ in D["protections"] if r.search(t)), None)
    certains = [(mid, rv) for mid, niv, r, rv in D["motifs"] if niv == "certain" and r.search(t)]
    douteux = [mid for mid, niv, r, _ in D["motifs"] if niv == "douteux" and r.search(t)]
    if prot:
        forts = [m for m, _ in certains if not m.startswith("mot_")]   # marqueur indépendant du mot « test » (qualif, préprod…)
        if forts: return {"test": False, "verdict": "douteux", "motif": f"{forts[0]} + {prot}", "niveau": "douteux"}
        return {"test": False, "verdict": "protegee", "motif": prot, "niveau": "protegee"}
    if certains:
        sans_seuil = [m for m, rv in certains if not rv]
        if sans_seuil: return {"test": True, "verdict": "test", "motif": sans_seuil[0], "niveau": "certain"}
        if (dossiers or 0) >= D["seuil"]:
            return {"test": False, "verdict": "revue", "motif": certains[0][0], "niveau": "certain"}
        return {"test": True, "verdict": "test", "motif": certains[0][0], "niveau": "certain"}
    if douteux: return {"test": False, "verdict": "douteux", "motif": douteux[0], "niveau": "douteux"}
    return {"test": False, "verdict": "non", "motif": None, "niveau": None}


def catalogue(depot):
    return [x for k in range(4) for x in json.loads((Path(depot) / f"app_demarches_{k}.json").read_text(encoding="utf-8"))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalogue", default=str(RACINE))
    ap.add_argument("--tsv")
    a = ap.parse_args()
    c = Counter(); lignes = []
    for x in catalogue(a.catalogue):
        v = est_demarche_test(x["titre"], x.get("organisme"), x.get("nb_dossiers"), x.get("etat"), x["demarche"])
        if v["verdict"] == "non": continue
        statut = "attente" if x.get("enrichissement_en_attente") else "enrichie"
        c[(v["verdict"], statut)] += 1
        lignes.append([f"DN-{x['demarche']}", v["verdict"], v["motif"], statut, x.get("etat"), x.get("nb_dossiers") or 0,
                       x["titre"], x.get("organisme") or ""])
    for k in sorted(c): print(*k, c[k])
    if a.tsv:
        Path(a.tsv).write_text("\n".join("\t".join(map(str, l)) for l in lignes) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
