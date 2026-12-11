#!/usr/bin/env python3
"""Référentiel des services de Démarche Numérique : qui instruit, où, à quel échelon (carte des démarches par département).

Consigne « carte des démarches par département », phase 2, PR A (9 décembre 2026). Un service = une **identité** (SIRET
de confiance, sinon intitulé normalisé) dans un **département du lieu** ; il a un ou plusieurs **lieux** (marqueurs de la
carte). Les règles d'organisme viennent de services.py, qui les importe des scripts existants.

Entrées (aucun appel réseau) :
  - donnees/assistant/index.json : démarches DN, `dep`, `po`, `fe` (le périmètre : locales `po = dep` ouvertes) ;
  - slim le plus récent (<carto>/assistant/slim_AAAAMMJJ.jsonl) : SIRET, organisme, nom du service (10e colonne) ;
  - donnees/assistant/contacts_dn/ : adresse et point du contact publié par chaque démarche ;
  - donnees/assistant/annuaire_siret.json : fiches de l'Annuaire de l'administration par SIRET, points des familles ;
  - donnees/assistant/organismes_sirene.json : nature juridique (SIREN), état et point de l'établissement (SIRET),
    relevés hors de la chaîne hebdomadaire (organismes_sirene.py --stock) ;
  - donnees/assistant/services_corrections.json : corrections éditoriales d'identité (liste plafonnée, relue) ;
  - donnees/assistant/operateurs_nationaux.json : opérateurs nationaux dont le siège est dans un département (liste
    éditoriale plafonnée, PR C) : rangs des services correspondants dans « operateurs_nationaux » de services_dn.json.

Règles (décisions D1' à D12 de la consigne de phase 2) :
  - SIRET de confiance : l'Annuaire lui donne une seule famille et aucune fiche d'administration centrale, OU sa famille
    dominante fait au moins 50 % de ses démarches ET son premier département au moins 80 %. `00000000000000` jamais ;
  - identité (D2') : le SIRET de confiance l'emporte, sauf (a) correction éditoriale, (b) établissement ou commune nommés
    (NOMMES), (c) deux signaux sur trois d'accord entre eux contre le SIRET : famille de l'intitulé, famille du nom du
    service, fiche de l'Annuaire de cette famille à moins de 200 m du point ;
  - lieu (D1', D4) : département du code postal (jamais `service.departement`, qui est celui de l'établissement du SIRET) ;
    grappes de points à moins de 80 m, lieux d'une même identité à moins de 200 m réunis ;
  - point (D3') : contact → même adresse normalisée → lieu principal du service → Annuaire (même département) → Sirene
    (même département, établissement ouvert). Adresse de gestion (TSA, CS d'un autre département) : aucun point ;
  - échelon (D5') : nature juridique d'abord, familles ensuite ; périmètre `pm` (D11').

Sorties : donnees/assistant/services_dn.json ; champs `sv` (rang du service) et `dl` (département du lieu, sous-ensemble
« local », voir champ_dl) des démarches du périmètre dans index.json, rien d'autre n'y change. Lignes « ALERTE : … » (seuils `services_dn` de sources.json) reprises par maj.py.

    python3 scripts/assistant/services_dn.py [--carto ~/Documents/cartographie] [--slim <slim>] [--conflits <csv>]
"""
import argparse, collections, csv, glob, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import services as S  # noqa: E402

RACINE, D = S.RACINE, S.D
ZERO = "0" * 14
SEUIL_LIEU, SEUIL_IDENTITE, SEUIL_SIGNAL = 80, 200, 200
PART_DOMINANTE, PART_DEPARTEMENT = 0.5, 0.8
PM_CODES = list(S.PM)
SOURCES_POINT = ["contact", "adresse identique", "lieu principal", "Annuaire", "Sirene"]


