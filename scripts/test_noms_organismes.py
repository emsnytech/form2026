#!/usr/bin/env python3
"""Noms d'organismes de « Gains par organisme » (scripts/noms_organismes.py ; décisions du 27 décembre 2026). Bibliothèque standard.

    python3 scripts/test_noms_organismes.py

- NO1 les fichiers publiés sont ceux que la règle produit, et la rejouer ne change plus rien ;
- NO2 démarches, dossiers et gains inchangés : chaque démarche une seule fois, montants du CSV v10 (gains de préremplissage : GV3) ;
- NO3 un nom, un seul SIREN ; exceptions : lignes de la table motivées par l'organisme déclaré ;
- NO4 aucun nom ne diffère d'un autre que par un espace, une casse, une apostrophe ou un accent ;
- NO5 aucun nom sans valeur (sans mot, code, nom de test) ;
- NO6 SIRET fait de zéros, ou SIREN absent de Sirene : « … (organisme déclaré) » ou « Organisme non précisé », et la mention nulle part ailleurs ;
- NO7 un service ne donne pas son nom à un organisme : noms écartés par l'éditeur jamais repris pour le SIREN qu'ils désignaient mal ;
- NO8 nouveau nom douteux signalé, jamais inventé ; SIREN relus dans l'export ;
- NO9 table bien formée : pas de doublon, chaque ligne sert, une note à chaque exception.
Chaque contrôle est essayé sur un cas faux, construit pour lui.
"""
import collections, copy, csv, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import noms_organismes as N  # noqa: E402

CSV_GAINS = N.RACINE / "donnees/gains/demarches_gains_v10.csv"
# (SIREN, nom) : noms déjà affichés pour ce SIREN, que l'éditeur refuse de reprendre pour d'autres démarches
ECARTES = {("120001011", "Administration+"), ("130023336", "POLICE NATIONALE"), ("120065016", "MTES"), ("177604311", "SDJES 76"), ("175004316", "SDJES de la MANCHE"),
           ("195800552", "LEGTA DE CHALLUY, SRFD, MASA"), ("110090016", "CFD"), ("110090016", "CIMCI"), ("130010572", "Service eau, forêt et biodiversité"),
           ("174700013", "Relation avec les Collectivités Locales")}
echecs = []


def verifie(nom, defauts, faux):
    """defauts : liste vide attendue ; faux : liste non vide attendue (le contrôle voit le cas construit)."""
    for ok, texte in ((not defauts, nom), (bool(faux), nom.split(" ")[0] + " cas faux : vu")):
        print(("OK      " if ok else "ÉCHEC   ") + texte + (f" — {str(defauts)[:400]}" if not ok and defauts else ""), flush=True)
        if not ok: echecs.append(texte)


def montants(gains, ref):
    l = [x for v in gains.values() for x in v]; n = collections.Counter(x["demarche"] for x in l)
    return ([("démarche en double ou perdue", len(l), len(n))] if len(l) != len(n) or len(n) != ref["total"] else []) + [
        x["demarche"] for x in l if x["nb_dossiers"] != ref[x["demarche"]][0] or abs(x["gain_admin_central"] - ref[x["demarche"]][1]) > .51]


def plusieurs_siren(noms, origine, table):
    declares = {(l["nom"], l["siren"]) for l in table["noms"] if l["regle"] == "organisme déclaré"} ; une = {l["demarche"] for l in table["demarches"]}
    s = collections.defaultdict(set)
    for i, n in noms.items():
        if n != N.NON_PRECISE and i not in une and origine[i] not in declares and origine[i][1] not in ("", N.ZEROS): s[n].add(origine[i][1])
    return [(n, sorted(v)) for n, v in s.items() if len(v) > 1]


def variantes(noms):
    g = collections.defaultdict(set)
    for n in noms: g[N.cle(n)].add(n)
    return [sorted(v) for v in g.values() if len(v) > 1]


def zeros(noms, origine, table):
    sans = {N.ZEROS, *table["siren_absents"]}
    return [(i, n) for i, n in noms.items() if (origine[i][1] in sans and n != N.NON_PRECISE and not n.endswith(N.MENTION)) or (origine[i][1] not in sans and n.endswith(N.MENTION))]


def ecartes(table): return [l for l in table["noms"] if (l["siren"], l["vers"]) in ECARTES]


def defauts_table(table, origine):
    c, d = collections.Counter((l["nom"], l["siren"]) for l in table["noms"]), collections.Counter(l["demarche"] for l in table["demarches"])
    couples = set(origine.values())
    return ([k for k, n in [*c.items(), *d.items()] if n > 1] + [k for k in c if k not in couples] + [k for k in d if k not in origine]
            + [l for l in table["noms"] if l["regle"] in ("organisme déclaré", "non précisé") and not l.get("note")] + [l for l in table["demarches"] if not l.get("note")])


