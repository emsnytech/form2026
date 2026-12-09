#!/usr/bin/env python3
"""Extrait de l'Annuaire de l'administration (DILA) pour le référentiel des services de Démarche Numérique.

Télécharge l'export des fiches qui portent un SIRET (api-lannuaire.service-public.gouv.fr, licence ouverte, environ 80 Mo,
sans les champs de contact) et en garde deux choses :

  - « siret » : les fiches dont le SIRET est celui d'une démarche de Démarche Numérique (slim le plus récent) : nom,
    catégorie (SL guichet, SIL fiche institutionnelle, SI service central), département, point, types (pivot),
    administration centrale ou non. Sert à l'identité du SIRET (famille), au nom du service et au point de secours ;
  - « familles » : le point de chaque fiche d'une famille connue (préfecture, DDT, Conseil départemental, CAF…, mairies
    exclues), pour le signal « adresse proche d'une fiche de sa famille » (D2').

Aucun téléphone ni adresse électronique n'est gardé. Source mensuelle (sources.json, id « annuaire_siret »).

    python3 scripts/assistant/annuaire_siret.py [--carto ~/Documents/cartographie] [--export <fichier json déjà téléchargé>]
"""
import argparse, datetime, glob, json, os, sys, urllib.parse, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import services as S  # noqa: E402

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "annuaire_siret.json"
EXPORT = ("https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/api-lannuaire-administration/exports/json?"
          + urllib.parse.urlencode({"select": "id,nom,siret,siren,pivot,categorie,type_organisme,code_insee_commune,adresse"}))
CHAMPS = ["nom", "categorie", "dep", "lat", "lon", "types", "centrale"]


def lit(v):
    if isinstance(v, str):
        try: return json.loads(v)
        except ValueError: return []
    return v or []


def fiche(a):
    ad = next((x for x in lit(a.get("adresse")) if isinstance(x, dict) and x.get("latitude")), None)
    lat = lon = None
    if ad:
        try: lat, lon = round(float(ad["latitude"]), 5), round(float(ad["longitude"]), 5)
        except (TypeError, ValueError): lat = lon = None
    dep = S.dep_insee(a.get("code_insee_commune")) or S.dep_cp((ad or {}).get("code_postal"))
    types = sorted({p.get("type_service_local") for p in lit(a.get("pivot")) if isinstance(p, dict) and p.get("type_service_local")})
    centrale = 1 if (a.get("type_organisme") or "").startswith("Administration centrale") else 0
    return [(a.get("nom") or "").strip(), a.get("categorie") or "", dep, lat, lon, types, centrale]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--slim", default=None, help="slim des démarches (défaut : le plus récent de <carto>/assistant/)")
    ap.add_argument("--export", default=None, help="export JSON de l'Annuaire déjà téléchargé (sinon : téléchargement)")
    a = ap.parse_args()
    slim = a.slim or (sorted(glob.glob(os.path.join(a.carto, "assistant", "slim_*.jsonl"))) or [None])[-1]
    if not slim: sys.exit("aucun slim : passer --slim")
    sirets = {l[4] for l in map(json.loads, open(slim, encoding="utf-8")) if l[4]}
    if a.export:
        data = json.load(open(a.export, encoding="utf-8"))
    else:
        req = urllib.request.Request(EXPORT, headers={"User-Agent": "form2026-repertoire"})
        data = json.load(urllib.request.urlopen(req, timeout=600))
    if len(data) < 50000: sys.exit(f"export de l'Annuaire incomplet ({len(data)} fiches) : rien n'est écrit")
    par_siret, familles = {}, []
    for x in data:
        f = fiche(x)
        s = (x.get("siret") or "").strip()
        if s in sirets: par_siret.setdefault(s, []).append(f)
        fams = sorted({S.PIV[t] for t in f[5] if t in S.PIV and t != "mairie"})
        if fams and f[3] is not None and not f[6]:
            familles.append([fams[0] if len(fams) == 1 else "|".join(fams), f[3], f[4], f[2]])
    for l in par_siret.values(): l.sort()
    familles.sort()
    out = {"objet": "Extrait de l'Annuaire de l'administration pour le référentiel des services de Démarche Numérique "
                    "(scripts/assistant/annuaire_siret.py, lu par services_dn.py) : fiches des SIRET employés par les démarches, "
                    "et point des fiches de chaque famille d'organisme (mairies exclues). Aucun contact.",
           "source": "Annuaire de l'administration (DILA), api-lannuaire.service-public.gouv.fr, licence ouverte",
           "date_extraction": datetime.date.today().isoformat(), "fiches_lues": len(data),
           "champs": CHAMPS, "siret": dict(sorted(par_siret.items())),
           "champs_familles": ["famille", "lat", "lon", "dep"], "familles": familles}
    tmp = SORTIE.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"); tmp.replace(SORTIE)
    print(f"Annuaire : {len(data)} fiches lues ; {len(par_siret)} SIRET de Démarche Numérique sur {len(sirets)} ; "
          f"{len(familles)} fiches de famille ; {SORTIE.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    main()