# --- entrées -----------------------------------------------------------------------------------------------------------
def lire_contacts(dossier):
    ct = {}
    for f in sorted(glob.glob(str(dossier / "*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8")); C = d["champs"]
        for k, v in d["demarches"].items(): ct[k] = dict(zip(C, v))
    return ct


def _f(x):
    try: return None if x in (None, "") else float(x)
    except (TypeError, ValueError): return None


def cle_ministere(l):
    """Normalisation de ministeres.json : apostrophe droite → typographique, espaces réduits, casse ignorée."""
    return " ".join(str(l).replace("'", "’").split()).casefold()


def lire_ministeres_catalogue():
    """{DN-id: ministère déclaré} du catalogue FORM (app_demarches_*.json, champ « ministere »)."""
    out = {}
    for f in sorted(RACINE.glob("app_demarches_*.json")):
        for x in json.loads(f.read_text(encoding="utf-8")):
            if x.get("ministere"): out["DN-%s" % x["demarche"]] = x["ministere"]
    return out


def table_ministeres(data):
    """(familles [[code, libellé, groupe]], {libellé normalisé: rang de famille}, rang de « Non renseigné »). Arrêt si un libellé
    est dans deux familles (deux variantes du même ministère laissées à part)."""
    fam, rang = data["familles"], {}
    for i, f in enumerate(fam):
        for l in f["libelles"]:
            k = cle_ministere(l)
            if k in rang and rang[k] != i: sys.exit(f"ministeres.json : « {l} » dans deux familles ({fam[rang[k]]['code']}, {f['code']})")
            rang[k] = i
    nr = [i for i, f in enumerate(fam) if f["groupe"] == "non_renseigne"]
    if len(nr) != 1: sys.exit("ministeres.json : une seule famille du groupe « non_renseigne » attendue")
    return [[f["code"], f["libelle"], f["groupe"]] for f in fam], rang, nr[0]


def codes_ministere(labels, rang, nr):
    """Rangs des familles d'une démarche (une fois par famille, triés) ; « Non renseigné » sans libellé ; None si un libellé
    n'est pas dans la table."""
    if not labels: return [nr]
    k = [rang.get(cle_ministere(l)) for l in labels]
    return None if None in k else sorted(set(k))


def lignes(index, slim, contacts, date_ref, mins=None):
    """Une ligne par démarche DN de l'index (le SIRET de confiance se juge sur toutes), `perim` pour le périmètre D9."""
    out = []
    for x in index:
        if x.get("k") != "dn": continue
        a = slim.get(int(x["id"][3:]))
        if not a: continue
        c = contacts.get(x["id"]) or {}
        out.append({"id": x["id"], "titre": a[8] or x.get("t") or "", "organisme": a[5] or "", "service_nom": (a[9] if len(a) > 9 else "") or "",
                    "siret": a[4] or "", "departement_siret": a[7] or "", "dossiers": a[3] or 0, "dep": x.get("dep"), "po": x.get("po"), "fe": x.get("fe") or "",
                    "adr": c.get("adresse") or "", "lat": _f(c.get("lat")), "lon": _f(c.get("lon")),
                    "perim": x.get("po") == "dep" and (not x.get("fe") or x["fe"] > date_ref), "ouverte": not x.get("fe") or x["fe"] > date_ref,
                    # ministères déclarés (PR H) : catalogue et champ z de l'index, sans doublon
                    "min": sorted(set(x.get("z") or []) | ({(mins or {})[x["id"]]} if x["id"] in (mins or {}) else set()))})
    return out


class Annuaire:
    def __init__(self, data):
        C = data["champs"]
        self.siret = {s: [dict(zip(C, f)) for f in l] for s, l in data["siret"].items()}
        self.grille = collections.defaultdict(list)
        for fam, lat, lon, dep in data["familles"]:
            self.grille[(round(lat * 100), round(lon * 100))].append((set(fam.split("|")), (lat, lon)))

    def famille(self, s):
        """Famille du SIRET quand toutes ses fiches donnent la même ; aucune si une fiche est d'administration centrale."""
        l = self.siret.get(s)
        if not l or any(a["centrale"] for a in l): return None
        f = {S.PIV[t] for a in l for t in a["types"] if t in S.PIV}
        return next(iter(f)) if len(f) == 1 else None

    def familles_proches(self, pt, seuil=SEUIL_SIGNAL):
        if not pt: return set()
        out = set()
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for fams, p in self.grille.get((round(pt[0] * 100) + i, round(pt[1] * 100) + j), ()):
                    if S.dist(pt, p) < seuil: out |= fams
        return out


# --- calcul ------------------------------------------------------------------------------------------------------------
def confiance(rows, ann):
    """Verdict par SIRET (rapport de phase 1, § 2), sur toutes les démarches DN de l'index."""
    par = collections.defaultdict(list)
    for r in rows:
        if r["siret"]: par[r["siret"]].append(r)
    out = {}
    for s, l in par.items():
        c = collections.Counter(r["fam"] for r in l)
        dom, nd = c.most_common(1)[0]
        if dom == S.AUTRE and len(c) > 1: dom, nd = [x for x in c.most_common() if x[0] != S.AUTRE][0]
        cd = collections.Counter(r["d4"] for r in l if r["d4"])
        pdep = cd.most_common(1)[0][1] / sum(cd.values()) if cd else 1.0
        fa = ann.famille(s)
        part = nd / len(l)
        regle = (part >= PART_DOMINANTE and pdep >= PART_DEPARTEMENT)
        out[s] = {"fa": fa, "dom07": dom, "fam": fa or dom, "part": part, "pdep": pdep, "n": len(l), "familles": dict(c),
                  "conf": s != ZERO and (bool(fa) or regle), "motif": "zéro" if s == ZERO else ("Annuaire" if fa else ("règle 07 et département" if regle else
                  ("famille dominante sous 50 %" if part < PART_DOMINANTE else "démarches réparties entre départements")))}
    return out


def identite(r, c, ann, corr):
    """(identité, famille du service, motif). Voir D2' dans l'en-tête."""
    k = (r["siret"], S.nrm(r["organisme"]))
    if k in corr:
        x = corr[k]
        if x.get("siret"): return "S:" + x["siret"], x["famille"], "correction éditoriale"
        return "L:" + S.nrm(x["intitule"]), x["famille"], "correction éditoriale"
    label = "L:" + S.nrm(r["organisme"] or r["cnom"] or "organisme non precise")
    if not (c and c["conf"]): return label, r["fam"], "intitulé (SIRET hors confiance)" if r["siret"] else "intitulé (sans SIRET)"
    fs = c["fam"]
    if r["fam"] in S.NOMMES and S.grp(r["fam"]) != S.grp(fs): return label, r["fam"], "établissement ou commune nommés"
    s1, s2 = r["fam"], r["fam_nom"]
    # l'adresse ne départage rien si une fiche de la famille du SIRET est aussi à moins de 200 m (préfecture et cellule de
    # la DDT au même 181 rue de Bourgogne)
    s3 = set() if fs in r["fam_proches"] else r["fam_proches"]
    for f in {s1, s2} - {S.AUTRE, fs}:
        votes = (s1 == f) + (s2 == f) + (f in s3)
        if votes >= 2:
            r["nom_ident"] = r["organisme"] if s1 == f else r["service_nom"]
            return "L:" + S.nrm(r["nom_ident"]), f, "deux signaux contre le SIRET"
    return "S:" + r["siret"], fs, "SIRET de confiance"


def construire(rows, ann, sirene, corr):
    """Calcule les services : liste de dicts (clé, dep, nom, famille, échelon, SIRET, démarches, lieux) et verdicts SIRET."""
    ss, se = sirene.get("siret", {}), sirene.get("siren", {})
    for r in rows:
        r["fam"] = S.famille(r["organisme"], r["service_nom"]); r["fam_nom"] = S.famille_nom_service(r["service_nom"]) if r["service_nom"] else S.AUTRE
        r["cnom"] = ""
        r["gestion"] = bool(r["adr"]) and S.adresse_de_gestion(r["adr"], r["dep"])
        dcp = S.dep_cp(S.cp(r["adr"])) if not r["gestion"] else None
        if not dcp and not r["gestion"] and r["lat"] is not None: dcp = S.dep_point(r["lat"], r["lon"])   # point sans code postal
        r["d4"] = dcp or r["dep"]   # D4 : code postal ou point, sinon département de l'index ; jamais service.departement
    conf = confiance(rows, ann)
    # Démarches de portée inconnue (po « inc ») qu'une correction éditoriale marquée « portee_inconnue » rattache à un service
    # (ENSM de Prémanon, sans SIRET dans l'export) : elles entrent dans le référentiel ; dep et po ne changent pas.
    for r in rows:
        if not r["perim"] and r["po"] == "inc" and r.get("ouverte", True) and (r["siret"], S.nrm(r["organisme"])) in corr.get("inconnue", ()): r["perim"] = True
    P = [r for r in rows if r["perim"]]
    for r in P:
        r["nom_ident"] = None
        r["pt"] = (r["lat"], r["lon"]) if r["lat"] is not None and not r["gestion"] and S.dans_boite(r["d4"], r["lat"], r["lon"]) else None
        r["src"] = "contact" if r["pt"] else None
        r["fam_proches"] = {f for f in ann.familles_proches(r["pt"])}
        r["ident"], r["famS"], r["motif"] = identite(r, conf.get(r["siret"]), ann, corr)
        r["an"] = None if r["gestion"] else S.adr_norm(r["adr"], r["d4"])
    # même adresse normalisée qu'une démarche géolocalisée
    pa = {}
    for r in P:
        if r["pt"] and r["an"]: pa.setdefault(r["an"], r["pt"])
    for r in P:
        if not r["pt"] and r["an"] in pa: r["pt"] = pa[r["an"]]; r["src"] = "adresse identique"
    # lieux : grappes de points dans le département, puis lieux d'une même identité réunis
    for r in P: r["lieu"] = ("P", round(r["pt"][0], 3), round(r["pt"][1], 3), r["d4"]) if r["pt"] else None

    def grappes(groupes, seuil):
        for l in groupes:
            centres = []
            for r in sorted(l, key=lambda r: (r["src"] != "contact", r["pt"])):
                for c in centres:
                    if S.dist(c[0], r["pt"]) < seuil: r["lieu"] = c[1]; break
                else: centres.append((r["pt"], r["lieu"]))
    for cle, seuil in ((lambda r: r["d4"], SEUIL_LIEU), (lambda r: (r["ident"], r["d4"]), SEUIL_IDENTITE)):
        par = collections.defaultdict(list)
        for r in P:
            if r["pt"]: par[cle(r)].append(r)
        grappes(par.values(), seuil)
    # services : identité × département du lieu
    SV = collections.defaultdict(list)
    for r in P: SV[(r["ident"], r["d4"])].append(r)
    famk = lambda k: collections.Counter(r["famS"] for r in SV[k]).most_common(1)[0][0]
    lieuxk = lambda k: {r["lieu"] for r in SV[k] if r["lieu"]}
    # même SIREN, un lieu commun, même groupe de familles (hors administration centrale) : un seul service
    par = collections.defaultdict(list)
    for k in SV:
        if k[0].startswith("S:") and "administration centrale" not in famk(k): par[(k[0][2:11], k[1], S.grp(famk(k)))].append(k)
    for l in par.values():
        l.sort(key=lambda k: -len(SV[k]))
        for k in l[1:]:
            cible = next((c for c in l if c != k and c in SV and lieuxk(c) & lieuxk(k)), None)
            if cible:
                for r in SV.pop(k): r["fusion"] = "même SIREN, même lieu"; SV[cible].append(r)
    # un intitulé sans SIRET de confiance rejoint le service SIRET du même lieu (même famille, sinon même groupe), ou,
    # sans lieu, le seul service de sa famille dans le département (familles à un service par département)
    sk = [k for k in SV if k[0].startswith("S:")]
    for k in [k for k in SV if k[0].startswith("L:")]:
        f = famk(k)
        if f == S.AUTRE: continue
        L = lieuxk(k)
        if L:
            cand = [x for x in sk if x[1] == k[1] and lieuxk(x) & L and S.grp(famk(x)) == S.grp(f)]
            cand = [x for x in cand if famk(x) == f] or cand
        elif f in S.UNIQUE_DEP: cand = [x for x in sk if x[1] == k[1] and famk(x) == f]
        else: cand = []
        if len(cand) > 1 or (cand and f in PLUSIEURS_PAR_LIEU):
            m = set().union(*[mots(r["organisme"]) | mots(r["service_nom"]) for r in SV[k]])
            sc = [(len(m & set().union(*[mots(r["organisme"]) for r in SV[x]], *[mots(a["nom"]) for a in ann.siret.get(x[0][2:], [])])), x) for x in cand]
            best = max(sc)[0]
            cand = [x for v, x in sc if v == best] if best > 0 else ([] if f in PLUSIEURS_PAR_LIEU else cand)
        if len(cand) == 1:
            for r in SV.pop(k): r["fusion"] = "intitulé rattaché" + (" (même lieu)" if L else " (seul service de sa famille)"); SV[cand[0]].append(r)
    # démarche sans point : lieu principal du service ; sinon Annuaire, puis Sirene (même département, ouvert)
    for k, l in SV.items():
        nb = collections.Counter(r["lieu"] for r in l if r["lieu"])
        for r in l:
            if r["lieu"] or r["gestion"]: continue
            if nb: r["lieu"] = nb.most_common(1)[0][0]; r["src"] = "lieu principal"; continue
            s = k[0][2:] if k[0].startswith("S:") else None
            a = [x for x in ann.siret.get(s, []) if x["lat"] is not None] if s else []
            e = ss.get(s) if s else None
            if len(a) == 1 and a[0]["dep"] == k[1] and S.dans_boite(k[1], a[0]["lat"], a[0]["lon"]):
                r["pt"] = (a[0]["lat"], a[0]["lon"]); r["src"] = "Annuaire"
            elif e and e[0] == "A" and e[1] is not None and e[3] == k[1] and S.dans_boite(k[1], e[1], e[2]):
                r["pt"] = (e[1], e[2]); r["src"] = "Sirene"
            if r["pt"]: r["lieu"] = ("P", round(r["pt"][0], 3), round(r["pt"][1], 3), k[1]); nb[r["lieu"]] += 1
    services = []
    for k, l in SV.items():
        fam = famk(k); s = k[0][2:] if k[0].startswith("S:") else None
        dep = k[1] or collections.Counter(r["d4"] for r in l).most_common(1)[0][0]
        nom, src_nom = nom_service(s, fam, dep, l, ann, corr.get("noms"))
        nj = se.get(s[:9]) if s else None
        lieux = collections.OrderedDict()
        for r in sorted(l, key=lambda r: (r["src"] != "contact", r["id"])):
            if r["lieu"] and r["lieu"] not in lieux: lieux[r["lieu"]] = r
        services.append({"cle": k, "dep": dep, "nom": nom, "src_nom": src_nom, "fam": fam, "nj": nj,
                         "ech": S.echelon(fam, [r["organisme"] for r in l], nj), "siret": s, "rows": l, "lieux": lieux})
    services.sort(key=lambda x: (dep_tri(x["dep"]), S.nrm(x["nom"]), x["cle"][0]))
    for r in P: r["pm"] = S.perimetre(r["titre"], r["organisme"], r["famS"])
    return services, conf


GENERIQUES = set("des les du de la et centre val loire ministere direction directions departementale departementales departemental regionale "
                 "regional service services etat cite administrative bureau pole unite".split())
GENERIQUES |= {w for v in list(S.DEPMOD.DEPARTEMENTS.values()) + list(S.DEPMOD.REGIONS) for w in S.nrm(v).split()}   # « loiret » ne départage rien
PLUSIEURS_PAR_LIEU = {"direction départementale", "service régional de l'État"}   # cités administratives : DDT, DDETS, DDPP au même lieu


def mots(x):
    return {w for w in S.nrm(x).split() if len(w) > 2 and w not in GENERIQUES}


def dep_tri(d):
    return (len(d or ""), d or "")


def nom_service(s, fam, dep, l, ann, noms=None):
    """Nom : nom corrigé par l'éditeur (services_corrections.json, « noms ») ; sinon fiche de l'Annuaire du même SIRET **et du
    même département** (même famille, fiche institutionnelle SIL plutôt que guichet, la plus proche du point) ; sinon
    l'intitulé le plus fréquent, après ceux qui ne nomment pas un autre département et, pour un service identifié par son
    SIRET, ceux dont la famille s'accorde avec celle du service (relecture de la PR B : « Direction départementale des
    territoires de la Meuse » ne nomme plus le service parisien de la DRIEAT)."""
    if noms and (s, dep) in noms: return noms[(s, dep)], "correction"
    if s and s in ann.siret:
        c = [a for a in ann.siret[s] if a["dep"] == dep]
        c = [a for a in c if fam in {S.PIV.get(t) for t in a["types"]}] or c
        c = [a for a in c if a["categorie"] == "SIL"] or c
        if c:
            if len({a["nom"] for a in c}) == 1: return c[0]["nom"], "Annuaire"
            pt = next((r["pt"] for r in l if r["pt"]), None)
            avec = [a for a in c if a["lat"] is not None]
            if pt and avec: return min(avec, key=lambda a: S.dist((a["lat"], a["lon"]), pt))["nom"], "Annuaire"
    g = collections.defaultdict(collections.Counter)
    for r in l:
        n = r.get("nom_ident") or r["organisme"]; g[S.nrm(n)][n.strip()] += 1
    def rang(c):
        n = c.most_common(1)[0][0]
        ailleurs = any(S.code_dep_nomme(x) not in (None, dep) for x in S.deps_du_nom(n))
        f = S.famille(n)
        accord = (0 if f == fam else 1 if f == S.AUTRE else 2) if s else 0
        return (ailleurs, accord, -sum(c.values()))
    best = min(g.values(), key=rang)
    return best.most_common(1)[0][0] or "Organisme non précisé", "intitulé"


# --- sorties -----------------------------------------------------------------------------------------------------------
def adresse_lieu(l, lieu):
    c = collections.Counter(" ".join(r["adr"].split()) for r in l if r["lieu"] == lieu and r["adr"] and r["src"] in ("contact", "adresse identique"))
    return c.most_common(1)[0][0] if c else ""


def operateurs(data):
    """Clés (SIRET ou SIREN) de operateurs_nationaux.json, après contrôle du plafond et de la forme."""
    l = data["operateurs"]
    if len(l) > data["plafond"]: sys.exit(f"operateurs_nationaux.json : {len(l)} opérateurs, plafond {data['plafond']}")
    bad = [o.get("cle") for o in l if not re.fullmatch(r"\d{9}|\d{14}", o.get("cle") or "")]
    if bad: sys.exit(f"operateurs_nationaux.json : clé ni SIRET ni SIREN : {bad}")
    return {o["cle"] for o in l}


def est_operateur(siret, cles):
    return bool(siret) and (siret in cles or siret[:9] in cles)


def publier(services, P, date_ref, sirene=None, ops=None, mins=None):
    sys.path.insert(0, str(RACINE / "scripts")); from retirer_contacts import masquer_donnees
    fams = sorted({x["fam"] for x in services}); ss = (sirene or {}).get("siret", {})
    out_s, sv, inconnus = [], {}, collections.Counter()
    fam_m, rang_m, nr_m = table_ministeres(mins) if mins else ([], {}, None)
    for i, x in enumerate(services):
        lieux = list(x["lieux"])
        L = []
        for lieu in lieux:
            r0 = x["lieux"][lieu]
            pts = [r["pt"] for r in x["rows"] if r["lieu"] == lieu and r["pt"]]
            lat = round(sum(p[0] for p in pts) / len(pts), 5); lon = round(sum(p[1] for p in pts) / len(pts), 5)
            src = collections.Counter(r["src"] for r in x["rows"] if r["lieu"] == lieu).most_common(1)[0][0]
            L.append([lat, lon, masquer_donnees(adresse_lieu(x["rows"], lieu)), SOURCES_POINT.index(src)])
        dem = []
        for r in sorted(x["rows"], key=lambda r: int(r["id"][3:])):
            li = lieux.index(r["lieu"]) if r["lieu"] else (-2 if r["gestion"] else -1)
            d = [int(r["id"][3:]), li, PM_CODES.index(r["pm"])]
            if mins:
                k = codes_ministere(r.get("min") or [], rang_m, nr_m)
                if k is None: inconnus.update(l for l in r["min"] if cle_ministere(l) not in rang_m); k = [nr_m]
                d.append(k[0] if len(k) == 1 else k)
            dem.append(d); sv[r["id"]] = i
        out_s.append([x["dep"], masquer_donnees(x["nom"]), 1 if x["src_nom"] == "Annuaire" else 0, fams.index(x["fam"]), x["ech"], x["siret"] or "", L, dem])
    return {"objet": "Référentiel des services de Démarche Numérique pour la carte des démarches par département (scripts/assistant/services_dn.py). "
                     "Un service = une identité (SIRET de confiance, sinon intitulé) dans le département du lieu ; ses lieux sont les marqueurs de la carte. "
                     "Le département est celui du code postal ou du point, jamais service.departement de Démarche Numérique (département de l'établissement du SIRET). "
                     "« operateurs_nationaux » : rangs des services dont le SIRET est dans operateurs_nationaux.json (liste éditoriale) ; la page les range "
                     "avec les organismes nationaux, hors de la carte.",
            "date": date_ref,
            "sources": "index.json et slim du descriptif (Démarche Numérique, data.gouv.fr) ; contact publié par chaque démarche (contacts_dn) ; "
                       "Annuaire de l'administration (DILA, licence ouverte) ; Sirene (INSEE, nature juridique, état et point de l'établissement)",
            "champs_service": ["dep", "nom", "nom_annuaire", "famille", "echelon", "siret", "lieux", "demarches"],
            "champs_lieu": ["lat", "lon", "adresse", "source_point"], "sources_point": SOURCES_POINT,
            "champs_demarche": ["numero", "lieu (-1 sans adresse localisée, -2 adresse de gestion)", "perimetre"] + (["ministere (rang dans « ministeres », ou liste de rangs)"] if mins else []),
            "echelons": {"loc": "départemental ou local", "reg": "régional", "multi": "plusieurs départements", "nat": "national",
                         "etab": "établissement", "ind": "indéterminé"},
            "familles": fams, "perimetres": PM_CODES,
            **({"ministeres": fam_m, "ministeres_groupes": {g["code"]: g["libelle"] for g in mins["groupes"]}, "ministeres_aide": mins["aide"]} if mins else {}),
            "siret_fermes": sorted({x["siret"] for x in services if x["siret"] and (ss.get(x["siret"]) or ["A"])[0] == "F"}),
            "operateurs_nationaux": [i for i, x in enumerate(out_s) if est_operateur(x[5], ops or set())],
            "services": out_s}, sv, inconnus


# --- dl : département du lieu, là où il diffère de dep, sur le sous-ensemble « local » (PR D, option b ; PR F) ----------
# Natures juridiques d'administration centrale (7172, service déconcentré, n'en est pas) ; familles nationales et régionales.
NJ_CENTRALE = {"7111", "7112", "7113", "7120", "7150", "7160"}
FAM_NATIONALE = {"administration centrale de l'Intérieur", "opérateurs"}
FAM_REGIONALE = {"service régional de l'État", "rectorat ou académie", "préfecture (région)", "collectivité : Région / collectivité unique"}


def deps_cites(texte, titre, di, dl):
    """Départements nommés par un texte : noms sûrs (services.deps_nommes), forme reconnue par departements.py (celle de
    build_index.py), et nom entier de dep ou du département du lieu (« CAF DE L'AIN » : le nom ambigu compte ici)."""
    c = {S.code_dep_nomme(n) for n in S.deps_nommes(S.nrm(texte))} | {S.DEPMOD._dans(texte, titre=titre)[0]}
    t = " " + S.nrm(texte) + " "
    c |= {k for k in (di, dl) if k in S.DEPMOD.DEPARTEMENTS and " " + S.nrm(S.DEPMOD.DEPARTEMENTS[k]) + " " in t}
    return c - {None}


def dl_motif(r, x, src_lieu, nj, operateur):
    """(dl, motif) d'une démarche r de son service x : dl = département du lieu (x["dep"]) seulement s'il diffère de dep et
    si la démarche est du sous-ensemble « local » ; sinon (None, motif de l'exclusion). Sous-ensemble « local » (rapport_dep.md) :
      - identité du service par un SIRET (de confiance, ou correction éditoriale) ; lieu au point propre (contact publié ou
        même adresse) ;
      - ni le titre ni, à défaut, l'intitulé ne nomment le département de dep sans nommer celui du lieu (« 94-Demande de
        permis de stationnement » de la DRIEAT à Paris : dep dit le public, le lieu le bureau) ;
      - ni service régional (famille ou échelon), de plusieurs départements ou national, ni opérateur national ;
      - démarche déjà locale (po « dep ») : une démarche de portée inconnue entrée par une correction « portee_inconnue »
        (ENSM de Prémanon, PR C2) n'a ni dep ni dl."""
    di, dl = r["dep"] or "", x["dep"]
    if dl == di: return None, "même département"
    if r["po"] != "dep": return None, "portée inconnue (pas de dep)"
    if not x["siret"]: return None, "identité par l'intitulé"
    if not r["lieu"] or src_lieu not in ("contact", "adresse identique"): return None, "lieu sans point propre"
    ct = deps_cites(r["titre"], True, di, dl)
    codes = ct if (di in ct) != (dl in ct) else deps_cites(r["organisme"], False, di, dl)
    if di in codes and dl not in codes: return None, "le titre ou l'intitulé nomme le département de dep"
    national = nj in NJ_CENTRALE or x["fam"] in FAM_NATIONALE or operateur or x["ech"] == "nat"
    if not national and (x["ech"] in ("reg", "multi") or x["fam"] in FAM_REGIONALE): return None, "service régional"
    if x["ech"] in ("reg", "multi", "nat"): return None, "échelon régional, de plusieurs départements ou national"
    if operateur: return None, "opérateur national"
    return dl, "local"


def champ_dl(services, sirene=None, ops=None):
    """{DN-id: département du lieu} du sous-ensemble « local », et le compte des motifs (toutes les démarches dont le
    département du service diffère de dep). ops : clés (SIRET ou SIREN) des opérateurs nationaux."""
    se = (sirene or {}).get("siren", {}); ops = ops or set(); out, motifs = {}, collections.Counter()
    for x in services:
        src = {lieu: collections.Counter(r["src"] for r in x["rows"] if r["lieu"] == lieu).most_common(1)[0][0] for lieu in x["lieux"]}
        op = est_operateur(x["siret"], ops)
        for r in x["rows"]:
            if (r["dep"] or "") == x["dep"]: continue
            d, m = dl_motif(r, x, src.get(r["lieu"]), se.get((r["siret"] or "")[:9]), op)
            motifs[m] += 1
            if d: out[r["id"]] = d
    return out, motifs


def ecrire_index(index, sv, chemin, dl=None):
    for r in index:
        r.pop("sv", None); r.pop("dl", None)
        if r.get("id") in sv: r["sv"] = sv[r["id"]]
        if dl and r.get("id") in dl: r["dl"] = dl[r["id"]]
    tmp = chemin.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as o:   # même forme que build_index.py
        o.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in index) + "\n]\n")
    tmp.replace(chemin)


