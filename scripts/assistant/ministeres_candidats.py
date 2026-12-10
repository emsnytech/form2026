#!/usr/bin/env python3
"""Proposition de regroupement des ministères déclarés, pour la table éditoriale ministeres.json (consigne « carte des
démarches par département, suite 2 », PR H, étape 1). N'écrit jamais dans ministeres.json : la table est relue et tranchée
par l'éditeur ; ce script ne fait que la proposition, en CSV.

Sources du ministère d'une démarche Démarche Numérique de l'index :
  - le catalogue (app_demarches_*.json, champ « ministere », un par démarche) ;
  - le champ `z` de l'index (ministères déclarés, quand la démarche en déclare plusieurs : « zones » du descriptif).
Une démarche compte pour chacun de ses libellés (union du catalogue et de `z`).

Colonnes : libellé d'origine ; libellé à apostrophe droite remplacée par l'apostrophe typographique (’) ; démarches de
l'index ; dont par `z` ; démarches de « Parcourir » (référentiel services_dn.json) ; proposition (libellé affiché, famille,
groupe « ministère » ou « autre », motif) ; regroupement minimal (variantes d'apostrophe et de casse seulement, à appliquer
sans réponse de l'éditeur). Une ligne finale chiffre les démarches sans ministère, et celles dont l'organisme est une
collectivité territoriale (type_organisme du catalogue) parmi elles.

    python3 scripts/assistant/ministeres_candidats.py [--sortie <csv>]
"""
import argparse, collections, csv, json, os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
D = R / "donnees" / "assistant"

# Proposition (libellé affiché, famille) par libellé normalisé ; la famille réunit les gouvernements successifs.
EDU = ("Éducation nationale, Enseignement supérieur et Recherche", "Éducation, Enseignement supérieur et Recherche")
TE = ("Transition écologique", "Transition écologique, Énergie, Mer et Transports")
TSS = ("Travail, Santé et Solidarités", "Travail, Santé et Solidarités")
SPORTS = ("Sports, Jeunesse et Vie associative", "Sports, Jeunesse et Vie associative")
PROPOSITION = {
    "Ministère de l’Intérieur": ("Intérieur", "Intérieur", "variante d'apostrophe"),
    "Ministère de l’Éducation nationale, de l’Enseignement supérieur et de la Recherche": EDU + ("intitulé du gouvernement actuel",),
    "Ministère de l’Éducation nationale": EDU + ("gouvernement précédent ; variante d'apostrophe",),
    "Ministère de l’Enseignement supérieur et de la Recherche": EDU + ("gouvernement précédent (ministère séparé) ; variante d'apostrophe ; "
                                                                      "variante : garder « Enseignement supérieur et Recherche » à part",),
    "Ministère de la Transition écologique, de la Biodiversité, de la Forêt, de la Mer et de la Pêche": TE + ("intitulé du gouvernement actuel",),
    "Ministère de la Transition écologique": TE + ("gouvernement précédent",),
    "Ministère de la Transition énergétique": TE + ("gouvernement précédent (ministère séparé) ; mêmes services (DREAL, DDT)",),
    "Ministère de la Mer": TE + ("gouvernement précédent (ministère séparé) ; mêmes services (DIRM, DDTM)",),
    "Ministère des Transports": TE + ("gouvernement précédent ; mêmes services (DREAL, DDT, DIR)",),
    "Ministère du Travail, de la Santé, des Solidarités et des Familles": TSS + ("intitulé du gouvernement actuel",),
    "Ministère de la Santé et de la Prévention": TSS + ("gouvernement précédent",),
    "Ministère de la Santé et des Solidarités": TSS + ("gouvernement précédent",),
    "Ministère des Solidarités, de l’Autonomie et des personnes handicapées": TSS + ("gouvernement précédent",),
    "Ministère de l’Agriculture, de l’Agro-alimentaire et de la Souveraineté Alimentaire": ("Agriculture", "Agriculture", "intitulé du gouvernement actuel"),
    "Ministère de l’Agriculture": ("Agriculture", "Agriculture", "gouvernement précédent ; variante d'apostrophe"),
    "Ministère de l’Économie, des Finances et de la Souveraineté industrielle et numérique": ("Économie et Finances", "Économie et Finances", "intitulé du gouvernement actuel"),
    "Ministère de l’Économie et des Finances": ("Économie et Finances", "Économie et Finances", "gouvernement précédent ; variante d'apostrophe"),
    "Ministère des Sports, de la Jeunesse et de la Vie associative": SPORTS + ("intitulé du gouvernement actuel",),
    "Ministère de la Jeunesse et des Sports": SPORTS + ("gouvernement précédent",),
    "Ministère des Sports": SPORTS + ("gouvernement précédent",),
    "Ministère de l’Aménagement du Territoire et de la Décentralisation": ("Aménagement du territoire et Décentralisation", "Aménagement du territoire et Décentralisation",
                                                                         "seul ; variante : le réunir à « Transition écologique » (DDT)"),
    "Ministère de l’Action publique, de la Fonction publique et de la Simplification": ("Fonction publique", "Fonction publique", "seul"),
    "Ministère de la Culture": ("Culture", "Culture", "seul"),
    "Premier ministre": ("Premier ministre", "Premier ministre", "seul"),
    "Ministère des Armées": ("Armées", "Armées", "seul"),
    "Ministère de l’Europe et des Affaires étrangères": ("Europe et Affaires étrangères", "Europe et Affaires étrangères", "seul"),
    "Ministère de la Justice": ("Justice", "Justice", "seul"),
    "Ministère des Outre-mer": ("Outre-mer", "Outre-mer", "seul"),
    "Collectivité territoriale": ("Collectivité territoriale", "Autres déclarations", "pas un ministère : groupe à part"),
    "Autorité indépendante": ("Autorité indépendante", "Autres déclarations", "pas un ministère : groupe à part"),
    "Chambre parlementaire": ("Chambre parlementaire", "Autres déclarations", "pas un ministère : groupe à part"),
    "Autre ministère": ("Autre ministère", "Autres déclarations", "pas un ministère désigné : groupe à part"),
}
AUTRES = {"Collectivité territoriale", "Autorité indépendante", "Chambre parlementaire", "Autre ministère"}


