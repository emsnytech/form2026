#!/usr/bin/env python3
"""Règles du public (`categorie`) des démarches nouvelles, apprises sur le stock enrichi (consigne du 6 décembre 2026, PR 2).

    python3 scripts/assistant/apprendre_regles_public.py --echantillon <carto>/assistant/rapports/codification_20261206/echantillon_500.csv
                                                         [--sortie donnees/assistant/codification_regles_public.json] [--a-sec]

Données, sans réseau ni clé d'API : les démarches enrichies du catalogue (`app_demarches_*.json` : categorie, a_siret, a_rna,
for_individual, type_organisme) et les TYPES des champs de leur formulaire (`champs_shards/`, jamais le texte).

- Niveau 0 (conventions, § 5) : `a_siret = 1` → personne_morale, `a_rna = 1` → association. Mesuré sur les enrichies publiées
  en 2025 et 2026, hors échantillon : précision stricte (même catégorie) et compatible (entreprise, association ou
  collectivité). Appliqué seulement s'il passe les garde-fous ci-dessous ; sinon donné comme indice au jugement.
- Niveau 1 : conjonctions de 1 à 3 conditions (a_siret, a_rna, for_individual, type_organisme, présence ou absence d'un type
  de champ), cherchées sur les enrichies HORS l'échantillon de 500 du diagnostic (graine 20261206), qui reste l'ensemble de
  test indépendant.

Garde-fous (consigne, à ne pas abaisser) : précision stricte d'au moins 95 % sur le stock (support d'au moins 30) ET d'au
moins 95 % sur l'échantillon de 500 (support d'au moins 10, pour que la mesure ait un sens) ; aucune règle ne produit
`agent_public` (seule catégorie qui sort une démarche du répertoire) ; une règle n'est retenue que si aucune de ses
sous-conditions n'est déjà une règle retenue de même catégorie ; appliquées ensemble, leur réunion tient elle aussi les 95 %
sur le stock et sur l'échantillon (ajout glouton, chaque règle couvrant au moins 30 démarches nouvelles du stock). Les règles ne s'appliquent qu'aux démarches en attente
(codification_regles.py), jamais à une enrichie.
"""
import argparse, csv, datetime, glob, itertools, json, sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
GRAINE = 20261206
SEUIL_PRECISION, SUPPORT_STOCK, SUPPORT_ECHANTILLON = 0.95, 30, 10
CIBLES = ["particulier", "entreprise", "association", "collectivite", "mixte", "indetermine"]   # jamais agent_public
GROUPE_PRO = {"entreprise", "association", "collectivite", "personne_morale"}
NOMBRES = {"IntegerNumber": "Number", "DecimalNumber": "Number"}   # l'export du descriptif les confond, le shard non


def norm_type(t):
    return NOMBRES.get(t, t)


def litteraux(d):
    """Conditions vraies pour une démarche d = {a_siret, a_rna, for_individual, type_organisme, types}."""
    l = {("a_siret", str(int(d["a_siret"] == 1))), ("a_rna", str(int(d["a_rna"] == 1))),
         ("for_individual", "oui" if d["for_individual"] else "non"), ("type_organisme", str(d["type_organisme"]))}
    l |= {("champ", t) for t in d["types"]}
    return l


def vraie(regle_si, d):
    """Une règle (liste de [clé, valeur]) s'applique-t-elle à la démarche d ? (clé « sans_champ » : type absent)"""
    L = d["_L"] if "_L" in d else litteraux(d)
    return all((k == "sans_champ" and ("champ", v) not in L) or (k != "sans_champ" and (k, v) in L) for k, v in regle_si)


def charger(form):
    cat = [r for f in sorted(glob.glob(str(Path(form) / "app_demarches_*.json"))) for r in json.load(open(f, encoding="utf-8"))]
    man = None
    import re
    h = (Path(form) / "explorer.html").read_text(encoding="utf-8")
    man = json.loads(re.search(r"data-champs-manifest[^>]*>(.*?)</script>", h, re.S).group(1))["types"]
    sh = {}
    for f in glob.glob(str(Path(form) / "champs_shards" / "*.json")): sh.update(json.load(open(f, encoding="utf-8")))
    E = []
    for r in cat:
        if r.get("enrichissement_en_attente") or not r.get("categorie"): continue
        E.append({"demarche": r["demarche"], "categorie": r["categorie"], "a_siret": r.get("a_siret"), "a_rna": r.get("a_rna"),
                  "for_individual": bool(r.get("for_individual")), "type_organisme": r.get("type_organisme"),
                  "date": (r.get("date_publication") or "")[:4], "types": {norm_type(man[c[0]]) for c in sh.get(str(r["demarche"]), [])}})
    return E


