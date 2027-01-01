#!/usr/bin/env python3
"""Tests de la colonne « Démarches nationales » (selections.colonne_nationale) et contrôles de propriété des fichiers de
l'accueil (plus_demandees.json, a_la_une.json).

    python3 scripts/assistant/test_selections.py                    # fichiers du dépôt, comparés à origin/main
    python3 scripts/assistant/test_selections.py --avant <dossier>   # comparés aux fichiers d'un dossier (rejeu)
    python3 scripts/assistant/test_selections.py --donnees <dossier> # contrôler d'autres fichiers (rejeu, mutation)

Contrôles de propriété (consigne du 1er décembre 2026), une phrase par ligne avec l'identifiant et le titre en cause :
- P1 aucune démarche ni fiche n'apparaît deux fois dans une même liste (colonne nationale, colonne Démarche Numérique, chaque
  liste de candidates, « À la une » retenues et suivantes ensemble) ;
- P2 tout identifiant cité existe dans l'index (l'index ne garde que les démarches en ligne : une démarche close en est sortie) ;
- P3 une ligne affichée dont les dossiers baissent de plus de 30 % d'une mise à jour à l'autre : échec si ses variantes sont
  les mêmes (baisse inexpliquée), alerte sinon, avec les variantes sorties et la raison (sortie de l'index, ou publiée
  depuis plus de 30 jours) ;
- P4 chaque épinglage de l'éditeur retrouve encore une ligne ;
- P6 plus_demandees.json garde ses candidates nationales (selections.py s'arrête plutôt que de les vider) ;
- P5 chaque fiche imposée par l'éditeur (editeur.fiche_imposee) vise une démarche candidate, existe dans l'index, porte sa
  raison et n'est imposée qu'une fois.
"""
import argparse, json, re, sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from selections import colonne_nationale, SOCLE_NATIONAL, n_, garde_candidates_nationales  # noqa: E402
from test_donnees import lire_avant  # noqa: E402

D = Path(__file__).resolve().parents[2] / "donnees" / "assistant"
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--ref", default="origin/main"); ap.add_argument("--avant"); ap.add_argument("--donnees", default=str(D))
A = ap.parse_args()
DS = Path(A.donnees).expanduser()
echecs = 0


def verifie(nom, ok, detail=""):
    global echecs
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail else ""))
    echecs += 0 if ok else 1


def alerte(nom, detail=""):
    print("ALERTE  " + nom + (f" — {detail}" if detail else ""))


socle = [{"titre": "A", "ids": ["SP-R1"]}, {"titre": "B", "ids": ["SP-R2"]}, {"titre": "C", "ids": ["SP-R3"]}, {"titre": "D", "ids": ["SP-R4"]}]
ajout = {"titre": "Listes", "ids": ["SP-R16396"], "fiche": "SP-F1367", "position": 1, "jusqua": "2027-03-13", "raison": "r"}
ed = {"epingle": [], "exclu": ["SP-R1"], "etiquette": {}, "ajout": [ajout]}

l, s = colonne_nationale(socle, ed, "2027-03-13")
verifie("S1 editeur.ajout en 1re position jusqu'à sa date jusqua (incluse)", [x["titre"] for x in l] == ["Listes", "B", "C"] and not s,
        " | ".join(x["titre"] for x in l))
l, s = colonne_nationale(socle, ed, "2027-03-14")
verifie("S2 jusqua passée : la ligne sort, la ligne du socle suivante prend la place, la sortie est signalée",
        [x["titre"] for x in l] == ["B", "C", "D"] and [a["titre"] for a in s] == ["Listes"], " | ".join(x["titre"] for x in l))
verifie("S3 editeur.exclu écarte une ligne nationale par son id", all(x["titre"] != "A" for x in colonne_nationale(socle, ed, "2026-11-23")[0]))
verifie("S4 la ligne affichée ne garde ni position, ni jusqua, ni raison", set(colonne_nationale(socle, ed, "2026-11-23")[0][0]) <= {"titre", "ids", "fiche"})

remp = {**ajout, "remplace": "A"}
ed2 = {"epingle": [], "exclu": [], "etiquette": {}, "ajout": [remp]}
verifie("S7 « remplace » écarte la ligne tant que l'ajout est actif", [x["titre"] for x in colonne_nationale(socle, ed2, "2027-03-13")[0]] == ["Listes", "B", "C"])
verifie("S8 l'ajout sorti, la ligne remplacée revient d'elle-même", [x["titre"] for x in colonne_nationale(socle, ed2, "2027-03-14")[0]] == ["A", "B", "C"])