def conflits(services, conf, ann, P, chemin):
    """SIRET où l'Annuaire contredit la famille dominante de 07 (groupes différents, famille dominante connue) : les trois
    signaux par intitulé, la décision. 62 SIRET au 8 décembre 2026 (rapport de phase 1, § 2)."""
    rows = []
    for s, c in conf.items():
        if not c["fa"] or c["dom07"] == S.AUTRE or S.grp(c["fa"]) == S.grp(c["dom07"]): continue
        par = collections.defaultdict(list)
        for r in P:
            if r["siret"] == s: par[S.nrm(r["organisme"])].append(r)
        noms = sorted({a["nom"] for a in ann.siret.get(s, [])})
        for _, l in sorted(par.items(), key=lambda x: -sum(r["dossiers"] for r in x[1])):
            r = l[0]
            rows.append({"siret": s, "famille_annuaire": c["fa"], "fiches_annuaire": " | ".join(noms[:3]), "famille_dominante_07": c["dom07"],
                         "intitule": r["organisme"], "demarches": len(l), "dossiers": sum(x["dossiers"] for x in l), "departement_lieu": r["d4"],
                         "signal_intitule": r["fam"], "signal_nom_service": r["fam_nom"] + (f" ({r['service_nom']})" if r["service_nom"] else ""),
                         "signal_adresse_annuaire_200m": " | ".join(sorted(r["fam_proches"])), "decision": r["motif"], "identite": r["ident"]})
        if not par:
            rows.append({"siret": s, "famille_annuaire": c["fa"], "fiches_annuaire": " | ".join(noms[:3]), "famille_dominante_07": c["dom07"],
                         "intitule": "(aucune démarche du périmètre)", "demarches": 0, "dossiers": 0, "decision": "", "identite": ""})
    rows.sort(key=lambda x: -x["dossiers"])
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["siret", "famille_annuaire", "fiches_annuaire", "famille_dominante_07", "intitule", "demarches", "dossiers",
                                          "departement_lieu", "signal_intitule", "signal_nom_service", "signal_adresse_annuaire_200m", "decision", "identite"])
        w.writeheader(); w.writerows(rows)
    return len({x["siret"] for x in rows}), len(rows)


