#!/usr/bin/env python3
"""Rattachement des codes AttributionMinisterielle du registre CERFA (DILA) aux familles de ministeres.json (consigne
« Ministères, PR 1 », 17 décembre 2026).

Le pivot est la famille de ministeres.json (arbitrage de Philippe du 10 décembre 2026) : chaque famille du groupe
« ministere » liste dans « codes_registre_dila » les codes du registre qu'elle absorbe ; les codes non encore arbitrés sont
dans « registre_dila » → « en_attente ». Ce script ne décide rien et n'écrit rien : il lit les deux fichiers et signale.

    python3 scripts/assistant/ministeres_registre.py                 # étape de la préparation de maj.py
    python3 scripts/assistant/ministeres_registre.py --registre <f> --ministeres <f>

Sortie : une ligne « ALERTE : … » quand un code du registre n'est ni rattaché ni en attente, avec en dessous, une ligne par
code, le code et son nombre de formulaires (codes CERFA distincts qui le portent). Code de sortie 0 dans tous les cas :
jamais de blocage de la chaîne (le test test_ministeres_registre.py contrôle la table elle-même).
"""
import argparse, json, sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
REGISTRE = RACINE / "donnees" / "assistant" / "cerfa_registre.json"
MINISTERES = RACINE / "donnees" / "assistant" / "ministeres.json"


def formulaires(registre):
    """{code AttributionMinisterielle : nombre de codes CERFA distincts qui le portent}."""
    par = {}
    for v in registre.get("versions", []):
        for a in v.get("AttributionMinisterielle") or []:
            par.setdefault(a, set()).add(v.get("code"))
    return {a: len(c) for a, c in par.items()}


def places(ministeres):
    """(Counter des codes rattachés, Counter des codes en attente, {code: familles qui le réclament})."""
    rat, qui = Counter(), {}
    for f in ministeres.get("familles", []):
        for c in f.get("codes_registre_dila") or []:
            rat[c] += 1; qui.setdefault(c, []).append(f["code"])
    att = Counter(c for e in (ministeres.get("registre_dila") or {}).get("en_attente", []) for c in e.get("codes", []))
    return rat, att, qui


def ecarts(ministeres, codes):
    """Défauts de la table pour la liste de codes attendue : code rattaché deux fois (ou réclamé par deux familles), rattaché
    et en attente, ni l'un ni l'autre (orphelin), placé sans exister au registre, porté par une famille hors ministères."""
    rat, att, qui = places(ministeres)
    out = [f"{c} réclamé par {', '.join(qui[c])}" for c in sorted(rat) if rat[c] > 1]
    out += [f"{c} en attente deux fois" for c in sorted(att) if att[c] > 1]
    out += [f"{c} à la fois rattaché ({', '.join(qui[c])}) et en attente" for c in sorted(set(rat) & set(att))]
    out += [f"{c} orphelin (ni rattaché ni en attente)" for c in sorted(set(codes) - set(rat) - set(att))]
    out += [f"{c} placé mais absent du registre" for c in sorted((set(rat) | set(att)) - set(codes))]
    out += [f"famille {f['code']} (groupe {f['groupe']}) porte des codes du registre" for f in ministeres.get("familles", [])
            if f.get("groupe") != "ministere" and f.get("codes_registre_dila")]
    return out


def alertes(registre, ministeres):
    """Lignes à imprimer : ALERTE et une ligne par code nouveau (ni rattaché ni en attente), puis une note des codes en attente."""
    n = formulaires(registre); rat, att, _ = places(ministeres)
    nouveaux = sorted((c for c in n if c not in rat and c not in att), key=lambda c: (-n[c], c))
    out = []
    if nouveaux:
        out.append(f"ALERTE : {len(nouveaux)} code(s) AttributionMinisterielle du registre CERFA sans famille dans ministeres.json (ni rattaché ni en attente)")
        out += [f"  {c}\t{n[c]} formulaire(s)" for c in nouveaux]
    if att:
        out.append("en attente d'arbitrage : " + ", ".join(f"{c} ({n.get(c, 0)} formulaire(s))" for c in sorted(att)))
    out.append(f"{len(n)} codes au registre : {sum(1 for c in n if c in rat)} rattachés, {sum(1 for c in n if c in att)} en attente, {len(nouveaux)} sans famille")
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--registre", default=str(REGISTRE)); p.add_argument("--ministeres", default=str(MINISTERES))
    a = p.parse_args()
    try:
        reg = json.loads(Path(a.registre).read_text(encoding="utf-8")); mins = json.loads(Path(a.ministeres).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"ALERTE : rattachement du registre CERFA non vérifié, fichier illisible ({e})"); return 0
    print("\n".join(alertes(reg, mins)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
