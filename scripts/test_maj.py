#!/usr/bin/env python3
"""Tests de la chaîne de mise à jour (scripts/maj.py, scripts/compare_maj.py, donnees/assistant/sources.json).

    python3 scripts/test_maj.py

1. Le manifeste est cohérent : chaque script cité existe, chaque date se lit, les seuils validés sont présents.
2. Comparée à elle-même (HEAD), la version actuelle ne donne aucun blocage sur l'index et les contacts. La fraîcheur des
   sources n'est pas testée ici : elle dépend du jour, et ne doit pas faire échouer une PR sans rapport.
3. maj.py --a-sec s'exécute sans rien écrire.
4. Le skill .claude/skills/maj-demarches-form2026/SKILL.md : front matter, commandes citées présentes (avec cas faux) ;
   sur le poste de l'éditeur, la copie de cartographie/.claude/skills/ lui est identique.
"""
import json, re, subprocess, sys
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

# Skill de mise à jour (versionné dans le dépôt ; consigne du 6 décembre 2026)
SKILL = RACINE / ".claude" / "skills" / "maj-demarches-form2026" / "SKILL.md"
COPIE_CARTO = Path.home() / "Documents" / "cartographie" / ".claude" / "skills" / "maj-demarches-form2026" / "SKILL.md"
OBLIGATOIRES = ["scripts/maj.py", "scripts/compare_maj.py", "donnees/assistant/sources.json"]


def defauts_skill(texte):
    """Défauts du skill : front matter, commandes obligatoires citées, chaque scripts/… cité présent dans le dépôt."""
    d = []
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    champs = dict(re.findall(r"^(name|description): (.+)$", m[1], re.M)) if m else {}
    if champs.get("name") != "maj-demarches-form2026": d.append("front matter : name absent ou différent")
    desc = champs.get("description", "")
    if not desc.startswith('"') or not desc.endswith('"') or len(desc) < 80: d.append("front matter : description absente ou mal formée")
    for mot in ("répertoire", "Où faire sa démarche", "référentiels", "hebdomadaire", "mensuelle", "catalogue"):
        if mot not in desc: d.append(f"description : « {mot} » absent")
    for c in OBLIGATOIRES:
        if c not in texte: d.append(f"{c} non cité")
    for s in sorted(set(re.findall(r"(?<![\w/.<])(scripts/[\w/.-]+\.(?:py|js))", texte))):
        if not (RACINE / s).exists(): d.append(f"{s} cité mais absent du dépôt")
    return d


texte = SKILL.read_text(encoding="utf-8") if SKILL.exists() else ""
verifie("S1 le skill existe dans le dépôt (.claude/skills/maj-demarches-form2026/SKILL.md)", bool(texte))
d = defauts_skill(texte)
verifie("S2 front matter valide, maj.py, compare_maj.py et sources.json cités, chaque scripts/… cité existe", not d, " ; ".join(d))
faux = [defauts_skill(texte.replace("scripts/maj.py", "scripts/maj_retire.py")),
        defauts_skill(texte.replace("scripts/compare_maj.py", "compare_maj")),
        defauts_skill(texte.replace("---\nname: maj-demarches-form2026", "---\nnom: maj", 1)),
        defauts_skill(texte + "\n`python3 scripts/assistant/inexistant.py`\n")]
verifie("S3 cas faux : commande retirée, commande inexistante, front matter cassé → le contrôle échoue", all(faux), str([len(f) for f in faux]))
if COPIE_CARTO.exists():   # poste de l'éditeur seulement : la copie de cartographie/ doit rester identique
    verifie("S4 la copie de cartographie/.claude/skills/ est identique (diff)", COPIE_CARTO.read_bytes() == SKILL.read_bytes(),
            f"diff {COPIE_CARTO} {SKILL}")

print("Chaîne de mise à jour : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
