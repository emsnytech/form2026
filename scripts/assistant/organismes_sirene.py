#!/usr/bin/env python3
"""Nom de l'entité qui publie une démarche passée en nationale par portees_corrigees.json, lu dans la base Sirene :
donnees/assistant/organismes_sirene.json.

L'organisme déclaré sur Démarche Numérique (« Préfecture, sous-préfecture, DDETSPP, DRIEETS ») prête à confusion à côté de
« nationale ». Pour ces démarches seulement, la ligne sous le titre affiche le nom de l'unité légale qui publie la démarche,
lu à partir du SIRET de la démarche (slim du mois) dans l'API Recherche d'entreprises (DINUM, données Sirene de l'INSEE,
licence ouverte). Rien n'est écrit à la main ; l'organisme déclaré reste dans le détail du « ? ».
Une requête par SIREN, une à la fois. Si la réponse ne porte pas le SIREN demandé, le script s'arrête sans rien écrire.

    python3 scripts/assistant/organismes_sirene.py --slim ~/Documents/cartographie/assistant/slim_AAAAMMJJ.jsonl
    python3 scripts/assistant/organismes_sirene.py --slim … --verifier   # dit si le fichier est à jour

Référentiel des services (carte des démarches par département, consigne de phase 2, décision D5') : clé « services »,
pour les SIRET des démarches DN de l'index, la nature juridique de l'unité légale (catégorie juridique INSEE, niveau III),
l'état de l'établissement (A actif, F fermé) et son point. Relevé hors de la chaîne hebdomadaire, jamais par maj.py :

    python3 scripts/assistant/organismes_sirene.py --slim … --stock <dossier>   # stocks Sirene du mois (data.gouv.fr),
        StockUniteLegale_utf8.zip et StockEtablissement_utf8.zip (ou ul.zip et et.zip) téléchargés dans <dossier> : lus en flux,
        filtrés en local (environ 4 Go à télécharger, une dizaine de minutes de lecture) ; aucun appel d'API
    python3 scripts/assistant/organismes_sirene.py --slim … --nouveaux 50       # seulement les SIRET encore absents, par l'API
        Recherche d'entreprises (une requête à la fois, 2 s de pause, une minute d'attente après un refus 429)

Les coordonnées du stock (Lambert 93 en métropole, UTM dans les DOM) sont converties en latitude et longitude (WGS84).
"""
import argparse, csv, datetime, glob, io, json, math, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

D = Path(__file__).resolve().parents[2] / "donnees" / "assistant"
API = "https://recherche-entreprises.api.gouv.fr/search?"


def nom_sirene(siren):
    req = urllib.request.Request(API + urllib.parse.urlencode({"q": siren, "per_page": 1}),
                                 headers={"User-Agent": "form2026-repertoire (nom d'organisme public)"})
    res = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8")).get("results") or []
    if not res or res[0].get("siren") != siren or not (res[0].get("nom_complet") or "").strip():
        sys.exit(f"SIREN {siren} : pas de réponse qui porte ce SIREN ; rien n'est écrit")
    return " ".join(res[0]["nom_complet"].split())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slim", required=True); ap.add_argument("--verifier", action="store_true")
    ap.add_argument("--stock", default=None, help="dossier des stocks Sirene (unités légales, établissements) : référentiel des services")
    ap.add_argument("--nouveaux", type=int, default=None, help="relever par l'API au plus N SIRET absents du référentiel des services")
    A = ap.parse_args()
    if A.stock or A.nouveaux is not None: return services(A)
    nat = {c["id"] for c in json.loads((D / "portees_corrigees.json").read_text(encoding="utf-8"))["corrections"] if c["portee"] == "nat"}
    siret = {}
    with open(A.slim, encoding="utf-8") as f:
        for a in map(json.loads, f):
            if "DN-%d" % a[0] in nat and a[4]: siret["DN-%d" % a[0]] = a[4]
    organismes = {}
    for s in sorted(set(siret.values())):
        organismes[s] = {"siren": s[:9], "nom": nom_sirene(s[:9]), "lu_le": datetime.date.today().isoformat()}
        time.sleep(0.5)
    out = {"objet": "Nom de l'unité légale (Sirene) des démarches passées en nationale par portees_corrigees.json, lu par "
                    "scripts/assistant/organismes_sirene.py dans l'API Recherche d'entreprises ; lu par build_index.py (clé « on »).",
           "source": "https://recherche-entreprises.api.gouv.fr (DINUM, données Sirene de l'INSEE)",
           "demarches": dict(sorted(siret.items())), "organismes": organismes}
    f = D / "organismes_sirene.json"
    if "services" in json.loads(f.read_text(encoding="utf-8")): out["services"] = json.loads(f.read_text(encoding="utf-8"))["services"]
    if A.verifier:
        ancien = json.loads(f.read_text(encoding="utf-8"))
        sans_date = lambda d: (d["demarches"], {k: v["nom"] for k, v in d["organismes"].items()})
        if sans_date(ancien) != sans_date(out): sys.exit("organismes_sirene.json n'est plus à jour : relancer le script")
        print("organismes_sirene.json à jour"); return
    ecrire(f, out)
    for i, s in out["demarches"].items(): print(f"{i} : {s} → {organismes[s]['nom']}")


