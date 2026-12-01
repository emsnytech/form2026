#!/usr/bin/env python3
"""Tests de la chaîne de mise à jour (scripts/maj.py, scripts/compare_maj.py, donnees/assistant/sources.json).

    python3 scripts/test_maj.py

1. Le manifeste est cohérent : chaque script cité existe, chaque date se lit, les seuils validés sont présents.
2. Comparée à elle-même (HEAD), la version actuelle ne donne aucun blocage sur l'index et les contacts. La fraîcheur des
   sources n'est pas testée ici : elle dépend du jour, et ne doit pas faire échouer une PR sans rapport.
3. maj.py --a-sec s'exécute sans rien écrire.
"""
import json, subprocess, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
from compare_maj import date_source  # noqa: E402

S = json.loads((RACINE / "donnees" / "assistant" / "sources.json").read_text(encoding="utf-8"))
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


scripts = [c[1] if c[0] in ("node", "python3") else c[0] for c in [s.get("commande") for s in S["collecte"] + S["preparation"]] if c] + [c[1] for c in S["controles"]]
absents = [x for x in scripts if not (RACINE / x).exists()]
verifie("M1 chaque script du manifeste existe", not absents, " ".join(absents))
sans_date = [s["id"] for s in S["collecte"] if not date_source(s["date"])]
verifie("M2 la date de chaque source se lit dans le fichier qu'elle produit (ou dans git)", not sans_date, " ".join(sans_date))
SE = S["seuils"]
verifie("M3 seuils validés le 29 novembre 2026 : retirées 1/5 %, ajoutées 3/10 %, dossiers en baisse 1 démarche/1 %, contacts perdus 2/10 %, source 1/2 fois sa fréquence ; total de l’index (1er décembre) : alerte 2 %, blocage 5 % en baisse, 10 % en hausse",
        SE["demarches_retirees_pct"] == {"alerte": 1, "blocage": 5} and SE["demarches_ajoutees_pct"] == {"alerte": 3, "blocage": 10}
        and SE["dossiers_en_baisse"] == {"alerte_demarches": 1, "blocage_pct": 1} and SE["contacts_perdus_pct"] == {"alerte": 2, "blocage": 10}
        and SE["source_non_rafraichie"] == {"alerte_fois_frequence": 1, "blocage_fois_frequence": 2}
        and SE["variation_totale_index_pct"] == {"alerte": 2, "blocage_baisse": 5, "blocage_hausse": 10})
verifie("M4 chaque source a une fréquence connue (ou « à la demande ») et un mode", all((s["frequence"] is None or s["frequence"] in S["frequences_jours"]) and s["mode"] in ("local", "manuel", "actions") for s in S["collecte"]))

r = subprocess.run(["python3", "scripts/compare_maj.py", "--ref", "HEAD", "--sans-mesure", "--json"], cwd=RACINE, capture_output=True, text=True)
try:
    res = json.loads(r.stdout)["controles"]
    bloque = [c for c in res if c["etat"] == "blocage" and not c["controle"].startswith("source :")]
    verifie("M5 comparée à HEAD, aucune perte de démarche, de dossiers ni de contacts", not bloque, json.dumps(bloque, ensure_ascii=False)[:300])
except Exception as e:
    verifie("M5 compare_maj.py --json se lit", False, f"{e} {r.stderr[-300:]}")

avant = subprocess.run(["git", "status", "--porcelain"], cwd=RACINE, capture_output=True, text=True).stdout
r = subprocess.run(["python3", "scripts/maj.py", "--a-sec", "--etage", "collecte"], cwd=RACINE, capture_output=True, text=True)
apres = subprocess.run(["git", "status", "--porcelain"], cwd=RACINE, capture_output=True, text=True).stdout
verifie("M6 maj.py --a-sec n'écrit rien", r.returncode == 0 and avant == apres, r.stderr[-300:])

print("Chaîne de mise à jour : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