def norm(l): return " ".join(l.replace("'", "’").split())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sortie", default=os.path.expanduser("~/Documents/cartographie/assistant/rapports/carte_departements/ministeres_candidats.csv"))
    a = ap.parse_args()
    cat = {}
    for f in sorted(R.glob("app_demarches_*.json")):
        for x in json.loads(f.read_text(encoding="utf-8")): cat["DN-%s" % x["demarche"]] = x
    ix = [r for r in json.loads((D / "index.json").read_text(encoding="utf-8")) if r.get("k") == "dn"]
    sv = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
    parcourir = {"DN-%s" % d[0] for s in sv["services"] for d in s[7]}
    n, nz, np_ = collections.Counter(), collections.Counter(), collections.Counter()
    sans = sans_p = hors_cat = coll = coll_p = 0
    for r in ix:
        x = cat.get(r["id"]); labs = set(r.get("z") or [])
        if x is None: hors_cat += 1
        elif x.get("ministere"): labs.add(x["ministere"])
        if not labs:
            sans += 1; sans_p += r["id"] in parcourir
            if x is not None and x.get("type_organisme") == "collectivite_territoriale": coll += 1; coll_p += r["id"] in parcourir
        for l in labs:
            n[l] += 1; np_[l] += r["id"] in parcourir
        for l in r.get("z") or []: nz[l] += 1
    inconnus = [l for l in n if norm(l) not in PROPOSITION]
    if inconnus: raise SystemExit(f"libellés sans proposition : {inconnus}")
    lignes = []
    for l in sorted(n, key=lambda l: (norm(l) in AUTRES, PROPOSITION[norm(l)][1], -n[l])):
        aff, fam, motif = PROPOSITION[norm(l)]
        lignes.append([l, norm(l), n[l], nz[l], np_[l], aff, fam, "autre" if norm(l) in AUTRES else "ministère", motif, norm(l)])
    with open(a.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["libelle_origine", "libelle_apostrophe_normalisee", "demarches_index", "dont_par_z", "demarches_parcourir",
                    "proposition_libelle_affiche", "proposition_famille", "groupe", "motif", "regroupement_minimal"])
        w.writerows(lignes)
        w.writerow(["(sans ministère)", "", sans, 0, sans_p, "Non renseigné", "Non renseigné", "autre",
                    f"hors catalogue {hors_cat} ; dont organisme « collectivité territoriale » (type_organisme du catalogue) : {coll} "
                    f"({coll_p} dans « Parcourir »), déductibles en « Collectivité territoriale » si l'éditeur l'accepte", "Non renseigné"])
    print(f"{len(n)} libellés, {len({norm(l) for l in n})} après apostrophe, {len({PROPOSITION[norm(l)][1] for l in n})} familles proposées "
          f"(dont « Autres déclarations ») ; démarches de l'index : {len(ix)}, sans ministère {sans} (hors catalogue {hors_cat}), "
          f"dont collectivité territoriale {coll} → {a.sortie}")


if __name__ == "__main__":
    main()