def alertes(pub, avant, P, services, sirene, seuils):
    n = len(pub["services"]); sans = sum(1 for x in pub["services"] for d in x[7] if d[1] < 0)
    out = []
    if avant:
        n0 = len(avant.get("services", []))
        if n0 and abs(n - n0) / n0 * 100 > seuils["variation_services_pct"]:
            out.append(f"ALERTE : nombre de services {n0} → {n} ({(n - n0) / n0 * 100:+.1f} %, seuil {seuils['variation_services_pct']} %)")
    p = sans / max(1, len(P)) * 100
    if p > seuils["sans_point_pct"]: out.append(f"ALERTE : {sans} démarches sans lieu sur {len(P)} ({p:.1f} %, seuil {seuils['sans_point_pct']} %)")
    ss, se = sirene.get("siret", {}), sirene.get("siren", {})
    fermes = pub["siret_fermes"]; nouveaux = sorted(set(fermes) - set((avant or {}).get("siret_fermes", fermes)))
    if len(nouveaux) > seuils["siret_fermes_nouveaux"]:
        out.append(f"ALERTE : {len(nouveaux)} SIRET fermés (Sirene) de plus portent un service ({len(fermes)} en tout ; seuil {seuils['siret_fermes_nouveaux']})")
        out += ["  " + s for s in nouveaux[:20]]
    sans_nj = sorted({r["siret"] for r in P if r["siret"] and r["siret"] != ZERO and r["siret"][:9] not in se})
    if len(sans_nj) > seuils["siret_sans_nature"]:
        out.append(f"ALERTE : {len(sans_nj)} SIRET sans nature juridique relevée (seuil {seuils['siret_sans_nature']}) : "
                   "organismes_sirene.py --nouveaux, hors de la chaîne hebdomadaire")
        out += ["  " + s for s in sans_nj[:20]]
    return out


