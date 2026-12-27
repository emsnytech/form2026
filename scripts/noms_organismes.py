#!/usr/bin/env python3
"""Noms d'organismes de « Gains par organisme » : rejoue la table de correspondance sur app_organismes_gains.json.

    python3 scripts/noms_organismes.py --slim <slim>   # à chaque mise à jour (maj.py, préparation) : relit les SIREN dans l'export, puis écrit
    python3 scripts/noms_organismes.py                 # écrit sans relire les SIREN
    python3 scripts/noms_organismes.py --check         # n'écrit rien ; échec si un fichier n'est pas celui que la règle produit

Lit donnees/organismes/noms_origine.json (nom d'origine et SIREN de chaque démarche ; seuls les SIREN bougent) et
donnees/organismes/noms_organismes.json (table éditoriale). Dans l'ordre, pour chaque démarche :
1. la ligne « demarches » de la table (cas tranchés un par un, SIRET fait de zéros : « … (organisme déclaré) ») ;
2. la ligne « noms » du couple (nom d'origine, SIREN) : le SIREN qui porte le nom à juste titre le garde, les autres prennent le nom déjà
   affiché pour leur SIREN s'il désigne bien l'organisme, sinon le nom officiel (Sirene) ; les variantes d'un même SIREN sont réunies ;
3. SIREN fait de zéros, ou nom sans valeur (aucun mot, code, nom de test) : « Organisme non précisé » ; SIREN absent de Sirene (liste
   « siren_absents » de la table, relevée dans l'API Recherche d'entreprises) : le nom d'origine, suivi de « (organisme déclaré) » ;
4. sinon le nom d'origine, inchangé.
Un nom douteux absent de la table n'est jamais corrigé ni inventé : ligne « ALERTE », reprise dans le rapport de maj.py. Douteux : nom
sans valeur, nom porté par plusieurs SIREN, nom qui ne diffère d'un autre que par un espace, une casse, une apostrophe ou un accent.
Les montants et les démarches ne changent jamais. Le nombre de noms est reporté dans gains-par-organisme.html et ressources.json
(puis scripts/sync_accueil.py). Contrôles : scripts/test_noms_organismes.py.
"""
import argparse, collections, json, re, sys, unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
GAINS, ORIGINE, TABLE = (RACINE / p for p in ("app_organismes_gains.json", "donnees/organismes/noms_origine.json", "donnees/organismes/noms_organismes.json"))
NON_PRECISE, MENTION, ZEROS = "Organisme non précisé", " (organisme déclaré)", "000000000"
# phrases où le nombre de noms est écrit
PUBLIES = {"gains-par-organisme.html": [r"(?<=démarche par démarche, pour )[\d\s]+(?= organismes)", r"(?<=annuaire des entreprises\) : )[\d\s]+(?= noms d'organismes)"],
           "ressources.json": [r"(?<=démarche par démarche, pour )[\d\s]+(?= organismes)"]}


