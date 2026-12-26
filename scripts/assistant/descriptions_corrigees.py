"""Descriptions corrigées par l'éditeur (donnees/assistant/descriptions_corrigees.json, consigne de recherche R1, 25 décembre
2026) : liste éditoriale, jamais de règle automatique, sur le modèle d'exclusions_editeur.json. Chaque entrée porte exactement un
identifiant (SP-… ou DN-…), le texte fourni par la DILA au moment de la correction, le texte affiché, un motif et une date.
build_index.py remplace la description de la fiche par le texte affiché (champ « d » de l'index, que lisent le résultat, la
fiche et la version avec assistant) et garde le texte de la DILA du jour dans « d_dila ». Si la DILA a changé son texte, une
ALERTE le dit : la correction reste en place et l'éditeur décide. Contrôles DC1 à DC3 de test_donnees.py."""
import json, re
from pathlib import Path

FICHIER = Path(__file__).resolve().parents[2] / "donnees" / "assistant" / "descriptions_corrigees.json"
CLES = {"id", "texte_dila", "texte", "motif", "date"}


def valider(doc):
    e = []
    if not isinstance(doc, dict) or not isinstance(doc.get("corrections"), list): return ["« corrections » absent ou pas une liste"]
    vus = set()
    for x in doc["corrections"]:
        if not isinstance(x, dict) or not CLES <= set(x) <= CLES | {"modifiee", "note"}: e.append(f"entrée hors forme (id, texte_dila, texte, motif, date seulement) : {x}"); continue
        if not re.fullmatch(r"SP-[FR]\d+|DN-\d+", str(x["id"])): e.append(f"identifiant invalide : {x['id']}")
        for k in ("texte_dila", "texte", "motif"):
            if not str(x[k]).strip(): e.append(f"{k} vide : {x['id']}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x["date"])): e.append(f"date invalide : {x['id']}")
        if "note" in x and not str(x["note"]).strip(): e.append(f"note vide : {x['id']}")
        if "modifiee" in x and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x["modifiee"])): e.append(f"date de modification invalide : {x['id']}")
        if x["id"] in vus: e.append(f"identifiant en double : {x['id']}")
        vus.add(x["id"])
    return e


def charger(chemin=FICHIER):
    p = Path(chemin)
    if not p.exists(): return {}
    doc = json.loads(p.read_text(encoding="utf-8"))
    f = valider(doc)
    if f: raise SystemExit("descriptions_corrigees.json refusé : " + " ; ".join(f))
    return {x["id"]: x for x in doc["corrections"]}


def appliquer(entree, texte_du_jour, modifiee=""):
    """(texte affiché, alerte ou None) : la correction s'applique toujours ; l'alerte dit que la DILA a changé son texte."""
    norm = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()
    alerte = None if norm(texte_du_jour) == norm(entree["texte_dila"]) else (
        f"ALERTE descriptions_corrigees.json : la DILA a changé le texte de {entree['id']} depuis la correction du {entree['date']} "
        f"(texte du jour : « {norm(texte_du_jour)[:120]} ») ; la correction reste en place, à revoir par l'éditeur")
    if not alerte and entree.get("modifiee") and modifiee and modifiee != entree["modifiee"]:
        alerte = (f"ALERTE descriptions_corrigees.json : la DILA a mis à jour la fiche {entree['id']} le {modifiee} (correction faite sur la version du "
                  f"{entree['modifiee']}) ; relire la fiche, puis garder ou retirer la correction")
    return entree["texte"], alerte
