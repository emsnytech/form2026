"""Démarches écartées de l'index par l'éditeur (donnees/assistant/exclusions_editeur.json) : liste éditoriale, jamais de
règle automatique (décision du 24 décembre 2026, sur le modèle de portees_corrigees.json). Chaque entrée porte exactement
un identifiant (DN-<n>, ou SP-F<n>, SP-R<n> depuis le 26 décembre 2026), un motif et une date ; toute autre forme (motif de titre, expression, champ en plus) est refusée.
Lu par build_index.py ; contrôlé par X1 et X2 de test_donnees.py."""
import json, re
from pathlib import Path

FICHIER = Path(__file__).resolve().parents[2] / "donnees" / "assistant" / "exclusions_editeur.json"
CLES = {"id", "motif", "date"}


def valider(doc):
    """Liste des fautes de forme (vide : liste valide)."""
    e = []
    if not isinstance(doc, dict) or not isinstance(doc.get("exclusions"), list): return ["« exclusions » absent ou pas une liste"]
    vus = set()
    for x in doc["exclusions"]:
        if not isinstance(x, dict) or set(x) != CLES: e.append(f"entrée hors forme (id, motif, date seulement) : {x}"); continue
        if not re.fullmatch(r"DN-\d+|SP-[FR]\d+", str(x["id"])): e.append(f"identifiant invalide : {x['id']}")
        if not str(x["motif"]).strip(): e.append(f"motif vide : {x['id']}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x["date"])): e.append(f"date invalide : {x['id']}")
        if x["id"] in vus: e.append(f"identifiant en double : {x['id']}")
        vus.add(x["id"])
    return e


def charger(chemin=FICHIER):
    """{identifiant: entrée} ; liste absente : {} ; liste hors forme : arrêt."""
    p = Path(chemin)
    if not p.exists(): return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    f = valider(doc)
    if f: raise SystemExit("exclusions_editeur.json refusé : " + " ; ".join(f))
    return {x["id"]: x for x in doc["exclusions"]}


def filtrer(ids, liste):
    """(gardés, écartés) : seuls les identifiants listés sont écartés."""
    gardes = [i for i in ids if i not in liste]
    return gardes, [i for i in ids if i in liste]