def main():
    lire = lambda p: json.loads(p.read_text(encoding="utf-8"))
    gains, brut, table = lire(N.GAINS), lire(N.ORIGINE), lire(N.TABLE); origine = N.lire_origine(brut)
    noms, alertes = N.nommer(origine, table)
    out, _, _ = N.produire(); pas_a_jour = lambda t: [p.name for p, x in t.items() if p.read_text(encoding="utf-8") != x]
    p0 = N.RACINE / "ressources.json"
    verifie(f"NO1 fichiers publiés = règle rejouée ({len(gains)} noms)", pas_a_jour(out), pas_a_jour({**out, p0: N.reporter("ressources.json", out[p0], len(gains) + 1)}))
    with open(CSV_GAINS, encoding="utf-8") as h: ref = {int(r["demarche"]): (int(float(r["nb_dossiers"])), float(r["gain_admin_central"])) for r in csv.DictReader(h)}
    ref["total"] = len(origine)
    faux = copy.deepcopy(gains); next(iter(faux.values()))[0]["nb_dossiers"] += 1
    perdu = copy.deepcopy(gains); next(iter(perdu.values())).pop()
    verifie(f"NO2 {len(origine)} démarches, une fois chacune, dossiers et gains du CSV v10", montants(gains, ref), montants(faux, ref) and montants(perdu, ref))
    # NO3 : sans sa ligne dans la table, le SIREN du Pass Culture reprend « Ministère de la Culture »
    t3 = {**table, "noms": [l for l in table["noms"] if l["siren"] != "853318459"]}
    verifie("NO3 un nom désigne un seul SIREN, sauf organisme déclaré", plusieurs_siren(noms, origine, table), plusieurs_siren(N.nommer(origine, t3)[0], origine, t3))
    t4 = {**table, "noms": [l for l in table["noms"] if l["nom"] != "Office Français de la Biodiversité"]}
    # sans sa ligne, « ACADEMIE DE NORMANDIE » revient à côté de « Académie de Normandie »
    t4a = {**table, "noms": [l for l in table["noms"] if l["nom"] != "ACADEMIE DE NORMANDIE"]}
    accent = ["ACADEMIE DE NORMANDIE", "Académie de Normandie"] in variantes(set(N.nommer(origine, t4a)[0].values()))
    verifie("NO4 aucune variante d'espace, de casse, d'apostrophe ou d'accent", variantes(gains), variantes(set(N.nommer(origine, t4)[0].values())) and accent)
    verifie("NO5 aucun nom sans valeur", [n for n in gains if N.sans_valeur(n)], all(map(N.sans_valeur, ["--", "-", ".", " \ufeff ", "X", "<img src=x>", "D’un excellent  organisme"]))
            and not any(map(N.sans_valeur, ["DDT 58", "IRA de Nantes", N.NON_PRECISE])))
    t6 = {**table, "demarches": [{**l, "vers": l["vers"].replace(N.MENTION, "")} for l in table["demarches"]]}
    # un SIREN absent de Sirene, nom laissé sans mention : la règle oubliée
    t6a = {**table, "noms": [{**l, "vers": "Marine nationale"} if l["siren"] == "155000011" else l for l in table["noms"]]}
    verifie("NO6 SIRET fait de zéros ou SIREN absent de Sirene : organisme déclaré, avec la mention, ou non précisé", zeros(noms, origine, table),
            zeros(N.nommer(origine, t6)[0], origine, table) and zeros(N.nommer(origine, t6a)[0], origine, table))
    t7 = {**table, "noms": [{**l, "vers": "Administration+"} if l["siren"] == "120001011" else l for l in table["noms"]]}
    verifie("NO7 aucun nom écarté par l'éditeur (« Administration+ », nom de service) n'est repris", ecartes(table), ecartes(t7))
    # NO8 : trois noms nouveaux (sans valeur, second SIREN, variante), et un SIREN relu dans l'export
    neuf = {**origine, -1: ("???", "123456789"), -2: ("Préfecture du Var", "123456789"), -3: ("PRÉFECTURE DU VAR", "987654321"), -4: ("Mairie de Nulle-Part", "111111111"), -5: ("Prefecture du Var", "987654321")}
    n8, a8 = N.nommer(neuf, table); vus = {nom for _, nom, _, _ in a8}
    faute = [] if (n8[-1], n8[-2], n8[-3], n8[-4]) == (N.NON_PRECISE, "Préfecture du Var", "PRÉFECTURE DU VAR", "Mairie de Nulle-Part") and "Mairie de Nulle-Part" not in vus else [n8[i] for i in (-1, -2, -3, -4)]
    i = next(i for i, (n, s) in origine.items() if n == "Pass Culture")
    relu = N.relire_siren(origine, [[i, "", "", 0, "11004601800013"], [-9, "", "", 0, "1" * 14]])
    if relu[i] != ("Pass Culture", "110046018") or -9 in relu: faute.append("SIREN non relu")
    verifie("NO8 nouveau nom douteux jamais corrigé ni inventé, nom sans défaut laissé tel quel, SIREN relus dans l'export", faute, {"???", "Préfecture du Var", "PRÉFECTURE DU VAR", "Prefecture du Var"} <= vus and n8[-5] == "Prefecture du Var")
    t9 = {**table, "noms": table["noms"] + [table["noms"][0]]}
    sans_note = {**table, "demarches": [{k: v for k, v in table["demarches"][0].items() if k != "note"}]}
    verifie(f"NO9 table bien formée ({len(table['noms'])} couples, {len(table['demarches'])} démarches)", defauts_table(table, origine), defauts_table(t9, origine) and defauts_table(sans_note, origine))
    for motif, nom, s, l in alertes: print(f"À TRANCHER  {motif} : {nom!r}, SIREN {s or 'inconnu'}, {len(l)} démarche(s) (alerte, sans blocage)")
    print(f"\n{len(echecs)} échec(s)" if echecs else "\nnoms d'organismes : tout est conforme")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
