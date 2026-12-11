#!/usr/bin/env python3
"""Produit donnees/assistant/mediation_numerique.json : les lieux de médiation numérique qui aident aux démarches.

Source : « Lieux de médiation numérique sur le territoire national fournis par La Cartographie Nationale » (data.gouv.fr,
licence ouverte 2.0, schéma « Lieux de médiation numérique »), ressource CSV nationale la plus récente (pas celle « hors
coop »). « Où aller » s'en sert à côté des France services : le lieu le plus proche de la commune, sans filtre de
département, comme lieu où se faire aider.

Règles :
- seulement les lieux dont les services comprennent « Aide aux démarches administratives » ;
- sans les France services (programme « France Services » ou source « France Services », ou nom qui le dit), déjà
  affichées à partir de leur propre liste (france_services.py) ;
- un lieu en double (même nom, même adresse, même code postal) n'est gardé qu'une fois ;
- gardés : nom, adresse, code postal, commune, coordonnées, téléphone (publié en données ouvertes, affichable : règle du
  29 novembre 2026), site, programme Aidants Connect, lien de prise de rendez-vous, lieu itinérant, frais « payant »
  seulement (sans mention de gratuité). Ni courriel (souvent nominatif), ni horaires (format OpenStreetMap, non relu).

    python3 scripts/assistant/mediation_numerique.py
    python3 scripts/assistant/mediation_numerique.py --check   # fichiers par département à jour ? (lieux_departements.py)

Le fichier complet reste la source de vérité ; le script écrit ensuite mediation_numerique/<dép>.json et
voisins_departements.json (scripts/assistant/lieux_departements.py, PR E2).
"""
import csv, datetime, io, json, sys, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "mediation_numerique.json"
JEU = "https://www.data.gouv.fr/api/1/datasets/lieux-de-mediation-numerique-sur-le-territoire-national-fournis-par-la-cartographie-nationale/"
UA = {"User-Agent": "form2026-repertoire"}
CHAMPS = ["nom", "adresse", "code_postal", "commune", "lat", "lon", "tel", "site", "aidants_connect", "rdv", "itinerant", "payant"]


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()


def main():
    if "--check" in sys.argv:   # fichiers par département et table de voisinage : ceux que donne le fichier complet ?
        import lieux_departements
        sys.exit(lieux_departements.main())
    meta = json.loads(get(JEU))
    res = [r for r in meta["resources"] if r["format"] == "csv" and r["title"].endswith("-national.csv")]
    if not res: sys.exit("ressource CSV nationale introuvable ; rien n'est écrit")
    r = max(res, key=lambda r: r["last_modified"])
    lignes = list(csv.DictReader(io.StringIO(get(r["url"]).decode("utf-8-sig"))))
    vus, lieux, n_fs = set(), [], 0
    for l in lignes:
        if "Aide aux démarches administratives" not in (l.get("services") or ""): continue
        if "France Services" in (l.get("dispositif_programmes_nationaux") or "") or l.get("source") == "France Services" or "france services" in (l.get("nom") or "").lower():
            n_fs += 1; continue
        cle = ((l["nom"] or "").lower().strip(), (l["adresse"] or "").lower().strip(), l["code_postal"])
        if cle in vus: continue
        try: lat, lon = round(float(l["latitude"]), 5), round(float(l["longitude"]), 5)
        except ValueError: continue
        vus.add(cle)
        frais = l.get("frais_a_charge") or ""
        lieux.append([l["nom"].strip(), " ".join(x for x in (l["adresse"], l.get("complement_adresse")) if x).strip(), l["code_postal"], l["commune"],
                      lat, lon, l.get("telephone") or "", l.get("site_web", "").split("|")[0] if (l.get("site_web") or "").startswith("http") else "",
                      1 if "Aidants Connect" in (l.get("dispositif_programmes_nationaux") or "") else 0,
                      l.get("prise_rdv") if (l.get("prise_rdv") or "").startswith("http") else "",
                      1 if "Itinérant" in (l.get("itinerance") or "") and "Fixe" not in (l.get("itinerance") or "") else 0,
                      1 if "Payant" in frais and "Gratuit" not in frais else 0])
    SORTIE.write_text(json.dumps({"source": "Lieux de médiation numérique sur le territoire national (La Cartographie Nationale, data.gouv.fr, licence ouverte 2.0)",
                                  "jeu": meta.get("page", ""), "date": r["last_modified"][:10], "champs": CHAMPS, "lieux": lieux},
                                 ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(lieux)} lieux d'aide aux démarches gardés (hors {n_fs} France services), ressource du {r['last_modified'][:10]} ; {SORTIE.stat().st_size // 1024} Ko")
    # Fichiers par département et table de voisinage (PR E2), tirés du fichier complet qui vient d'être écrit.
    import lieux_departements
    lieux_departements.main()


if __name__ == "__main__":
    main()
