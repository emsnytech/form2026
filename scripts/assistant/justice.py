#!/usr/bin/env python3
"""Produit donnees/assistant/justice.json : les lieux de justice de « Où aller », avec leur adresse et leurs coordonnées.

Sources ouvertes, toutes en licence ouverte :
  1. Annuaire de l'administration (DILA, api-lannuaire.service-public.gouv.fr) : les fiches des lieux de justice (nom, lien
     vers la fiche, téléphone). Les fiches versées par le ministère de la Justice n'y ont ni adresse ni coordonnées ; seuls
     quelques points-justice ont une adresse, sans coordonnées : elle est géocodée (2).
  2. API Adresse de la Géoplateforme (IGN, data.geopf.fr/geocodage) : géocodage de ces adresses. Un résultat de score
     inférieur à 0,6, ou hors de la commune de la fiche, est écarté.
  3. Ministère de la Justice, data.gouv.fr, « Données géocodées des structures de la Justice » : adresse, coordonnées et
     téléphone des juridictions et des conseils départementaux de l'accès au droit (CDAD). La ressource retenue est la plus
     récente dont l'en-tête est celui des structures (TYPE;CODE_INSEE;…) : en mai 2026, une ressource de ce jeu porte en
     réalité le fichier des compétences.
  4. Ministère de la Justice, data.gouv.fr, « Liste des juridictions compétentes pour les communes de France » : pour
     chaque commune, le tribunal judiciaire, le tribunal de proximité, le conseil de prud'hommes et la cour d'appel
     compétents. L'Annuaire liste pour une commune tous les tribunaux judiciaires du département : il ne sert pas ici.

Le fichier garde le téléphone (publié par ces sources ouvertes, affiché comme contact du lieu) ; il figure pour cette raison
dans les exceptions de scripts/retirer_contacts.py. Aucune adresse électronique n'est gardée.

Une fiche de l'Annuaire est rapprochée de sa structure du ministère par type et nom normalisé, puis par type et commune
quand la commune n'a qu'une structure de ce type. Sans rapprochement, la fiche garde ce qu'elle a : pas d'épingle au centre
de la commune.

    python3 scripts/assistant/justice.py              # télécharge les sources et écrit le fichier
    python3 scripts/assistant/justice.py --couverture # écrit aussi la couverture par type (Markdown) sur la sortie
"""
import collections, csv, datetime, io, json, re, sys, unicodedata, urllib.parse, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "justice.json"
UA = {"User-Agent": "form2026-repertoire"}
ANNUAIRE = "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/api-lannuaire-administration/exports/json?"
GEOCODAGE = "https://data.geopf.fr/geocodage/search?"
JEU_ADRESSES = "https://www.data.gouv.fr/api/1/datasets/5369932fa3a729239d20410c/"
JEU_COMPETENCES = "https://www.data.gouv.fr/api/1/datasets/6392017edf7251532fda4bab/"
# Type de l'Annuaire → (type du ministère, libellé). Les types sans équivalent au ministère n'ont que l'Annuaire.
TYPES = {"tgi": ("TGI", "Tribunal judiciaire"), "ti": ("TPRX", "Tribunal de proximité"), "prudhommes": ("CPH", "Conseil de prud'hommes"),
         "cour_appel": ("CA", "Cour d'appel"), "tribunal_commerce": ("TCO", "Tribunal de commerce"), "tae": ("TAE", "Tribunal des activités économiques"),
         "ta": ("TA", "Tribunal administratif"), "caa": ("CAA", "Cour administrative d'appel"), "cdad": ("CDAD", "Conseil départemental de l'accès au droit"),
         "mjd": (None, "Maison de justice et du droit"), "point_justice": (None, "Point-justice")}
CHAMPS = ["type", "nom", "adresse", "insee", "lat", "lon", "tel", "fiche"]


def lit(v):
    if isinstance(v, str):
        try: return json.loads(v)
        except ValueError: return v
    return v or []


def norm(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower().replace("'", " ")
    s = re.sub(r"\b(de|du|des|la|le|les|d|l|sur|en|et)\b", " ", s)
    return " ".join(re.findall(r"[a-z0-9]+", s))


def get(url, binaire=False):
    r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300).read()
    return r if binaire else json.loads(r)


