#!/usr/bin/env python3
"""Produit donnees/assistant/sites_collectivites/<département>.json : le site officiel déclaré de chaque collectivité.

Source : « Données de la présence numérique des territoires » (ANCT, data.gouv.fr, licence ouverte 2.0, mise à jour
quotidienne), ressource CSV la plus récente. Pour chaque département : le site du département, ceux de ses EPCI (par
SIREN, le code que donne l'API Géo pour l'intercommunalité d'une commune) et ceux de ses communes (par code INSEE). Seul
le site est gardé : ni messagerie, ni téléphone, ni critères du référentiel (aucun classement de collectivités).

« Où aller » s'en sert pour une démarche de la commune, de l'intercommunalité ou du département : le nom du service mène à
ce site ; sans site déclaré, à la fiche de l'Annuaire de l'administration. Un fichier par département, chargé seulement
quand il sert.

    python3 scripts/assistant/sites_collectivites.py
"""
import collections, csv, datetime, gzip, io, json, sys, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = RACINE / "donnees" / "assistant" / "sites_collectivites"
JEU = "https://www.data.gouv.fr/api/1/datasets/donnees-de-la-presence-numerique-des-territoires/"
UA = {"User-Agent": "form2026-repertoire"}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def departement(insee):
    insee = (insee or "").upper()
    return insee[:3] if insee.startswith("97") else insee[:2]


def site(u):
    u = (u or "").strip()
    return u if u.startswith(("http://", "https://")) else ""


def main():
    meta = json.loads(get(JEU))
    r = max((r for r in meta["resources"] if r["url"].endswith(".csv.gz")), key=lambda r: r["last_modified"])
    lignes = list(csv.DictReader(io.StringIO(gzip.decompress(get(r["url"])).decode("utf-8-sig")), delimiter=";"))
    date = r["last_modified"][:10]
    par_dep = collections.defaultdict(lambda: {"departement": "", "epci": {}, "communes": {}})
    epci_dep = collections.defaultdict(set)
    for l in lignes:
        if l["type"] == "commune" and l.get("epci_siren"):
            epci_dep[l["epci_siren"]].add(departement(l["code_insee"]))
    for l in lignes:
        u = site(l.get("site_internet"))
        if not u:
            continue
        if l["type"] == "commune":
            par_dep[departement(l["code_insee"])]["communes"][l["code_insee"]] = u
        elif l["type"] == "departement":
            par_dep[l["departement_code_insee"] or departement(l["code_insee"])]["departement"] = u
        elif l["type"] == "epci":
            for d in epci_dep.get(l["siren"], ()):
                par_dep[d]["epci"][l["siren"]] = u
    DOSSIER.mkdir(exist_ok=True)
    for d, v in sorted(par_dep.items()):
        if not d.strip():
            continue
        (DOSSIER / f"{d}.json").write_text(json.dumps({"date": date, "source": "Données de la présence numérique des territoires (ANCT)", **v},
                                                      ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    n = sum(len(v["communes"]) for v in par_dep.values())
    print(f"{len(par_dep)} départements, {n} communes avec un site déclaré, données du {date}")


if __name__ == "__main__":
    main()