def charger(carto, slim_chemin=None):
    meta = json.loads((D / "index_meta.json").read_text(encoding="utf-8"))
    slim_chemin = slim_chemin or (sorted(glob.glob(os.path.join(carto, "assistant", "slim_*.jsonl"))) or [None])[-1]
    if not slim_chemin: sys.exit("aucun slim : passer --slim")
    slim = {a[0]: a for a in map(json.loads, open(slim_chemin, encoding="utf-8"))}
    if not any(len(a) > 9 for a in slim.values()): sys.exit(f"{slim_chemin} n'a pas la colonne « nom du service » : relancer extraire_slim.py")
    index = json.loads((D / "index.json").read_text(encoding="utf-8"))
    rows = lignes(index, slim, lire_contacts(D / "contacts_dn"), meta["date_export"], lire_ministeres_catalogue())
    ann = Annuaire(json.loads((D / "annuaire_siret.json").read_text(encoding="utf-8")))
    sir = json.loads((D / "organismes_sirene.json").read_text(encoding="utf-8")).get("services", {})
    corr = corrections(json.loads((D / "services_corrections.json").read_text(encoding="utf-8")))
    corr["operateurs"] = operateurs(json.loads((D / "operateurs_nationaux.json").read_text(encoding="utf-8")))
    corr["ministeres"] = json.loads((D / "ministeres.json").read_text(encoding="utf-8"))
    return meta, index, rows, ann, sir, corr


