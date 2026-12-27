#!/usr/bin/env python3
"""Titre officiel des CERFA du registre qui n'ont pas de fiche dans l'index : donnees/assistant/cerfa_titres.json.

La page « Où faire sa démarche ? » le lit seulement quand un numéro de CERFA saisi n'est dans aucune fiche : elle donne le
titre officiel et le lien du formulaire, sans en faire « Votre démarche ». Lit cerfa_registre.json (DILA) et index.json ; un
numéro ajouté à l'index sort du fichier. Version retenue : la version courante (« racine »), à défaut la plus récente.

    python3 scripts/assistant/cerfa_titres.py           # écrit le fichier
    python3 scripts/assistant/cerfa_titres.py --check   # n'écrit rien, sort en erreur (1) si le fichier diffère
"""
import json, re, sys
from pathlib import Path

D = Path(__file__).resolve().parents[2] / "donnees" / "assistant"
SORTIE = D / "cerfa_titres.json"


def construire(registre, index):
    connus = {n for r in index for n in re.findall(r"\d{5}", str(r.get("cerfa") or ""))}
    par_code = {}
    for v in registre["versions"]:
        if v["code"] in connus or not (v.get("Titre") or "").strip():
            continue
        rang = (bool(v.get("racine")), v.get("version") or "")
        if v["code"] not in par_code or rang > par_code[v["code"]][0]:
            par_code[v["code"]] = (rang, [" ".join(v["Titre"].split()), v.get("urlRacine") or v.get("url") or ""])
    return {"objet": "Titre officiel et lien des CERFA du registre absents de l'index (scripts/assistant/cerfa_titres.py)",
            "attribution": registre["attribution"], "date_extraction": registre["date_extraction"],
            "titres": {c: par_code[c][1] for c in sorted(par_code)}}


def main():
    lire = lambda n: json.loads((D / n).read_text(encoding="utf-8"))
    d = construire(lire("cerfa_registre.json"), lire("index.json"))
    texte = json.dumps(d, ensure_ascii=False, separators=(",", ":")) + "\n"
    if "--check" in sys.argv:
        if not SORTIE.exists() or SORTIE.read_text(encoding="utf-8") != texte:
            print("ÉCHEC : cerfa_titres.json n'est pas à jour (python3 scripts/assistant/cerfa_titres.py)"); sys.exit(1)
        print(f"cerfa_titres.json à jour : {len(d['titres'])} CERFA sans fiche"); return
    SORTIE.write_text(texte, encoding="utf-8")
    print(f"écrit : {SORTIE.name}, {len(d['titres'])} CERFA sans fiche, {len(texte) // 1024} Ko")


if __name__ == "__main__":
    main()