# --- référentiel des services : nature juridique, état et point ---------------------------------------------------------
def lambert93(x, y):
    n, c, xs, ys, e, l0 = 0.7256077650, 11754255.426, 700000.0, 12655612.050, 0.08181919112, math.radians(3)
    R = math.hypot(x - xs, y - ys); g = math.atan((x - xs) / (ys - y))
    lon = l0 + g / n; li = -1 / n * math.log(abs(R / c)); phi = 2 * math.atan(math.exp(li)) - math.pi / 2
    for _ in range(10): phi = 2 * math.atan(((1 + e * math.sin(phi)) / (1 - e * math.sin(phi))) ** (e / 2) * math.exp(li)) - math.pi / 2
    return math.degrees(phi), math.degrees(lon)


def utm(x, y, zone, sud):
    a, f, k0 = 6378137.0, 1 / 298.257222101, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2); x -= 500000.0; y -= 10000000.0 if sud else 0.0
    m = y / k0; mu = m / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * math.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * math.sin(4 * mu) + (151 * e1 ** 3 / 96) * math.sin(6 * mu)
    n1 = a / math.sqrt(1 - e2 * math.sin(p1) ** 2); t1 = math.tan(p1) ** 2; c1 = ep2 * math.cos(p1) ** 2
    r1 = a * (1 - e2) / (1 - e2 * math.sin(p1) ** 2) ** 1.5; d = x / (n1 * k0)
    lat = p1 - (n1 * math.tan(p1) / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                          + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / math.cos(p1)
    return math.degrees(lat), (zone - 1) * 6 - 180 + 3 + math.degrees(lon)


ZONES_DOM = {"971": (20, False), "972": (20, False), "977": (20, False), "978": (20, False), "973": (22, False),
             "974": (40, True), "976": (38, True), "975": (21, False)}


def point(x, y, dep):
    try: x, y = float(x), float(y)
    except (TypeError, ValueError): return None, None
    if dep in ZONES_DOM: lat, lon = utm(x, y, *ZONES_DOM[dep])
    elif dep and dep[:2] in ("97", "98"): return None, None
    else: lat, lon = lambert93(x, y)
    return round(lat, 5), round(lon, 5)


def dep_commune(c):
    c = (c or "").upper()
    return c[:3] if c[:2] in ("97", "98") else c[:2] or None


def flux(zipf):
    """Lignes d'un stock zippé, lues en flux (unzip -p), sans tout décompresser sur le disque."""
    p = subprocess.Popen(["unzip", "-p", zipf], stdout=subprocess.PIPE)
    yield from io.TextIOWrapper(p.stdout, encoding="utf-8", newline="")
    p.wait()


def sirets_index(slim):
    ix = {r["id"] for r in json.loads((D / "index.json").read_text(encoding="utf-8")) if r.get("k") == "dn"}
    with open(slim, encoding="utf-8") as f:
        return {a[4] for a in map(json.loads, f) if a[4] and a[4] != "0" * 14 and "DN-%d" % a[0] in ix}


def services(A):
    f = D / "organismes_sirene.json"; data = json.loads(f.read_text(encoding="utf-8"))
    sv = data.get("services") or {"champs_siret": ["etat", "lat", "lon", "dep"], "siret": {}, "siren": {}}
    voulus = sirets_index(A.slim)
    if A.stock:
        z = lambda *noms: next((p for n in noms for p in glob.glob(os.path.join(A.stock, n))), None)
        zul, zet = z("StockUniteLegale_utf8.zip", "ul.zip"), z("StockEtablissement_utf8.zip", "et.zip")
        if not zul or not zet: sys.exit("stocks Sirene introuvables dans " + A.stock)
        sirens = {s[:9] for s in voulus}; nj = {}
        lignes = flux(zul); tete = next(csv.reader([next(lignes)])); i_nj = tete.index("categorieJuridiqueUniteLegale")
        for l in lignes:
            if l[:9] in sirens: nj[l[:9]] = next(csv.reader([l]))[i_nj]
        et = {}
        lignes = flux(zet); tete = next(csv.reader([next(lignes)]))
        i = {k: tete.index(k) for k in ("siret", "etatAdministratifEtablissement", "codeCommuneEtablissement",
                                       "coordonneeLambertAbscisseEtablissement", "coordonneeLambertOrdonneeEtablissement")}
        for l in lignes:
            if l[:9] not in sirens: continue
            v = next(csv.reader([l]))
            if v[i["siret"]] not in voulus: continue
            dep = dep_commune(v[i["codeCommuneEtablissement"]]); lat, lon = point(v[i["coordonneeLambertAbscisseEtablissement"]], v[i["coordonneeLambertOrdonneeEtablissement"]], dep)
            et[v[i["siret"]]] = [v[i["etatAdministratifEtablissement"]], lat, lon, dep]
        sv = {"champs_siret": ["etat", "lat", "lon", "dep"], "source_stock": "Base Sirene des entreprises et de leurs établissements (INSEE, data.gouv.fr), stocks lus le "
              + datetime.date.today().isoformat(), "siret": dict(sorted(et.items())), "siren": dict(sorted(nj.items()))}
        print(f"stock Sirene : {len(voulus)} SIRET voulus, {len(et)} établissements trouvés ({sum(1 for v in et.values() if v[0] == 'F')} fermés, "
              f"{sum(1 for v in et.values() if v[1] is not None)} avec point) ; {len(nj)} unités légales sur {len(sirens)}")
    else:
        manquants = sorted(s for s in voulus if s not in sv["siret"])[:A.nouveaux]
        for s in manquants:
            for essai in range(5):
                try:
                    req = urllib.request.Request(API + urllib.parse.urlencode({"q": s, "per_page": 1}), headers={"User-Agent": "form2026-repertoire (organisme public)"})
                    res = json.loads(urllib.request.urlopen(req, timeout=30).read().decode("utf-8")).get("results") or []; break
                except urllib.error.HTTPError as e:
                    if e.code != 429: raise
                    time.sleep(60)
            else: sys.exit("refus répétés (429) : relancer plus tard ; rien n'est écrit")
            u = next((r for r in res if r.get("siren") == s[:9]), None)
            if u:
                sv["siren"][s[:9]] = u.get("nature_juridique") or ""
                e = next((m for m in u.get("matching_etablissements") or [] if m.get("siret") == s), None)
                if e:
                    lat, lon = e.get("latitude"), e.get("longitude")
                    sv["siret"][s] = [e.get("etat_administratif") or "", round(float(lat), 5) if lat else None, round(float(lon), 5) if lon else None,
                                      dep_commune(e.get("commune"))]
            time.sleep(2)
        print(f"API : {len(manquants)} SIRET relevés")
    data["services"] = sv
    ecrire(f, data)


def ecrire(f, data):
    """Indentation d'une ligne par organisme ; les SIRET et SIREN des services, une ligne chacun (diff lisible)."""
    sv = data.get("services"); base = {k: v for k, v in data.items() if k != "services"}
    txt = json.dumps(base, ensure_ascii=False, indent=1)
    if sv:
        lignes = lambda d: ",\n".join(f"   {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d.items())
        tete = {k: v for k, v in sv.items() if k not in ("siret", "siren")}
        corps = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in tete.items())
        txt = txt[:-2] + ',\n "services": {\n' + corps + ',\n  "siret": {\n' + lignes(sv["siret"]) + '\n  },\n  "siren": {\n' + lignes(sv["siren"]) + "\n  }\n }\n}"
    json.loads(txt)
    f.write_text(txt + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