def corrections(data):
    l = data["corrections"]
    noms = data.get("noms", [])
    if len(l) + len(noms) > data["plafond"]: sys.exit(f"services_corrections.json : {len(l) + len(noms)} corrections, plafond {data['plafond']}")
    out = {(c["siret"], S.nrm(c["intitule"])): c["identite"] for c in l}
    # « portee_inconnue » : la correction vaut aussi pour les démarches de portée inconnue (po « inc »), qui entrent alors dans le
    # référentiel ; seule correction admise sans SIRET (« siret » vide : démarches sans SIRET dans l'export)
    out["inconnue"] = {(c["siret"], S.nrm(c["intitule"])) for c in l if c.get("portee_inconnue")}
    # Noms corrigés : (SIRET, département du lieu) → nom affiché, quand ni l'Annuaire ni les intitulés ne donnent un nom juste.
    out["noms"] = {(c["siret"], c["departement"]): c["nom"] for c in noms}
    return out


CHAMPS_JEU = ["id", "titre", "organisme", "service_nom", "siret", "departement_siret", "dossiers", "dep", "po", "fe", "adr", "lat", "lon", "perim", "ouverte", "min"]


# SIRET ajoutés au jeu : DSDEN des Hautes-Alpes (« DSDEN04 - DSDEN05 »), dont l'Annuaire n'a qu'une fiche, dans les
# Alpes-de-Haute-Provence (cas faux SV6 : nom pris d'une fiche d'un autre département).
JEU_SIRET = {"17040431300018", "19740068200021"}   # et ENSM de Prémanon (relecture de la PR C, SV15)
# Démarches ajoutées au jeu (relecture de la PR A) : intitulés de préfecture ou de DDT sous un SIRET de collectivité ou d'un
# autre service, et Archives départementales qui restent au Conseil départemental (SV11). Le SIRET d'une collectivité est
# de confiance par l'Annuaire, quelles que soient les autres démarches.
JEU_IDS = {"DN-%d" % n for n in (129287, 138517, 140223, 157483, 102221, 99467, 127299, 87116, 87117, 66880, 66936, 87110, 37478,
                                 101278, 101280, 104714, 158594, 158603, 136109, 139098, 138856, 136954,
                                 # relecture de la PR B : Saint-Martin (97150) et codes CEDEX de La Réunion (SV12)
                                 135041, 45502, 161007, 148226, 97636, 55348, 132130,
                                 # PR C2 : ENSM de Prémanon, sans SIRET, portée inconnue (SV15)
                                 50316, 37905, 55693, 44733, 55718)}