def ressource(jeu, entete):
    """Ressource CSV la plus récente du jeu dont la première ligne commence par `entete`."""
    meta = get(jeu)
    for r in sorted((r for r in meta["resources"] if r.get("format") == "csv"), key=lambda r: r["last_modified"], reverse=True):
        brut = get(r["url"], binaire=True).decode("utf-8-sig")
        if brut.lstrip().startswith(entete):
            return list(csv.DictReader(io.StringIO(brut), delimiter=";")), r["last_modified"][:10], r["url"]
    sys.exit(f"aucune ressource CSV de {jeu} ne commence par « {entete} »")


def tel(v):
    v = re.sub(r"\D", "", v or "")
    return " ".join(v[i:i + 2] for i in range(0, 10, 2)) if len(v) == 10 else ""


def geocoder(adresse, insee):
    q = urllib.parse.urlencode({"q": adresse, "citycode": insee, "limit": 1})
    try:
        f = (get(GEOCODAGE + q).get("features") or [None])[0]
    except Exception:
        return None
    if not f or f["properties"].get("score", 0) < 0.6 or f["properties"].get("citycode") != insee:
        return None
    lon, lat = f["geometry"]["coordinates"]
    return round(lat, 6), round(lon, 6)


def main():
    couverture = "--couverture" in sys.argv
    jour = datetime.date.today().isoformat()
    ou = " OR ".join(f'search(pivot,"{t}")' for t in TYPES)
    fiches = get(ANNUAIRE + urllib.parse.urlencode({"where": ou, "select": "id,nom,pivot,code_insee_commune,adresse,telephone,url_service_public"}))
    srj, date_srj, url_srj = ressource(JEU_ADRESSES, "TYPE;CODE_INSEE")
    comp, date_comp, url_comp = ressource(JEU_COMPETENCES, "Commune;")
    cx, cy = [k for k in srj[0] if k.startswith("COORDONN")]
    voie = next(k for k in srj[0] if k.startswith("NUM") and "VOIE" in k)

    # Structures du ministère, indexées par (type, nom normalisé) et (type, commune).
    par_nom, par_commune, par_num = {}, collections.defaultdict(list), {}
    for s in srj:
        try: lat, lon = float(s[cy]), float(s[cx])
        except ValueError: lat = lon = None
        adr = ", ".join(x for x in [s[voie].strip().title() if s[voie].strip().isupper() else s[voie].strip(), s["LIEU_DIT"].strip(),
                                    f"{s['CODE_POSTAL'].strip()} {s['LIGNE_D_ACHEMINEMENT'].strip().title()}".strip()] if x)
        x = {"type": s["TYPE"], "nom": s["NOM_ETABLISSEMENT"].strip(), "adresse": adr, "insee": s["CODE_INSEE"].strip().zfill(5),
             "lat": lat, "lon": lon, "tel": tel(s["NU_TEL"]), "num": s["NUM"].strip()}
        par_nom[(x["type"], norm(x["nom"]))] = x
        par_commune[(x["type"], x["insee"])].append(x)
        par_num[x["num"]] = x

    lieux, cle, stats = [], {}, collections.defaultdict(collections.Counter)
    for f in fiches:
        types = [p.get("type_service_local") for p in lit(f["pivot"]) if p.get("type_service_local") in TYPES]
        if not types:
            continue
        t = types[0]; tm = TYPES[t][0]
        ad = [a for a in lit(f["adresse"]) if isinstance(a, dict)]
        a = next((a for a in ad if a.get("type_adresse") == "Adresse"), ad[0] if ad else {})
        adresse = ", ".join(x for x in [a.get("numero_voie"), " ".join(x for x in [a.get("code_postal"), a.get("nom_commune")] if x)] if x) if a.get("numero_voie") else ""
        insee = (f.get("code_insee_commune") or "").zfill(5)
        lat = lon = None; methode = "sans adresse"
        try: lat, lon = float(a.get("latitude")), float(a.get("longitude")); methode = "coordonnées de l'Annuaire"
        except (TypeError, ValueError): pass
        s = None
        if tm:
            s = par_nom.get((tm, norm(f["nom"])))
            if not s and len(par_commune.get((tm, insee), [])) == 1: s = par_commune[(tm, insee)][0]
        if lat is None:
            if s and s["lat"] is not None:
                lat, lon, adresse = s["lat"], s["lon"], s["adresse"] or adresse; methode = "adresse du ministère de la Justice"
        if lat is None and adresse:
            g = geocoder(adresse, insee)
            if g: lat, lon = g; methode = "adresse géocodée"
            else: methode = "adresse sans coordonnées"
        stats[t][methode] += 1; stats[t]["n"] += 1
        # Sans coordonnées, le lieu n'est pas gardé : « Où aller » interroge l'Annuaire en direct pour les maisons de justice
        # et les points-justice d'une commune, et n'en fait pas d'épingle.
        if lat is None:
            continue
        tels = [x.get("valeur") for x in lit(f.get("telephone")) if isinstance(x, dict) and x.get("valeur")]
        if s: cle[s["num"]] = len(lieux)
        lieux.append([t, f["nom"].strip(), adresse, insee, round(lat, 5), round(lon, 5), tel(tels[0]) if tels else (s["tel"] if s else ""), f.get("url_service_public") or ""])

    # Structures du ministère sans fiche dans l'Annuaire (juridictions compétentes surtout) : ajoutées, sans lien de fiche.
    inverse = {v: k for k, (v, _) in TYPES.items() if v}
    for num, s in par_num.items():
        if num in cle or s["type"] not in inverse or s["lat"] is None:
            continue
        cle[num] = len(lieux)
        lieux.append([inverse[s["type"]], s["nom"], s["adresse"], s["insee"], round(s["lat"], 5), round(s["lon"], 5), s["tel"], ""])
        stats[inverse[s["type"]]]["ministère seul"] += 1

    # Compétences : commune → [tribunal judiciaire, tribunal de proximité, conseil de prud'hommes, cour d'appel] (index dans lieux).
    colonnes = [("N° TJ",), ("N° TPRX",), ("N° CPH",), ("N° CA",)]
    groupes, manquants, n_communes = collections.defaultdict(list), 0, 0
    for r in comp:
        v = tuple(cle.get((r.get(c[0]) or "").strip()) for c in colonnes)
        if v[0] is None: manquants += 1
        if all(x is None for x in v): continue
        groupes[v].append(r["Commune"].strip().zfill(5)); n_communes += 1
    sortie = {
        "objet": "Lieux de justice de « Où aller » : fiches de l'Annuaire de l'administration, adresse et coordonnées du ministère de la Justice, compétence par commune. Produit par scripts/assistant/justice.py.",
        "date_extraction": jour,
        "sources": {"annuaire": {"nom": "Annuaire de l'administration (DILA)", "date": jour},
                    "structures": {"nom": "Données géocodées des structures de la Justice (ministère de la Justice)", "date": date_srj, "url": url_srj},
                    "competences": {"nom": "Liste des juridictions compétentes pour les communes de France (ministère de la Justice)", "date": date_comp, "url": url_comp},
                    "geocodage": {"nom": "API Adresse de la Géoplateforme (IGN)", "date": jour}},
        "types": {k: v[1] for k, v in TYPES.items()},
        "champs": CHAMPS, "lieux": lieux,
        # Chaque groupe : les lieux compétents (index dans « lieux », null si aucun), puis les codes INSEE des communes.
        "competences_champs": ["tribunal_judiciaire", "tribunal_proximite", "prudhommes", "cour_appel", "communes"],
        "competences": [list(v) + [" ".join(sorted(c))] for v, c in sorted(groupes.items(), key=lambda x: x[1][0])],
    }
    SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{SORTIE.relative_to(RACINE)} : {len(lieux)} lieux, {n_communes} communes ({manquants} sans tribunal judiciaire rapproché), {SORTIE.stat().st_size // 1024} Ko")
    if couverture:
        print("\n| Type (Annuaire) | Fiches | Coordonnées de l'Annuaire | Adresse du ministère | Adresse géocodée | Adresse sans coordonnées | Sans adresse | Ministère seul |")
        print("|---|---|---|---|---|---|---|---|")
        for t in TYPES:
            c = stats[t]
            k = ["n", "coordonnées de l'Annuaire", "adresse du ministère de la Justice", "adresse géocodée", "adresse sans coordonnées", "sans adresse", "ministère seul"]
            print(f"| {TYPES[t][1]} (`{t}`) | " + " | ".join(str(c[x]) for x in k) + " |")


if __name__ == "__main__":
    main()
