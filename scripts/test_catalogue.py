#!/usr/bin/env python3
"""Tests du catalogue des démarches (scripts/update_demarches_catalog.py) : règle de `a_siret` et `a_rna`.

    python3 scripts/test_catalogue.py                      le script du dépôt
    python3 scripts/test_catalogue.py --script <fichier>   une autre version (cas faux de test_mutations.py)

C1 règle de référence (celle des démarches enrichies) : `a_siret` = 1 si le formulaire a un champ de type Siret, `a_rna` = 1
   s'il a un champ RNA, champs des blocs répétables compris ; trois formulaires (avec SIRET, sans, avec RNA dans un bloc).
C2 le SIRET de l'organisme qui publie (`service.siret`) ne donne jamais `a_siret` = 1 à une démarche nouvelle.
C3 l'extraction jq des types (blocs répétables compris) donne les mêmes types que la lecture en Python.

Sortie : « OK » ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. En CI (controle-fiches.yml).
"""
import argparse, importlib.util, json, shutil, subprocess, sys, tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--script", default=str(RACINE / "scripts" / "update_demarches_catalog.py"))
A = ap.parse_args()
sys.path.insert(0, str(RACINE / "scripts"))   # retirer_contacts
spec = importlib.util.spec_from_file_location("catalogue_teste", A.script)
U = importlib.util.module_from_spec(spec); spec.loader.exec_module(U)
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


def descr(t, enfants=None):
    d = {"__typename": f"{t}ChampDescriptor", "label": t}
    if enfants is not None: d["champDescriptors"] = enfants
    return d


SVC = {"organisme": "Préfecture de test", "typeOrganisme": "service_deconcentre_de_l_etat", "siret": "11000000000000", "departement": "75"}
FORMULAIRES = {   # nom : (champs, (a_siret, a_rna) attendus)
    "avec SIRET": ([descr("HeaderSection"), descr("Siret"), descr("Text")], (1, 0)),
    "sans SIRET ni RNA": ([descr("Text"), descr("Email"), descr("PieceJustificative")], (0, 0)),
    "RNA dans un bloc répétable": ([descr("Text"), descr("Repetition", [descr("Text"), descr("RNA")])], (0, 1)),
}


def entree(champs, n=1):
    return {"id": "x", "state": "publiee", "dossiersCount": 12, "datePublication": "2026-11-02T10:00:00+01:00", "title": f"Démarche de test {n}",
            "demarcheURL": f"https://demarche.numerique.gouv.fr/commencer/test-{n}", "service": SVC, "revision": {"champDescriptors": champs}}


obtenu = {}
for i, (nom, (champs, _)) in enumerate(FORMULAIRES.items()):
    e = entree(champs, i); e["types"] = U.types_champs(champs)
    r = U.nouvelle_demarche(1000 + i, e); obtenu[nom] = (r["a_siret"], r["a_rna"])
mauvais = [f"{n} : {obtenu[n]} au lieu de {att}" for n, (_, att) in FORMULAIRES.items() if obtenu[n] != att]
verifie("C1 a_siret / a_rna : champ Siret / RNA du formulaire, blocs répétables compris (trois formulaires)", not mauvais, " ; ".join(mauvais))
sans = entree(FORMULAIRES["sans SIRET ni RNA"][0]); sans["types"] = U.types_champs(sans["revision"]["champDescriptors"])
r = U.nouvelle_demarche(2000, sans)
verifie("C2 le SIRET de l'organisme ne donne pas a_siret = 1 (formulaire sans champ SIRET)", r["a_siret"] == 0, f"a_siret = {r['a_siret']}")

if shutil.which("jq"):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "export.json"; p.write_text(json.dumps([entree(c, i) for i, (c, _) in enumerate(FORMULAIRES.values())]), encoding="utf-8")
        out = subprocess.run(["jq", "-c", ".[] | {types: (" + U.JQ_TYPES + ")}", str(p)], capture_output=True, text=True)
        jq = [json.loads(l)["types"] for l in out.stdout.splitlines()]
        py = [sorted(set(U.types_champs(c))) for c, _ in FORMULAIRES.values()]
        verifie("C3 l'extraction jq des types égale la lecture Python (blocs répétables compris)", jq == py, f"jq {jq} / python {py} {out.stderr[:200]}")
else:
    print("        C3 non lancé : jq absent")

print("Catalogue : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