def jeu_test(rows, meta, chemin, dep="45"):
    """Jeu figé pour test_services.py (la CI n'a pas le slim) : démarches du département (par l'index, le code postal ou
    service.departement), toutes les démarches des SIRET qu'elles emploient (le SIRET de confiance se juge sur toutes) et
    celles des SIRET de JEU_SIRET."""
    sys.path.insert(0, str(RACINE / "scripts")); from retirer_contacts import masquer_donnees
    pris = [r for r in rows if dep in (r["dep"], r["departement_siret"], S.dep_cp(S.cp(r["adr"])))]
    sirets = {r["siret"] for r in pris if r["siret"]} | JEU_SIRET
    ids = {r["id"] for r in pris} | {r["id"] for r in rows if r["siret"] in sirets} | JEU_IDS
    jeu = [[masquer_donnees(r[k]) if isinstance(r[k], str) else r[k] for k in CHAMPS_JEU] for r in rows if r["id"] in ids]
    Path(chemin).write_text(json.dumps({"objet": "Jeu figé de test_services.py : démarches du Loiret, de tous les SIRET qu'elles emploient et de JEU_SIRET, "
                                        "lues dans l'index, le slim et les contacts publiés (services_dn.py --jeu-test). Recalcul des services "
                                        "sans le slim, pour les cas faux de test_mutations.py.", "date": meta["date_export"],
                                        "champs": CHAMPS_JEU, "demarches": jeu}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"jeu de test : {len(jeu)} démarches ({len(pris)} du département {dep}, {len(sirets)} SIRET) → {chemin}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--slim", default=None)
    ap.add_argument("--conflits", default=None, help="CSV des SIRET dont la famille Annuaire contredit la famille dominante (relecture)")
    ap.add_argument("--jeu-test", default=None, help="écrit le jeu figé de test_services.py (Loiret et SIRET qu'il emploie) et s'arrête")
    a = ap.parse_args()
    meta, index, rows, ann, sir, corr = charger(a.carto, a.slim)
    if a.jeu_test: return jeu_test(rows, meta, a.jeu_test)
    services, conf = construire(rows, ann, sir, corr)
    P = [r for r in rows if r["perim"]]
    pub, sv, inconnus = publier(services, P, meta["date_export"], sir, corr["operateurs"], corr["ministeres"])
    if inconnus: sys.exit("ministères déclarés absents de ministeres.json (à ranger par l'éditeur) : " + " ; ".join(f"{l} ({n})" for l, n in inconnus.most_common()))
    sortie = D / "services_dn.json"
    avant = json.loads(sortie.read_text(encoding="utf-8")) if sortie.exists() else None
    tmp = sortie.with_suffix(".tmp")
    tmp.write_text(json.dumps(pub, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"); tmp.replace(sortie)
    dl, motifs = champ_dl(services, sir, corr["operateurs"])
    ecrire_index(index, sv, D / "index.json", dl)
    if a.conflits: print("conflits d'identité : %d SIRET, %d lignes → %s" % (*conflits(services, conf, ann, P, a.conflits), a.conflits))
    seuils = json.loads((D / "sources.json").read_text(encoding="utf-8"))["seuils"]["services_dn"]
    ech = collections.Counter(x[4] for x in pub["services"])
    sans = sum(1 for x in pub["services"] for d in x[7] if d[1] < 0)
    print(f"services_dn : {len(P)} démarches du périmètre, {len(pub['services'])} services, {sum(len(x[6]) for x in pub['services'])} lieux ; "
          f"sans lieu {sans} ({sans / max(1, len(P)) * 100:.1f} %) ; échelons {dict(ech)} ; {sortie.stat().st_size // 1024} Ko")
    print(f"dl (département du lieu, sous-ensemble « local ») : {len(dl)} démarches ; {sum(motifs.values())} démarches dont le service n'est pas "
          f"dans le département de dep : " + ", ".join(f"{m} {n}" for m, n in motifs.most_common()))
    cm = collections.Counter(); multi = 0
    for x in pub["services"]:
        for d in x[7]:
            k = d[3] if isinstance(d[3], list) else [d[3]]; multi += len(k) > 1
            for c in k: cm[pub["ministeres"][c][0]] += 1
    print(f"ministères (ministeres.json, {len(pub['ministeres'])} familles) : " + ", ".join(f"{c} {n}" for c, n in cm.most_common()) + f" ; {multi} démarches à plusieurs familles")
    for l in alertes(pub, avant, P, services, sir, seuils): print(l)
    orphelins = sorted(c for c in corr["operateurs"] if not any(est_operateur(x[5], {c}) for x in pub["services"]))
    print(f"opérateurs nationaux : {len(pub['operateurs_nationaux'])} services ({len(corr['operateurs'])} clés de operateurs_nationaux.json)")
    if orphelins: print(f"ALERTE : {len(orphelins)} clé(s) de operateurs_nationaux.json ne désignent aucun service : {', '.join(orphelins)}")
    # Chantier « pérennité » (11 décembre 2026) : une correction éditoriale qui ne trouve plus sa démarche (SIRET et intitulé
    # absents de l'export) ou son service (nom corrigé : SIRET et département) est signalée, jamais retirée par un script.
    cles = {(r["siret"], S.nrm(r["organisme"])) for r in rows}
    sans_dem = [k for k in corr if isinstance(k, tuple) and k not in cles]
    sans_svc = [k for k in corr["noms"] if not any(x[5] == k[0] and x[0] == k[1] for x in pub["services"])]
    if sans_dem: print(f"ALERTE : {len(sans_dem)} correction(s) de services_corrections.json sans démarche dans l'export (SIRET / intitulé) : "
                       + " ; ".join(f"{a or 'sans SIRET'} / {b}" for a, b in sans_dem))
    if sans_svc: print(f"ALERTE : {len(sans_svc)} nom(s) corrigé(s) de services_corrections.json sans service (SIRET / département) : "
                       + " ; ".join(f"{a} / {b}" for a, b in sans_svc))


if __name__ == "__main__":
    main()