# Le vrai socle et les vrais choix de l'éditeur
pd = json.loads((DS / "plus_demandees.json").read_text(encoding="utf-8"))
verifie("S9 le socle national garde au moins 2 lignes de réserve", len(SOCLE_NATIONAL) >= 5, f"{len(SOCLE_NATIONAL)} lignes")
l, s = colonne_nationale(SOCLE_NATIONAL, pd["editeur"], "2026-11-23")
verifie("S10 au 23 novembre 2026 : listes électorales en tête, sans l'attestation de droits",
        len(l) == 3 and l[0]["ids"] == ["SP-R16396"] and all("SP-R49811" not in x["ids"] for x in l), " | ".join(x["titre"] for x in l))
l, s = colonne_nationale(SOCLE_NATIONAL, pd["editeur"], "2027-03-14")
verifie("S11 au 14 mars 2027 : 3 lignes, dont l'attestation de droits", len(l) == 3 and any("SP-R49811" in x["ids"] for x in l),
        " | ".join(x["titre"] for x in l))
verifie("S12 selections.py s'arrête (garde_candidates_nationales) plutôt que de vider les candidates nationales ; rien à dire s'il en reste ou s'il n'y en avait pas",
        garde_candidates_nationales({"candidates_nationales": [{"nom": "x"}]}, []) is not None
        and garde_candidates_nationales({"candidates_nationales": [{"nom": "x"}]}, [{"nom": "y"}]) is None
        and garde_candidates_nationales({}, []) is None)

# Fichiers publiés : une proposition d'actualité n'entre dans la colonne que validée (editeur.ajout ou editeur.epingle).
an = json.loads((DS / "actualite_nationales.json").read_text(encoding="utf-8")) if (DS / "actualite_nationales.json").exists() else json.loads((D / "actualite_nationales.json").read_text(encoding="utf-8"))
valides = {i for a in pd["editeur"].get("ajout", []) for i in a["ids"]}
colonne = {i for x in pd["nationales"] for i in x["ids"]}
non_valides = [p for p in an["propositions"] if set(p["ids"]) & colonne and not set(p["ids"]) <= valides]
verifie(f"S5 aucune des {len(an['propositions'])} propositions d'actualité non validées n'est dans la colonne", not non_valides,
        " | ".join(p["titre"] for p in non_valides))
for a in pd["editeur"].get("ajout", []):
    verifie(f"S6 editeur.ajout « {a['titre']} » porte position, jusqua et raison",
            a.get("position") in (1, 2, 3) and len(a.get("jusqua", "")) == 10 and bool(a.get("raison")), json.dumps({k: a.get(k) for k in ("position", "jusqua")}))

# ---------- Contrôles de propriété des fichiers de l'accueil
ix = {r["id"]: r for r in json.loads((DS / "index.json" if (DS / "index.json").exists() else D / "index.json").read_text(encoding="utf-8"))}
au = json.loads((DS / "a_la_une.json").read_text(encoding="utf-8"))
titre = lambda i: f"{i} « {(ix[i]['t'] if i in ix else '?')[:60]} »"

listes = {"colonne nationale (plus_demandees.json)": [i for x in pd["nationales"] for i in x["ids"]],
          "colonne Démarche Numérique (plus_demandees.json)": [i for x in pd["demarche_numerique"] for i in x["ids"]],
          "fiches proposées des candidates nationales (plus_demandees.json)": [x["fiche_proposee"] for x in pd.get("candidates_nationales", []) if x.get("fiche_proposee")],
          "« À la une », retenues et suivantes (a_la_une.json)": [i for x in au["retenues"] + au["suivantes"] for i in x["ids"]]}
for nom, l in listes.items():
    doubles = sorted({i for i in l if l.count(i) > 1})
    verifie(f"P1 aucun identifiant deux fois dans la liste {nom}", not doubles, " ; ".join(f"{titre(i)} ({l.count(i)} fois)" for i in doubles))

cites = {i for l in listes.values() for i in l} | {x["fiche"] for x in pd["nationales"] if x.get("fiche")} \
    | {i for a in pd["editeur"].get("ajout", []) for i in a["ids"] + ([a["fiche"]] if a.get("fiche") else [])}
absents = sorted(i for i in cites if i not in ix)
verifie(f"P2 les {len(cites)} identifiants cités par l'accueil existent dans l'index (en ligne)", not absents, " ; ".join(absents[:10]))

