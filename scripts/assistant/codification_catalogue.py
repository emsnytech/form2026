#!/usr/bin/env python3
"""Report du fichier de codification dans le catalogue des démarches (consigne « l'explorateur », partie A, décembre 2026).

    python3 scripts/assistant/codification_catalogue.py [--form <dépôt>] [--carto <carto> | --copie <fichier> | --sans-copie]
                                                        [--fichier donnees/assistant/codification_nouvelles.json] [--a-sec]

Écrit, pour les seules démarches EN ATTENTE d'enrichissement (`enrichissement_en_attente: true`) des quatre parts publiées
app_demarches_0..3.json ET de la copie de travail <carto>/app/app_demarches.json (celle d'où update_demarches_catalog.py
redécoupe les parts), les champs codés de donnees/assistant/codification_nouvelles.json : categorie, a_siret, a_rna,
for_individual, loc_siege_redondante, nb_champs, nb_pj, nb_infos_api_isable, nb_pj_api_isable, region, cerfa_numeros,
fiches_dila, essentielle, ministere.

Marqueur d'état : `enrichissement_en_attente` reste vrai (niveau, typologie, durées et gains ne sont pas codés) ; chaque
démarche reçoit `codification: {champ: source}`, source « regle », « regle M1 » (ministère estimé), « claude_code » ou
« editeur ». L'explorateur s'en sert pour marquer une valeur codée ou estimée ; update_demarches_catalog.py ne touche
jamais un champ qui y figure.

Garde-fous : aucune démarche enrichie n'est modifiée (comparaison champ par champ avant écriture : sinon abandon, rien
d'écrit) ; une démarche du fichier absente du catalogue ou enrichie fait abandonner ; ordre, découpage et format des
fichiers conservés (json.dump, ensure_ascii=False, sans indentation) ; un fichier n'est réécrit que s'il change.
Idempotent : une seconde passe n'écrit rien. Aucun appel réseau.
"""
import argparse, json, os, sys
from collections import Counter
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
FICHIER = RACINE / "donnees" / "assistant" / "codification_nouvelles.json"
CARTO = os.environ.get("FORM2026_CARTOGRAPHIE", str(Path.home() / "Documents/cartographie"))
CHAMPS_CATALOGUE = ["categorie", "a_siret", "a_rna", "for_individual", "loc_siege_redondante", "nb_champs", "nb_pj",
                    "nb_infos_api_isable", "nb_pj_api_isable", "region", "cerfa_numeros", "fiches_dila", "essentielle", "ministere"]
MARQUEUR = "codification"


def marque(champ, v):
    """Source portée par le marqueur : « regle M1 » pour le ministère estimé, sinon la source du fichier."""
    return f"{v['source']} {v['regle']}" if champ == "ministere" and v.get("regle") else v["source"]


def appliquer(cat, F):
    """Reporte F (fichier de codification) dans la liste `cat` (modifiée en place). Renvoie (compteurs, erreurs).
    Les démarches enrichies ne sont jamais lues pour écriture ; une erreur fait abandonner l'appelant."""
    avant = json.dumps([x for x in cat if not x.get("enrichissement_en_attente")], ensure_ascii=False)
    par_id = {x["demarche"]: x for x in cat}
    c, err = Counter(), []
    for ident, e in F.items():
        x = par_id.get(int(ident[3:]))
        if x is None: continue                       # dans une autre part
        if not x.get("enrichissement_en_attente"): err.append(f"{ident} est enrichie : jamais écrite"); continue
        m = {}
        for k in CHAMPS_CATALOGUE:
            v = e.get(k)
            if not v: continue
            c["modifiees"] += x.get(k) != v["valeur"]
            x[k] = v["valeur"]; m[k] = marque(k, v); c[f"{k} / {m[k]}"] += 1
        if m:
            x.pop(MARQUEUR, None); x[MARQUEUR] = m; c["demarches"] += 1
    if json.dumps([x for x in cat if not x.get("enrichissement_en_attente")], ensure_ascii=False) != avant:
        err.append("une démarche enrichie aurait changé")
    return c, err


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--form", default=str(RACINE), help="dépôt (app_demarches_0..3.json)")
    ap.add_argument("--carto", default=CARTO, help="dossier cartographie (copie de travail : <carto>/app/app_demarches.json)")
    ap.add_argument("--copie", help="copie de travail, si elle n'est pas dans <carto>/app/")
    ap.add_argument("--sans-copie", action="store_true", help="n'écrit pas la copie de travail")
    ap.add_argument("--fichier", default=str(FICHIER))
    ap.add_argument("--a-sec", action="store_true", help="calcule et résume, n'écrit rien")
    a = ap.parse_args()
    F = json.loads(Path(a.fichier).read_text(encoding="utf-8"))
    parts = [Path(a.form) / f"app_demarches_{i}.json" for i in range(4)]
    copie = Path(a.copie or Path(a.carto) / "app" / "app_demarches.json")
    fichiers = parts + ([] if a.sans_copie or not copie.exists() else [copie])
    if not a.sans_copie and not copie.exists(): print(f"Copie de travail absente ({copie}) : seules les parts publiées sont écrites.")
    vus, ecrire, total = set(), [], Counter()
    for p in fichiers:
        brut = p.read_text(encoding="utf-8"); cat = json.loads(brut)
        c, err = appliquer(cat, F)
        if err:
            print(f"ABANDON ({p}) : " + " ; ".join(err[:5]) + ". Aucun fichier écrit."); return 1
        if p in parts: vus |= {x["demarche"] for x in cat}; total += c
        nouveau = json.dumps(cat, ensure_ascii=False)
        print(f"{p} : {c['demarches']} démarches codées, {c['modifiees']} valeur(s) changée(s)" + ("" if nouveau != brut else " — inchangé"))
        if nouveau != brut: ecrire.append((p, nouveau))
    absentes = sorted(i for i in F if int(i[3:]) not in vus)
    if absentes:
        print(f"ABANDON : {len(absentes)} démarche(s) du fichier absentes du catalogue ({', '.join(absentes[:5])}). Aucun fichier écrit."); return 1
    for k in sorted(x for x in total if " / " in x): print(f"  {k} : {total[k]}")
    if a.a_sec: print("Aucune écriture (--a-sec)."); return 0
    for p, t in ecrire: p.write_text(t, encoding="utf-8"); print(f"Écrit : {p}")
    if not ecrire: print("Rien à écrire : catalogue déjà à jour.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
