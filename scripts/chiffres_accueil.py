#!/usr/bin/env python3
"""Chiffres du bandeau de l'accueil : un seul fichier, donnees/chiffres-accueil.json, lu par scripts/sync_accueil.py.

Trois jeux, nommés et datés, jamais mélangés :
- « descriptif » : démarches et dossiers du descriptif des démarches publiées (data.gouv.fr), par état (publiées, closes,
  dépubliées), lus dans le slim le plus récent de <carto>/assistant/ (slim_AAAAMMJJ.jsonl, écrit chaque semaine par
  maj.py --etage collecte ; lignes [numéro, état, date, dossiers, …]). La date est celle du nom du fichier. L'open data est
  compté tel quel, démarches de test comprises, comme le catalogue (décision de la PR #139). Les fiches ministères gardent
  leur propre extraction (21 octobre 2026) : ce bloc ne s'y compare plus ;
- « gains » : démarches, dossiers et fourchette de gains de donnees/gains/demarches_gains_v10.csv ; date d'activité lue dans
  donnees/gains/LISEZMOI_gains.md (jamais recalculés ici) ;
- « charge » : deux constats de la note sur les gains (section 5, « Où se loge la charge », données du hackathon de 2024),
  lus dans le PDF publié de la note (pdftotext).
Aucun chiffre n'est écrit à la main : le script s'arrête si une source manque, si le slim a plus de 14 jours ou si une
phrase de la note a changé.

    python3 scripts/chiffres_accueil.py [--carto ~/Documents/cartographie] [--aujourdhui AAAA-MM-JJ] [--check]
        --check : n'écrit rien, code 1 si le fichier n'est pas à jour.
"""
import argparse, csv, datetime as dt, json, os, re, subprocess, sys, collections as C
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SORTIE = ROOT / "donnees/chiffres-accueil.json"
AGE_MAX = 14   # jours : au-delà, le slim est périmé (maj.py --etage collecte le refait chaque semaine)
ETATS = ("publiee", "close", "depubliee")
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--carto", default=os.environ.get("FORM2026_CARTOGRAPHIE", str(Path.home() / "Documents/cartographie")))
ap.add_argument("--aujourdhui", default=dt.date.today().isoformat(), help="date de référence de l'âge du slim (tests)")
ap.add_argument("--sortie", default=str(SORTIE))
ap.add_argument("--check", action="store_true")
A = ap.parse_args()
SORTIE = Path(A.sortie)


def slim_recent(carto):
    l = sorted(Path(carto, "assistant").glob("slim_[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].jsonl"))
    if not l: sys.exit(f"ARRÊT : aucun slim_AAAAMMJJ.jsonl dans {carto}/assistant/ : lancer d'abord python3 scripts/maj.py --etage collecte")
    m = re.fullmatch(r"slim_(\d{4})(\d{2})(\d{2})\.jsonl", l[-1].name)
    return l[-1], dt.date(int(m[1]), int(m[2]), int(m[3]))


slim, jour = slim_recent(A.carto)
age = (dt.date.fromisoformat(A.aujourdhui) - jour).days
if age > AGE_MAX:
    sys.exit(f"ARRÊT : {slim.name} a {age} jours (plus de {AGE_MAX}) : descriptif périmé, chiffres non repris ; "
             f"lancer python3 scripts/maj.py --etage collecte")
FICHES = json.load(open(ROOT / "donnees/fiches-ministeres/methode/scripts/config_interieur.json", encoding="utf-8"))["date_extraction"]
etats, dossiers = C.Counter(), C.Counter()
for l in open(slim, encoding="utf-8"):
    r = json.loads(l); etats[r[1]] += 1; dossiers[r[1]] += r[3] or 0
if set(etats) - set(ETATS): sys.exit(f"ARRÊT : état inconnu dans {slim.name} : {sorted(set(etats) - set(ETATS))}")

G = list(csv.DictReader(open(ROOT / "donnees/gains/demarches_gains_v10.csv", encoding="utf-8")))
s = lambda k: sum(float(x[k] or 0) for x in G)
liz = (ROOT / "donnees/gains/LISEZMOI_gains.md").read_text(encoding="utf-8")
j, m_, a = re.search(r"données d'activité au (\d\d)/(\d\d)/(\d{4})", liz).groups()

pdf = sorted((ROOT / "note").glob("*.pdf"))
assert len(pdf) == 1, "note : un seul PDF attendu"
txt = re.sub(r"\s+", " ", subprocess.run(["pdftotext", str(pdf[0]), "-"], capture_output=True, text=True, check=True).stdout)
m1 = re.search(r"Elles montrent que (\d+) % des dossiers sont déposés le jour même où ils sont commencés", txt)
m2 = re.search(r"passe de (\d+) % pour les démarches demandant une ou deux pièces justificatives à (\d+) % pour celles qui en "
               r"demandent cinq ou plus\. Ces dernières regroupent environ (les trois quarts) des dossiers déposés avec retard", txt)
m3 = re.search(r"Les données du hackathon de (\d{4})", txt)
if not (m1 and m2 and m3): sys.exit("note : phrase de la section 5 introuvable, chiffres de charge non repris")

out = {"_commentaire": "Produit par scripts/chiffres_accueil.py ; lu par scripts/sync_accueil.py. Ne pas modifier à la main.",
       "descriptif": {"date": jour.isoformat(), "fichier": slim.name,
                      "source": "Descriptif des démarches publiées (data.gouv.fr), export hebdomadaire de maj.py (slim le plus récent)",
                      "note": "open data compté tel quel, démarches de test comprises, comme le catalogue (PR #139)",
                      "date_fiches_ministeres": FICHES,
                      "demarches": sum(etats.values()), "dossiers": sum(dossiers.values()),
                      "par_etat": {k: {"demarches": etats[k], "dossiers": dossiers[k]} for k in ETATS}},
       "gains": {"date": f"{a}-{m_}-{j}", "source": "donnees/gains/demarches_gains_v10.csv, paramètres version 10",
                 "demarches": len(G), "dossiers": round(s("nb_dossiers")), "bas": round(s("gain_total_bas")), "haut": round(s("gain_total_haut"))},
       "charge": {"source": f"note/{pdf[0].name}, section 5 « Où se loge la charge »", "donnees": f"hackathon de la plateforme, {m3.group(1)}",
                  "deposes_le_jour_meme_pct": int(m1.group(1)), "differes_1_2_pieces_pct": int(m2.group(1)),
                  "differes_5_pieces_pct": int(m2.group(2)), "part_des_differes_5_pieces": m2.group(3)}}
t = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
if A.check:
    if SORTIE.read_text(encoding="utf-8") != t: sys.exit(f"{SORTIE.relative_to(ROOT)} n'est pas à jour : relancer python3 scripts/chiffres_accueil.py")
    print("à jour")
elif not SORTIE.exists() or SORTIE.read_text(encoding="utf-8") != t:
    SORTIE.write_text(t, encoding="utf-8"); print(f"écrit : {SORTIE.relative_to(ROOT)}")
else:
    print("déjà à jour")