def mesurer(ens, si, cible):
    m = [d for d in ens if vraie(si, d)]
    c = Counter(d["categorie"] for d in m)
    return len(m), c[cible], sum(c[k] for k in GROUPE_PRO), c


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--form", default=str(RACINE))
    ap.add_argument("--echantillon", required=True, help="echantillon_500.csv du diagnostic (graine 20261206)")
    ap.add_argument("--sortie", default=str(RACINE / "donnees" / "assistant" / "codification_regles_public.json"))
    ap.add_argument("--profondeur", type=int, default=3)
    ap.add_argument("--a-sec", action="store_true")
    a = ap.parse_args()
    ech = {int(r["demarche"]) for r in csv.DictReader(open(a.echantillon, encoding="utf-8"))}
    E = charger(a.form)
    for d in E: d["_L"] = litteraux(d)
    stock = [d for d in E if d["demarche"] not in ech]
    test = [d for d in E if d["demarche"] in ech]
    print(f"Enrichies : {len(E)} ; stock d'apprentissage {len(stock)} ; échantillon de test {len(test)} (graine {GRAINE}).")

    # Niveau 0
    recent = [d for d in stock if d["date"] in ("2025", "2026")]
    n0 = []
    for nom, si, cible in (("a_siret = 1", [["a_siret", "1"]], "personne_morale"), ("a_rna = 1", [["a_rna", "1"]], "association")):
        n, ok, pro, c = mesurer(recent, si, cible)
        nt, okt, prot, _ = mesurer(test, si, cible)
        strict, strict_t = ok / n if n else 0, okt / nt if nt else 0
        n0.append({"regle": nom, "si": si, "categorie": cible, "support": n, "precision_stricte": round(strict, 4),
                   "precision_compatible": round(pro / n, 4) if n else 0, "repartition": dict(c.most_common()),
                   "support_echantillon": nt, "precision_stricte_echantillon": round(strict_t, 4),
                   "appliquee": strict >= SEUIL_PRECISION and n >= SUPPORT_STOCK and strict_t >= SEUIL_PRECISION and nt >= SUPPORT_ECHANTILLON})
        print(f"Niveau 0 {nom} → {cible} : {n} démarches (2025-2026), stricte {strict:.1%}, compatible {pro / n:.1%} ; "
              f"échantillon {nt}, stricte {strict_t:.1%} → {'appliquée' if n0[-1]['appliquee'] else 'NON appliquée (sous le seuil) : indice pour le jugement'}")

    # Niveau 1 : ensembles de bits
    idx = {d["demarche"]: i for i, d in enumerate(stock)}
    lits = Counter(l for d in stock for l in litteraux(d))
    types = sorted({v for k, v in lits if k == "champ"})
    bits = {}
    for d in stock:
        b = 1 << idx[d["demarche"]]
        for l in litteraux(d): bits[l] = bits.get(l, 0) | b
    tout = (1 << len(stock)) - 1
    for t in types: bits[("sans_champ", t)] = tout & ~bits[("champ", t)]
    L = [l for l in bits if bin(bits[l]).count("1") >= SUPPORT_STOCK]
    cible_bits = {c: sum(1 << idx[d["demarche"]] for d in stock if d["categorie"] == c) for c in CIBLES}
    candidates = []
    for p in range(1, a.profondeur + 1):
        for combo in itertools.combinations(L, p):
            if len({k if k not in ("champ", "sans_champ") else ("t", v) for k, v in combo}) < p: continue   # deux fois la même clé
            b = tout
            for l in combo:
                b &= bits[l]
                if not b: break
            n = b.bit_count()
            if n < SUPPORT_STOCK: continue
            for c in CIBLES:
                ok = (b & cible_bits[c]).bit_count()
                if ok / n >= SEUIL_PRECISION: candidates.append((combo, c, n, ok))
    print(f"Niveau 1 : {len(L)} conditions, {len(candidates)} conjonctions à au moins {SEUIL_PRECISION:.0%} sur le stock.")
    retenues, refusees = [], Counter()
    for combo, c, n, ok in sorted(candidates, key=lambda x: (len(x[0]), -x[2])):
        si = [list(l) for l in combo]
        if any(r["categorie"] == c and all(x in si for x in r["si"]) for r in retenues): refusees["sous-condition déjà retenue"] += 1; continue
        nt, okt, _, ct = mesurer(test, si, c)
        if nt < SUPPORT_ECHANTILLON: refusees["support insuffisant dans l'échantillon"] += 1; continue
        if okt / nt < SEUIL_PRECISION: refusees["sous 95 % sur l'échantillon"] += 1; continue
        retenues.append({"si": si, "categorie": c, "support": n, "precision_stricte": round(ok / n, 4),
                         "support_echantillon": nt, "precision_stricte_echantillon": round(okt / nt, 4)})
    # Réunion : appliquées ensemble, les règles doivent tenir le seuil elles aussi (des règles à 95 % chacune peuvent faire
    # moins à elles toutes). Ajout glouton, de la plus précise à la moins précise : une règle n'entre que si elle couvre au
    # moins 30 démarches du stock que les précédentes ne couvrent pas, et si la réunion reste à au moins 95 % sur le stock
    # et sur l'échantillon.
    def couvre(ens, regles): return [d for d in ens if any(vraie(r["si"], d) for r in regles)]
    def prec(m, regles): return sum(any(vraie(r["si"], d) and r["categorie"] == d["categorie"] for r in regles) for d in m) / len(m) if m else 1
    choisies = []
    for r in sorted(retenues, key=lambda r: (-r["precision_stricte"], -r["support"])):
        avant = couvre(stock, choisies); essai = choisies + [r]; ms, mt = couvre(stock, essai), couvre(test, essai)
        if len(ms) - len(avant) < SUPPORT_STOCK: refusees["redondante avec les règles déjà choisies"] += 1; continue
        if prec(ms, essai) < SEUIL_PRECISION or prec(mt, essai) < SEUIL_PRECISION: refusees["fait passer la réunion sous 95 %"] += 1; continue
        choisies.append(r)
    retenues = choisies
    ms, mt = couvre(stock, retenues), couvre(test, retenues)
    reunion = {"support": len(ms), "precision_stricte": round(prec(ms, retenues), 4), "support_echantillon": len(mt),
               "precision_stricte_echantillon": round(prec(mt, retenues), 4)}
    for i, r in enumerate(retenues, 1): r["id"] = f"P{i}"
    print(f"Retenues : {len(retenues)} ; écartées : {dict(refusees)}")
    print(f"Réunion des règles retenues : stock {reunion['precision_stricte']:.1%} sur {reunion['support']}, "
          f"échantillon {reunion['precision_stricte_echantillon']:.1%} sur {reunion['support_echantillon']}")
    for r in retenues:
        print(f"  {r['id']} si {' et '.join(('sans champ ' + v) if k == 'sans_champ' else f'{k} = {v}' for k, v in r['si'])} → {r['categorie']} "
              f"(stock {r['precision_stricte']:.1%} sur {r['support']}, échantillon {r['precision_stricte_echantillon']:.1%} sur {r['support_echantillon']})")
    out = {"date": datetime.date.today().isoformat(), "graine_echantillon": GRAINE,
           "garde_fous": {"precision_stricte_min": SEUIL_PRECISION, "support_stock_min": SUPPORT_STOCK, "support_echantillon_min": SUPPORT_ECHANTILLON,
                          "categories_interdites": ["agent_public"], "profondeur_max": a.profondeur},
           "apprentissage": {"enrichies": len(E), "stock": len(stock), "echantillon": len(test)},
           "niveau_0": n0, "niveau_1": retenues, "niveau_1_reunion": reunion}
    if not a.a_sec:
        Path(a.sortie).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Écrit : {a.sortie}")


if __name__ == "__main__":
    main()