# P3 : baisse des dossiers d'une ligne affichée.
fen = 30
for fichier, cle_l, cur, prev in (("plus_demandees.json", "demarche_numerique", pd, lire_avant("plus_demandees.json", A.avant, A.ref)),
                                   ("a_la_une.json", "retenues", au, lire_avant("a_la_une.json", A.avant, A.ref))):
    if not prev:
        print(f"        P3 {fichier} : pas de version précédente lisible, comparaison sautée"); continue
    avant = {x["cle"]: x for x in prev.get(cle_l, [])}
    for x in cur[cle_l]:
        p = avant.get(x["cle"])
        if not p or not p.get("dossiers") or x.get("dossiers", 0) >= 0.7 * p["dossiers"]:
            verifie(f"P3 {fichier} « {x['titre'][:60]} » : dossiers sans baisse de plus de 30 %", True); continue
        b = 100 * (p["dossiers"] - x["dossiers"]) / p["dossiers"]
        sorties = [i for i in p["ids"] if i not in x["ids"]]
        if not sorties:
            verifie(f"P3 {fichier} « {x['titre'][:60]} » : dossiers sans baisse de plus de 30 %", False,
                    f"{p['dossiers']} → {x['dossiers']} (−{b:.0f} %) avec les mêmes variantes : baisse inexpliquée"); continue
        d_ref = date.fromisoformat(cur.get("date", date.today().isoformat()))
        raison = lambda i: ("sortie de l'index (close ou dépubliée)" if i not in ix else
                            f"publiée le {ix[i].get('dp')}, plus de {fen} jours avant le {d_ref.isoformat()}" if ix[i].get("dp") and (d_ref - date.fromisoformat(ix[i]["dp"])).days > fen
                            else "toujours en ligne et récente : regroupement ou classement à vérifier")
        alerte(f"P3 {fichier} « {x['titre'][:60]} » : {p['dossiers']} → {x['dossiers']} dossiers (−{b:.0f} %), {len(p['ids'])} → {len(x['ids'])} variantes",
               "variantes sorties : " + " ; ".join(f"{titre(i) if i in ix else i} : {raison(i)}" for i in sorties)
               + (f" ; entrées : {', '.join(i for i in x['ids'] if i not in p['ids'])}" if any(i not in p["ids"] for i in x["ids"]) else ""))

for fichier, d, lignes, champ in (("plus_demandees.json", pd, pd.get("candidates_demarche_numerique", []) + pd["demarche_numerique"], "cle"),
                                  ("a_la_une.json", au, au["retenues"] + au["suivantes"], "cle")):
    for m in d["editeur"].get("epingle", []):
        # Numéro (« DN-140542 ») : cette démarche-là, parmi les lignes retenues ; cas faux, la même sélection sans elle.
        if re.fullmatch(r"DN-\d+", m):
            vue = lambda l: any(m in x["ids"] for x in l)
            verifie(f"P4 {fichier} : la démarche épinglée {m} est retenue ; cas faux (ligne retirée) vu", vue(d["retenues"]) and not vue([x for x in d["retenues"] if m not in x["ids"]]),
                    "" if vue(d["retenues"]) else "absente des lignes retenues : démarche close ?")
            continue
        ok = any(all(w in x[champ] for w in n_(m).split()) for x in lignes)
        verifie(f"P4 {fichier} : l'épinglage « {m} » de l'éditeur retrouve une ligne", ok, "" if ok else "aucune ligne ne contient ces mots : démarche close ou renommée ?")

# P5 : fiches imposées par l'éditeur (editeur.fiche_imposee).
noms_cand = {x["nom"] for x in pd.get("candidates_nationales", [])}
imp = pd["editeur"].get("fiche_imposee", {})
for nom, v in imp.items():
    pb = ([] if nom in noms_cand else ["démarche absente des candidates de l'Observatoire (nom changé ?)"]) \
        + ([] if v.get("fiche") in ix else [f"fiche {v.get('fiche')} absente de l'index"]) + ([] if (v.get("raison") or "").strip() else ["raison manquante"]) \
        + ([f"fiche {v.get('fiche')} imposée aussi à une autre démarche"] if [w.get("fiche") for w in imp.values()].count(v.get("fiche")) > 1 else [])
    verifie(f"P5 fiche imposée à « {nom[:50]} » : {titre(v.get('fiche', '?'))}, en ligne, avec sa raison, sans doublon", not pb, "; ".join(pb))

# P6 : les candidates nationales ne sont jamais vidées (relecture de l'éditeur du 6 décembre 2026).
verifie(f"P6 plus_demandees.json garde ses candidates nationales ({len(pd.get('candidates_nationales', []))})", bool(pd.get("candidates_nationales")),
        "" if pd.get("candidates_nationales") else "liste vide : selections.py lancé sans --observatoire ?")

print("\nSélections de l'accueil : " + ("tous les tests passent." if not echecs else f"{echecs} échec(s)."))
sys.exit(1 if echecs else 0)
