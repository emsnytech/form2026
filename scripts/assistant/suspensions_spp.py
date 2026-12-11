#!/usr/bin/env python3
"""Suspension éditoriale des extraits Services Publics+ (décision de l'éditeur du 11 décembre 2026).

donnees/assistant/retours_spp_suspendus.json : liste de cibles (clé de retours_spp.json : « d:<démarche nommée> »,
« s:<structure> », « ants:… », « anef »…) dont les extraits sont suspendus jusqu'à la revue de l'éditeur, avec la date, la
raison et qui décide. Pour une cible suspendue, la vigilance s'affiche en chiffres seulement : aucun extrait, même un texte
déjà revu pour une autre cible. La cible reste dans « cibles_affichees » (revue_spp.py lots propose ses candidats) et entre
dans « cibles_suspendues », avec les empreintes (sans texte) des extraits que la sélection aurait retenus. Lever la suspension : retirer la ligne, puis relancer build_index.py (et services_dn.py,
regimes.py). Fichier éditorial : jamais écrit par un script.

Lu par build_index.py (appliquer) ; contrôlé par test_donnees.py (GF1 à GF3).
"""
import json
from pathlib import Path

FICHIER = Path(__file__).resolve().parents[2] / "donnees" / "assistant" / "retours_spp_suspendus.json"


def charger(chemin=FICHIER):
    """{cible : ligne} des suspensions ; {} si le fichier n'existe pas."""
    if not Path(chemin).exists(): return {}
    return {s["cible"]: s for s in json.loads(Path(chemin).read_text(encoding="utf-8"))["suspensions"]}


def appliquer(ret, susp):
    """retours_spp.json sans extrait pour les cibles suspendues (copie). Rend (ret, alertes) : une cible suspendue qui n'est
    pas une cible affichée (inconnue, ou sans vigilance) donne une alerte. « cibles_suspendues » : par cible suspendue, les
    empreintes (ni texte ni fragment) des extraits que la sélection aurait affichés, c'est-à-dire ce que la levée rendra
    visible ; sans sélection (autre poste, pas de candidats), celles déjà notées sont gardées."""
    cibles, avant = ret.get("cibles") or {}, ret.get("cibles_suspendues") or {}
    affichees = set(ret.get("cibles_affichees") or [])
    alertes = [f"cible suspendue inconnue (aucune vigilance affichée) : {k}" for k in sorted(susp) if k not in affichees]
    out = dict(ret)
    out["cibles"] = {k: v for k, v in cibles.items() if k not in susp}
    out["fiches"] = {i: k for i, k in (ret.get("fiches") or {}).items() if k in out["cibles"]}
    out["cibles_suspendues"] = {k: [e["empreinte"] for e in cibles[k]["extraits"]] if k in cibles else avant.get(k, [])
                                for k in sorted(susp) if k in affichees}
    return out, alertes
