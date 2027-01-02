#!/usr/bin/env python3
"""Identifiant JDMA, mots-clés et champs conditionnés des démarches du répertoire : donnees/assistant/formulaires_dn.json.

    python3 scripts/assistant/formulaires_dn.py --carto <cartographie>   # écrit le fichier
    python3 scripts/assistant/formulaires_dn.py --check                  # mêmes démarches que l'index, nombres cohérents

Source : <carto>/assistant/details_export.jsonl (extraire_champs.py, champs jdmaId, tags et conditional du descriptif ouvert), pour
les seules démarches de l'index ; donc après build_index.py. Lu par chiffres_rida_form.py (colonne FORM d'explorer.html#rida).

Une ligne par démarche : identifiant JDMA, mots-clés (rang dans « mots_cles »), puis des nombres de champs, sans les titres ni les
explications, blocs répétables compris : données conditionnées, données, pièces conditionnées, pièces, pièces obligatoires, pièces
obligatoires et conditionnées. « Conditionné » : l'affichage du champ dépend d'une condition ; le descriptif ne donne pas la règle.
Un champ d'un bloc conditionné n'est compté que s'il l'est lui-même. La description des pièces n'est pas reprise.

Si le descriptif ne porte plus l'un des trois champs, le fichier n'est pas réécrit et une ALERTE va au rapport de maj.py.
"""
import argparse, json, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]; A = RACINE / "donnees/assistant"; FICHIER = A / "formulaires_dn.json"
NOMBRES = ["donnees_conditionnees", "donnees", "pieces_conditionnees", "pieces", "pieces_obligatoires", "pieces_obligatoires_conditionnees"]
CHAMPS = ["jdma", "mots_cles"] + NOMBRES


def construire(details, ids, date):
    """details : {numéro: {jdma, tags, conditions}} ; ids : numéros de l'index. Rend (table, alertes) ; table vide s'il y a une alerte."""
    absents = [n for n in ids if n not in details]
    sans = [n for n in ids if n in details and (details[n].get("conditions") is None or "jdma" not in details[n] or details[n].get("tags") is None)]
    al = [f"{len(l)} démarches du répertoire {quoi} (ex. {', '.join(map(str, l[:3]))}) : formulaires_dn.json non mis à jour" for l, quoi in ((absents, "absentes du descriptif extrait"), (sans, "sans jdmaId, tags ou conditional dans le descriptif extrait")) if l]
    if al: return None, al
    mots = sorted({t for n in ids for t in details[n]["tags"]}); rang = {t: i for i, t in enumerate(mots)}
    return {"lisez_moi": "Fichier produit par scripts/assistant/formulaires_dn.py, à ne pas modifier à la main.", "source": "Descriptif des démarches de Démarche Numérique (data.gouv.fr), champs jdmaId, tags et conditional",
            "date_extraction": date, "champs": CHAMPS, "mots_cles": mots,
            "demarches": {f"DN-{n}": [details[n]["jdma"] or "", sorted(rang[t] for t in details[n]["tags"]), *details[n]["conditions"]] for n in sorted(ids)}}, []


def erreurs(T, ids):
    e = []; D = T["demarches"]; n = {int(k[3:]) for k in D}
    if n != set(ids): e.append(f"{len(set(ids) - n)} démarches de l'index absentes, {len(n - set(ids))} en trop")
    if T["champs"] != CHAMPS: e.append("liste des champs")
    for k, v in D.items():
        dc, d, pc, p, po, poc = v[2:]
        if not (0 <= dc <= d and 0 <= poc <= min(pc, po) and max(pc, po) <= p and pc + po - poc <= p): e.append(f"{k} : nombres incohérents {v[2:]}")
        if v[0] and not str(v[0]).isdigit(): e.append(f"{k} : identifiant JDMA « {v[0]} »")
        if any(not 0 <= i < len(T["mots_cles"]) for i in v[1]): e.append(f"{k} : mot-clé inconnu")
    return e


def index(): return [int(x["id"][3:]) for x in json.loads((A / "index.json").read_text(encoding="utf-8")) if x["k"] == "dn"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carto", type=Path); ap.add_argument("--check", action="store_true"); a = ap.parse_args(); ids = index()
    if not a.check:
        if not a.carto: ap.error("--carto est nécessaire")
        voulus, details = set(ids), {}
        with open(a.carto / "assistant/details_export.jsonl", encoding="utf-8") as f:
            for l in f:
                n, d = json.loads(l)
                if n in voulus: details[n] = d
        T, al = construire(details, ids, json.loads((A / "index_meta.json").read_text(encoding="utf-8"))["date_export"])
        for x in al: print("ALERTE : champs des formulaires, " + x)
        if al: return 0
        j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
        FICHIER.write_text("{\n" + "".join(f"{j(k)}:{j(v)},\n" for k, v in T.items() if k != "demarches") + '"demarches":{\n' + ",\n".join(f"{j(k)}:{j(v)}" for k, v in T["demarches"].items()) + "\n}}\n", encoding="utf-8")
    T = json.loads(FICHIER.read_text(encoding="utf-8")); e = erreurs(T, ids)
    for x in e[:20]: print("ÉCHEC", x)
    D = T["demarches"].values()
    print(f"Champs des formulaires au {T['date_extraction']} : {len(D)} démarches, {sum(bool(v[0]) for v in D)} avec identifiant JDMA, {sum(bool(v[1]) for v in D)} avec mot-clé ; conditionnés : {sum(v[2] for v in D)} données sur {sum(v[3] for v in D)}, {sum(v[4] for v in D)} pièces sur {sum(v[5] for v in D)}")
    return int(bool(e)) if a.check else 0


if __name__ == "__main__":
    sys.exit(main())