def dump(x): return json.dumps(x, ensure_ascii=False)
def cle(nom):
    nom = "".join(c for c in unicodedata.normalize("NFKD", nom) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", nom.replace("’", "'").replace("\ufeff", "").casefold()).strip()
def sans_valeur(nom): return not re.search(r"[^\W\d_]{2}", nom) or bool(re.search(r"[<>{}]", nom)) or cle(nom) == "d'un excellent organisme"


def lire_origine(d): return {i: (nom, s) for nom, v in d["noms"].items() for s, l in v.items() for i in l}


def ecrire_origine(d, origine):
    noms = collections.defaultdict(lambda: collections.defaultdict(list))
    for i, (nom, s) in sorted(origine.items()): noms[nom][s].append(i)
    corps = ",\n".join(f"{dump(n)}: " + json.dumps(noms[n], ensure_ascii=False, sort_keys=True, separators=(",", ": ")) for n in sorted(noms))
    return f'{{\n"objet": {dump(d["objet"])},\n"date_siren": {dump(d["date_siren"])},\n"noms": {{\n{corps}\n}}\n}}\n'


def relire_siren(origine, lignes):
    """SIREN de l'export du jour ; une démarche absente de l'export, ou sans SIRET, garde le sien."""
    out = dict(origine)
    for r in lignes:
        if r[0] in out and r[4]: out[r[0]] = (out[r[0]][0], r[4][:9])
    return out


def nommer(origine, table):
    """{démarche: nom affiché}, et les alertes : [(motif, nom, SIREN, démarches)]."""
    couples = {(l["nom"], l["siren"]): l["vers"] for l in table["noms"]}
    une = {l["demarche"]: l["vers"] for l in table["demarches"]}
    absents = set(table["siren_absents"])
    noms, reste = {}, collections.defaultdict(list)
    sirens, variantes = collections.defaultdict(set), collections.defaultdict(set)
    for i, (nom, s) in origine.items():
        variantes[cle(nom)].add(nom)
        if s and s != ZEROS: sirens[nom].add(s)
    for i, (nom, s) in origine.items():
        if i in une: noms[i] = une[i]
        elif (nom, s) in couples: noms[i] = couples[nom, s]
        else:
            noms[i] = NON_PRECISE if s == ZEROS or sans_valeur(nom) else nom.strip() + MENTION if s in absents else nom
            reste[nom, s].append(i)
    alertes = []
    for (nom, s), l in sorted(reste.items()):
        if s == ZEROS: continue   # la règle 3 s'applique, rien à trancher
        motif = ("nom sans valeur" if sans_valeur(nom) else "nom porté par plusieurs SIREN" if s and len(sirens[nom]) > 1
                 else "variante d'un autre nom" if s and len(variantes[cle(nom)]) > 1 else None)
        if motif: alertes.append((motif, nom, s, l))
    return noms, alertes


def regrouper(gains, noms):
    """Mêmes lignes, rangées sous leur nouveau nom ; une démarche sans nom d'origine garde celui du fichier."""
    out = collections.defaultdict(list)
    for nom, lignes in gains.items():
        for x in lignes: out[noms.get(x["demarche"], nom)].append(x)
    return {n: sorted(out[n], key=lambda x: (-x["nb_dossiers"], x["demarche"])) for n in sorted(out)}


def milliers(n): return f"{n:,}".replace(",", " ")


def reporter(nom, texte, n):
    for motif in PUBLIES[nom]:
        texte, k = re.subn(motif, lambda m: milliers(n), texte)
        if not k: sys.exit(f"{nom} : phrase du nombre d'organismes introuvable ({motif})")
    return texte


def produire(slim=None):
    """{chemin: texte attendu}, et les alertes."""
    gains, brut, table = (json.loads(p.read_text(encoding="utf-8")) for p in (GAINS, ORIGINE, TABLE))
    origine = lire_origine(brut)
    if slim:
        with open(slim, encoding="utf-8") as h: origine = relire_siren(origine, map(json.loads, h))
        m = re.search(r"(\d{4})(\d\d)(\d\d)", Path(slim).name); brut["date_siren"] = "-".join(m.groups()) if m else brut["date_siren"]
    noms, alertes = nommer(origine, table)
    inconnues = [x["demarche"] for l in gains.values() for x in l if x["demarche"] not in noms]
    if inconnues: alertes.append(("démarche sans nom d'origine : nom du fichier gardé", "", "", inconnues))
    neuf = regrouper(gains, noms)
    out = {GAINS: dump(neuf), ORIGINE: ecrire_origine(brut, origine)}
    for f in PUBLIES: out[RACINE / f] = reporter(f, (RACINE / f).read_text(encoding="utf-8"), len(neuf))
    return out, alertes, neuf


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slim", help="export du jour (<carto>/assistant/slim_AAAAMMJJ.jsonl), pour relire les SIREN"); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    out, alertes, neuf = produire(a.slim)
    change = [p for p, t in out.items() if p.read_text(encoding="utf-8") != t]
    print(f"{milliers(len(neuf))} noms d'organismes, {milliers(sum(map(len, neuf.values())))} démarches")
    if alertes:
        print(f"ALERTE : {len(alertes)} nom(s) d'organisme douteux, à trancher dans donnees/organismes/noms_organismes.json (rien n'est corrigé)")
        for motif, nom, s, l in alertes: print(f"  {motif} : {nom!r}, SIREN {s or 'inconnu'}, {len(l)} démarche(s), dont {', '.join(map(str, l[:3]))}")
    if a.check:
        for p in change: print("ÉCHEC   pas à jour :", p.relative_to(RACINE))
        sys.exit(1 if change else 0)
    for p in change: p.write_text(out[p], encoding="utf-8"); print("écrit :", p.relative_to(RACINE))


if __name__ == "__main__":
    main()
