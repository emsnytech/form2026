#!/usr/bin/env python3
"""Accessibilité et points de vigilance : agrégats lus par build_index.py, écrits dans donnees/assistant/qualite.json.

Sources (données ouvertes, licence ouverte 2.0) :
  - Observatoire de la qualité des démarches en ligne (DINUM), fichier ODS d'une édition : accessibilité (« Prise en compte
    Handicap », « Taux audit RGAA »), FranceConnect, « Dites-le-nous une fois », adresse de la démarche ;
  - Services Publics + (DITP), « Liste des expériences partagées par les usagers » (export-experiences.csv) : seulement des
    comptes, par démarche nommée (« Démarches modérées », nomenclature de l'Observatoire) et par structure (« Intitulé
    structure 1 à 3 »), sur les deux années avant la date du fichier. Les comptes ne lisent aucun texte ; aucun pseudonyme
    n'est lu ni écrit. Seule exception : les extraits de retours_spp.json (consigne du 3 décembre 2026), lus dans la colonne
    « Description », filtrés par texte_publiable() et limités à trois par cible affichée ;

Motifs de vigilance : les critères structurés que l'usager coche lui-même dans Services Publics +, comptés parmi les retours
négatifs. Trois critères ont un symbole : Réactivité (délais), Relation (joignabilité), Information/Explication (explications).
Aucun motif n'est tiré du texte des retours.

    python3 scripts/assistant/qualite.py --observatoire <édition.ods> --edition "édition 15 (octobre 2026)" \\
        --spp <export-experiences.csv> --date-spp 2026-11-23
    python3 scripts/assistant/qualite.py … --proposer-spp > rapport.md   # étude des rattachements, rien n'est appliqué
"""
import argparse, collections, csv, datetime, json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from selections import lire_observatoire  # noqa: E402

D = Path(__file__).resolve().parents[2] / "donnees"
SEUIL_RETOURS = 20      # retours rattachés, tous ressentis, sur la période, pour afficher une vigilance
SEUIL_MOTIF = 5         # retours négatifs qui cochent le critère, pour que le motif soit affiché
MAX_MOTIFS = 2
ANNEES = 2
CRITERES = {"Réactivité": "delai", "Relation": "joignable", "Information/Explication": "explication"}
STATUTS = {"Totale": "TC", "Partielle": "PC", "Non conforme": "NC"}


def cle(s):
    return " ".join((s or "").replace("’", "'").split()).casefold()


def lire_spp(chemin, date_fichier):
    debut = (date_fichier - datetime.timedelta(days=365 * ANNEES)).isoformat()
    csv.field_size_limit(10 ** 9)
    par = {"demarche": collections.defaultdict(collections.Counter), "structure": collections.defaultdict(collections.Counter)}
    noms = {"demarche": {}, "structure": {}}
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, delimiter=";")
        h = [x.strip() for x in next(r)]
        verifier_colonnes(h, chemin)
        col = {k: i for i, k in enumerate(h)}
        i_struct = [i for i, k in enumerate(h) if k.startswith("Intitulé structure")]
        for row in r:
            if len(row) < len(h) or row[col["Date de publication"]][:10] < debut: continue
            neg = row[col["Ressenti usager"]] == "Négatif"
            crit = [CRITERES[c] for c in CRITERES if row[col[c]] == "Négatif"] if neg else []
            cibles = [("demarche", row[col["Démarches modérées"]])] + [("structure", row[i]) for i in i_struct]
            for niveau, nom in dict.fromkeys((n, x.strip()) for n, x in cibles if x.strip() and x.strip() != "Hors-structures"):
                c = par[niveau][cle(nom)]; noms[niveau].setdefault(cle(nom), nom)
                c["n"] += 1; c["neg"] += neg
                for m in crit: c[m] += 1
    out = {}
    for niveau, d in par.items():
        out[niveau] = {}
        for k, c in sorted(d.items()):
            if c["n"] < SEUIL_RETOURS: continue
            motifs = sorted(((m, c[m]) for m in CRITERES.values() if c[m] >= SEUIL_MOTIF), key=lambda x: -x[1])[:MAX_MOTIFS]
            out[niveau][k] = {"nom": noms[niveau][k], "n": c["n"], "neg": c["neg"], "motifs": [list(m) for m in motifs]}
    return out, debut


def proposer(obs):
    """Rattachements univoques par l'adresse de la démarche (une ligne de l'Observatoire, une démarche de l'index), à relire."""
    norm = lambda u: re.sub(r"^https?://(www\.)?", "", (u or "").strip().split("#")[0].rstrip("/").lower())
    recs = json.loads((D / "assistant" / "index.json").read_text(encoding="utf-8"))
    table = json.loads((D / "assistant" / "observatoire_rattachement.json").read_text(encoding="utf-8"))["rattachements"]
    doc = json.loads((D / "assistant" / "observatoire_rattachement.json").read_text(encoding="utf-8"))
    deja = {str(t["observatoire"]) for t in table + doc.get("a_verifier", [])} | {"1759", "1754"}   # écartés par l'éditeur le 23/11/2026
    par_url, lignes = collections.defaultdict(list), collections.defaultdict(list)
    for r in recs:
        if r["k"] == "sp" and r.get("l"): par_url[norm(r["l"])].append(r)
        if r["k"] == "dn" and r.get("u"): par_url[norm("demarche.numerique.gouv.fr/commencer/" + r["u"])].append(r)
    for o in obs:
        if o["url"]: lignes[norm(o["url"])].append(o)
    for u, os_ in lignes.items():
        rs = par_url.get(u, [])
        if len(os_) == 1 and len(rs) == 1 and os_[0]["id"] not in deja:
            print(json.dumps({"observatoire": os_[0]["id"], "nom": os_[0]["nom"], "id": rs[0]["id"], "titre": rs[0]["t"]}, ensure_ascii=False))


# ---------- Propositions de rattachement Services Publics + (option --proposer-spp) : étude, rien n'est appliqué.
# Démarches nommées (« Démarches modérées », nomenclature de l'Observatoire) → démarches service-public de l'index, et
# structures des grands opérateurs → domaine de leurs services en ligne. Seulement des comptes et des critères cochés.
SEUIL_STRUCTURE = 100          # retours, pour étudier une structure (partie 2)
SEUIL_NOM_SUR, SEUIL_NOM = 0.92, 0.75   # similarité des noms : quasi identique, proche
VAGUE_DEMARCHES, VAGUE_FICHES = 10, 20  # au-delà : signal trop vague pour une structure


def _sans_accents(s):
    import unicodedata
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()


_VIDES = set("a au aux de des du d l la le les en et pour par sur un une votre vos son sa ses ou a".split())


def _nom(s):
    return " ".join(w for w in re.sub(r"[^a-z0-9]+", " ", _sans_accents(s).lower()).split() if w not in _VIDES)


def _url(u):
    return re.sub(r"^https?://(www\.)?", "", (u or "").strip().split("#")[0].split("?")[0].rstrip("/").lower())


def _domaine(u):
    d = _url(u).split("/")[0]
    return d[4:] if d.startswith("www.") else d


def lire_toutes_obs(chemin):
    """Toutes les lignes nommées de l'Observatoire (lire_observatoire ne garde que celles qui ont une volumétrie)."""
    import zipfile, xml.etree.ElementTree as ET
    T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"; P = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p"
    tab = next(ET.fromstring(zipfile.ZipFile(chemin).read("content.xml")).iter(T + "table")); lignes = []
    for row in tab.iter(T + "table-row"):
        cells = []
        for c in row.iter(T + "table-cell"):
            cells += [" ".join("".join(x.itertext()) for x in c.iter(P))] * min(int(c.get(T + "number-columns-repeated", "1")), 30)
        lignes.append(cells)
    return [d for d in (dict(zip(lignes[0], l)) for l in lignes[1:]) if (d.get("Nom Démarche") or "").strip()]


def cooccurrences(chemin, date_fichier):
    """Structure → Counter(démarche nommée) sur la période : quelles démarches les retours d'une structure nomment."""
    debut = (date_fichier - datetime.timedelta(days=365 * ANNEES)).isoformat()
    csv.field_size_limit(10 ** 9); co = collections.defaultdict(collections.Counter)
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, delimiter=";"); h = [x.strip() for x in next(r)]; col = {k: i for i, k in enumerate(h)}
        i_struct = [i for i, k in enumerate(h) if k.startswith("Intitulé structure")]
        for row in r:
            if len(row) < len(h) or row[col["Date de publication"]][:10] < debut: continue
            dm = row[col["Démarches modérées"]].strip()
            for i in i_struct:
                st = row[i].strip()
                if st and st != "Hors-structures": co[cle(st)][cle(dm) if dm else ""] += 1
    return co


def proposer_spp(A):
    import random
    rnd = random.Random(20261125)
    spp, debut = lire_spp(A.spp, datetime.date.fromisoformat(A.date_spp))
    recs = json.loads((D / "assistant" / "index.json").read_text(encoding="utf-8"))
    par_id = {r["id"]: r for r in recs}
    sp = [r for r in recs if r["k"] == "sp"]
    rat = json.loads((D / "assistant" / "observatoire_rattachement.json").read_text(encoding="utf-8"))["rattachements"]
    deja_obs = {str(t["observatoire"]): t["id"] for t in rat}
    obs = lire_toutes_obs(A.observatoire)
    obs_par_nom = collections.defaultdict(list)
    for o in obs: obs_par_nom[cle(o["Nom Démarche"])].append(o)
    # Adresses : une adresse visée par plusieurs démarches de l'index ou plusieurs lignes de l'Observatoire est un portail commun.
    index_par_url, obs_par_url = collections.defaultdict(list), collections.defaultdict(list)
    for r in sp:
        if r.get("l"): index_par_url[_url(r["l"])].append(r)
    for o in obs:
        if (o.get("URL Démarche") or "").strip(): obs_par_url[_url(o["URL Démarche"])].append(o)
    # Comparaison des noms : mots tronqués à 6 lettres ; les mots génériques (présents dans plus de 1 % des titres de l'index :
    # « demande », « déclaration », « ligne »…) sont lus dans les données et ne comptent pas. Score : part des mots spécifiques
    # communs (Jaccard) ; « quasi identique » : noms complets presque égaux (SequenceMatcher).
    racines = lambda t: {w[:6] for w in t.split()}
    freq = collections.Counter(w for r in sp for w in racines(_nom(r["t"])))
    generiques = {w for w, n in freq.items() if n > 0.01 * len(sp)}
    specifiques = lambda t: racines(t) - generiques
    noms_r = [(r, _nom(r["t"])) for r in sp if r["id"].startswith("SP-R")]
    noms_f = [(r, _nom(r["t"])) for r in sp if r["id"].startswith("SP-F")]

    def par_titre(nom, liste):
        import difflib
        n = _nom(nom); a = specifiques(n); sc = []
        if not a: return []
        for r, t in liste:
            b = specifiques(t)
            if not a & b: continue
            # un seul mot spécifique en commun ne suffit jamais à rapprocher deux noms (« urbanisme », « impôts »…)
            jac = len(a & b) / len(a | b) if len(a & b) >= 2 else 0
            quasi = difflib.SequenceMatcher(None, n, t).ratio()
            if jac or quasi >= SEUIL_NOM_SUR: sc.append((round(max(jac, quasi if quasi >= SEUIL_NOM_SUR else 0), 3), round(quasi, 3), r))
        return [(x, q, r) for x, q, r in sorted(sc, key=lambda x: (-x[0], -x[1]))[:5]]

    props = []
    for k, v in sorted(spp["demarche"].items(), key=lambda kv: -kv[1]["n"]):
        p = {"nom_spp": v["nom"], "retours": v["n"], "negatifs": v["neg"], "motifs": v["motifs"], "id": "", "titre": "", "url_fiche": "",
             "classe": "aucune", "methode": "", "raison": ""}
        os_ = obs_par_nom.get(k, [])
        if len(os_) == 1 and str(os_[0]["ID Démarche"]) in deja_obs:
            r = par_id.get(deja_obs[str(os_[0]["ID Démarche"])])
            p.update(id=r["id"] if r else "", titre=r["t"] if r else "", url_fiche=r["u"] if r else "", classe="deja_rattachee", methode="observatoire_rattachement.json",
                     raison="rattachement déjà validé (Observatoire)")
            props.append(p); continue
        # 1. Observatoire : même nom de démarche, puis son adresse
        if os_:
            u = _url(os_[0].get("URL Démarche"))
            cand = index_par_url.get(u, []) if u else []
            if len(os_) > 1:
                p.update(classe="douteuse", methode="observatoire", raison=f"{len(os_)} lignes de l'Observatoire portent ce nom")
            elif u and cand:
                portail = len(cand) > 1 or len(obs_par_url.get(u, [])) > 1 or "/" not in u
                r = cand[0]
                p.update(id=r["id"], titre=r["t"], url_fiche=r["u"], methode="observatoire, adresse",
                         classe="douteuse" if portail else "sure",
                         raison=(f"adresse de portail commun ({u}) : {len(cand)} démarche(s) de l'index, {len(obs_par_url.get(u, []))} ligne(s) de l'Observatoire"
                                 if portail else f"même adresse de service ({u})"))
                if len(cand) > 1: p["autres_candidats"] = [x["id"] for x in cand[1:6]]
            if p["classe"] != "aucune": props.append(p); continue
            p["raison"] = "nom présent dans l'Observatoire, adresse absente de l'index ; " if os_ else ""
        # 2. Titre : services en ligne R… puis fiches F…
        for famille, liste in (("titre, fiches R", noms_r), ("titre, fiches F", noms_f)):
            sc = par_titre(v["nom"], liste)
            proches = [x for x in sc if x[0] >= SEUIL_NOM]
            if not proches: continue
            best, quasi, r = proches[0]
            p.update(id=r["id"], titre=r["t"], url_fiche=r["u"], methode=famille, similarite=best)
            if len(proches) > 1:
                p.update(classe="douteuse", raison=p["raison"] + f"{len(proches)} candidats de nom proche (≥ {SEUIL_NOM})"); p["autres_candidats"] = [x[2]["id"] for x in proches[1:]]
            elif quasi >= SEUIL_NOM_SUR:
                p.update(classe="sure", raison=p["raison"] + f"nom quasi identique ({quasi}), un seul candidat")
            else:
                p.update(classe="probable", raison=p["raison"] + f"mots spécifiques communs ({best}), un seul candidat plausible")
            break
        else:
            p["raison"] += f"aucun titre de l'index assez proche (mots spécifiques communs < {SEUIL_NOM})"
        props.append(p)

    # Prudence : une même démarche de l'index proposée pour plusieurs démarches nommées → toutes douteuses.
    vues = collections.Counter(p["id"] for p in props if p["id"] and p["classe"] in ("sure", "probable"))
    for p in props:
        if p["classe"] in ("sure", "probable") and vues[p["id"]] > 1:
            p["classe"] = "douteuse"; p["raison"] += f" ; {p['id']} est aussi proposée pour {vues[p['id']] - 1} autre(s) démarche(s) nommée(s)"

    c = collections.Counter(p["classe"] for p in props)
    sures_vig = {p["id"] for p in props if p["classe"] == "sure" and p["motifs"] and par_id.get(p["id"], {}).get("k") == "sp" and "spp" not in par_id[p["id"]]}
    out1 = {"objet": "Propositions de rattachement des démarches nommées de Services Publics + (au moins %d retours depuis le %s) aux démarches "
                     "service-public de l'index, par scripts/assistant/qualite.py --proposer-spp. Étude : aucun rattachement actif." % (SEUIL_RETOURS, debut),
            "sources": {"spp": A.date_spp, "observatoire": A.edition},
            "seuils": {"retours": SEUIL_RETOURS, "motif": SEUIL_MOTIF, "motifs_max": MAX_MOTIFS, "nom_quasi_identique": SEUIL_NOM_SUR, "nom_proche": SEUIL_NOM},
            "comptes": dict(c), "fiches_sp_avec_vigilance_si_sures_validees": len(sures_vig), "propositions": props}
    (D / "assistant" / "spp_rattachement_propositions.json").write_text(json.dumps(out1, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    # Partie 2 : structures d'au moins SEUIL_STRUCTURE retours sans organisme de Démarche Numérique.
    orgs_dn = {cle(r.get("o")) for r in recs if r["k"] == "dn"} | {cle(r.get("oa")) for r in recs if r["k"] == "dn" and r.get("oa")}
    co = cooccurrences(A.spp, datetime.date.fromisoformat(A.date_spp))
    obs_url_par_nom = {k: _url(os_[0].get("URL Démarche")) for k, os_ in obs_par_nom.items() if len(os_) == 1 and (os_[0].get("URL Démarche") or "").strip()}
    fiches_par_domaine = collections.Counter(_domaine(r["l"]) for r in sp if r.get("l"))
    structs = []
    for k, v in sorted(spp["structure"].items(), key=lambda kv: -kv[1]["n"]):
        if v["n"] < SEUIL_STRUCTURE or k in orgs_dn: continue
        dm = co.get(k, collections.Counter())
        nommees = {d: n for d, n in dm.items() if d}
        dom = collections.Counter()
        for d, n in nommees.items():
            u = obs_url_par_nom.get(d)
            if u: dom[u.split("/")[0].removeprefix("www.")] += n
        tot = sum(dom.values()); top = dom.most_common(1)
        domaine, part = (top[0][0], round(top[0][1] / tot, 2)) if top else ("", 0)
        nf = fiches_par_domaine.get(domaine, 0) if domaine else 0
        vague = len(nommees) >= VAGUE_DEMARCHES or nf >= VAGUE_FICHES
        structs.append({"structure": v["nom"], "retours": v["n"], "negatifs": v["neg"], "motifs": v["motifs"],
                        "retours_sans_demarche_nommee": dm.get("", 0), "demarches_nommees_distinctes": len(nommees),
                        "domaine_propose": domaine, "part_des_retours_nommes_vers_ce_domaine": part,
                        "autres_domaines": [d for d, _ in dom.most_common(4)[1:]],
                        "fiches_sp_vers_ce_domaine": nf, "trop_vague": vague,
                        "raison": ("domaine lu dans l'Observatoire (adresse des démarches nommées par les retours de la structure)" if domaine
                                   else "aucune démarche nommée par ses retours n'a d'adresse dans l'Observatoire : pas de domaine proposé")
                                  + (f" ; signal trop vague : {len(nommees)} démarches nommées distinctes, {nf} fiches vers ce domaine" if vague else "")})
    out2 = {"objet": "Structures Services Publics + d'au moins %d retours depuis le %s sans organisme de Démarche Numérique, avec le domaine "
                     "proposé de leurs services en ligne. Étude : rien n'est appliqué (qualite.py --proposer-spp)." % (SEUIL_STRUCTURE, debut),
            "seuils": {"retours": SEUIL_STRUCTURE, "vague_demarches_nommees": VAGUE_DEMARCHES, "vague_fiches": VAGUE_FICHES}, "structures": structs}
    (D / "assistant" / "spp_structures_propositions.json").write_text(json.dumps(out2, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    rapport_spp(out1, out2, par_id, rnd)
    rapport_suite(etude_spp_suite(A, recs, obs_par_nom, debut))


def rapport_spp(out1, out2, par_id, rnd):
    props = out1["propositions"]; p = print; c = collections.Counter(x["classe"] for x in props)
    lien = lambda x: f"[{x['id']}]({x['url_fiche']})" if x["id"] else "—"
    mot = lambda m: ", ".join(f"{a} ({b})" for a, b in m) or "aucun"
    p("## Récapitulatif\n\n| | Nombre |\n|---|---|")
    p(f"| Démarches nommées d'au moins {SEUIL_RETOURS} retours | {len(props)} |")
    for k, lib in (("deja_rattachee", "déjà rattachées (Observatoire, validé)"), ("sure", "sûres"), ("probable", "probables"), ("douteuse", "douteuses"), ("aucune", "sans proposition")):
        p(f"| Propositions {lib} | {c.get(k, 0)} |")
    p(f"| Fiches service-public qui recevraient une vigilance si les sûres sont validées | {out1['fiches_sp_avec_vigilance_si_sures_validees']} |\n")
    for k, lib in (("sure", "sûres"), ("probable", "probables"), ("douteuse", "douteuses")):
        xs = [x for x in props if x["classe"] == k]
        p(f"### 15 exemples au hasard : {lib} ({len(xs)})\n\n| Services Publics + | Retours | Démarche proposée | Titre de l'index | Raison |\n|---|---|---|---|---|")
        for x in rnd.sample(xs, min(15, len(xs))):
            p(f"| {x['nom_spp']} | {x['retours']} | {lien(x)} | {x['titre'][:90]} | {x['raison']} |")
        p()
    p("### Les 20 démarches nommées qui ont le plus de retours\n\n| Services Publics + | Retours | Motifs | Classe | Démarche proposée | Titre de l'index |\n|---|---|---|---|---|---|")
    for x in props[:20]:
        p(f"| {x['nom_spp']} | {x['retours']} | {mot(x['motifs'])} | {x['classe']} | {lien(x)} | {x['titre'][:80]} |")
    p("\n## Partie 2 : structures\n\n| Structure | Retours | Motifs | Démarches nommées | Domaine proposé (part) | Fiches SP vers ce domaine | Trop vague |\n|---|---|---|---|---|---|---|")
    for s in out2["structures"]:
        p(f"| {s['structure']} | {s['retours']} | {mot(s['motifs'])} | {s['demarches_nommees_distinctes']} | {s['domaine_propose'] or '—'}"
          f"{' (%d %%)' % round(100 * s['part_des_retours_nommes_vers_ce_domaine']) if s['domaine_propose'] else ''} | {s['fiches_sp_vers_ce_domaine']} | {'oui' if s['trop_vague'] else 'non'} |")


# ---------- Suite de l'étude (même option) : ANTS par domaine, France Travail, étrangers, préfectures. Rien n'est appliqué.
# Ressources : les colonnes de catégories de l'export (« Intitulé Typologie », « Tags Métiers ») servent à reconnaître les retours
# sur les étrangers ; ce sont des listes de valeurs, pas du texte d'usager.
ANTS = "France Titres-ANTS"
ANTS_DOMAINES = {"immatriculation.ants.gouv.fr": "immatriculation", "permisdeconduire.ants.gouv.fr": "permis de conduire",
                 "passeport.ants.gouv.fr": "passeport et carte d'identité"}
# Repli, seulement pour un nom absent de l'Observatoire (« Demande de CNI/Passeport (ANTS) »…)
ANTS_NOMS = [(r"immatriculation|carte grise", "immatriculation"), (r"permis de conduire", "permis de conduire"),
             (r"\bCNI\b|passeport|carte nationale d.identit", "passeport et carte d'identité")]
FT_DR = r"^DR .*-France Travail$"          # directions régionales de France Travail
FT_DOMAINE = "candidat.francetravail.fr"
ETR_TYPOLOGIES = {"ANEF", "OFII", "Office français de protection des réfugiés et apatrides (OFPRA)", "Parrainage.refugies.info"}
ETR_TAGS = {"Titre de séjour", "Naturalisation", "Asile", "Aide aux réfugiés"}
ETR_MOTS = r"s[ée]jour|\bANEF\b|naturali|asile|\bvisas?\b|[ée]trangers?\b|nationalit|r[ée]fugi|OFPRA|OFII|regroupement familial|apatrid"
FR_ETRANGER = r"à l.étranger|de l.[ée]tranger|survenu à l|célébré à l|Français|consulaire"   # Français établis hors de France : hors sujet
# Titres de démarches DN sur les étrangers : plus large (abréviations des préfectures), pour qu'aucune n'y perde sa vigilance par erreur
DN_ETR_MOTS = ETR_MOTS + r"|passeport talent|statut [ée]tudiant|changement de statut|r[ée]c[ée]piss|\bAPS\b|binationa|droit d.option|d[ée]claration d.option|protection temporaire|autorisation de travail|carte de r[ée]sident|\bDCEM\b|(?-i:\bTIR\b)|titre de voyage|\bOQTF\b|r[ée]gularisation|ressortissant|\bBPI\b|\bTUE\b"
ANEF = "administration-etrangers-en-france.interieur.gouv.fr"
PART_FORTE = 0.5                           # part des retours d'une préfecture sur les étrangers jugée forte


COLONNES_SPP = ["ID expérience", "Écrit le", "Date de publication", "Description", "Ressenti usager", "Démarches modérées", "Tags Métiers",
                *CRITERES, "Intitulé structure 1", "Intitulé Typologie 1"]


def verifier_colonnes(h, chemin):
    """Arrêt si l'export de la DITP a changé de colonnes ou de jeu : rien n'est écrit, la raison est dite."""
    manque = [c for c in COLONNES_SPP if c not in h]
    if manque:
        sys.exit(f"ARRÊT : {chemin} n'a pas les colonnes attendues de « Liste des expériences partagées par les usagers » (DITP) : "
                 f"{', '.join(manque)}. L'export a changé de colonnes ou de jeu : rien n'est écrit, vérifier la source avant de continuer.")


def lire_lignes_spp(chemin, debut="", texte=False):
    """Une ligne par retour : date, ressenti, critères cochés, démarches nommées, structures, typologies, tags. Aucun texte, sauf
    texte=True (extraits) : la description, avec la date d'écriture et le rang de l'expérience pour l'ordre, gardés en mémoire."""
    csv.field_size_limit(10 ** 9)
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f, delimiter=";"); h = [x.strip() for x in next(r)]; col = {k: i for i, k in enumerate(h)}
        verifier_colonnes(h, chemin)
        i_st = [i for i, k in enumerate(h) if k.startswith("Intitulé structure")]
        i_ty = [i for i, k in enumerate(h) if k.startswith("Intitulé Typologie")]
        for row in r:
            if len(row) < len(h) or row[col["Date de publication"]][:10] < debut: continue
            neg = row[col["Ressenti usager"]] == "Négatif"
            dm = row[col["Démarches modérées"]].strip()
            yield {"date": row[col["Date de publication"]][:10], "neg": neg,
                   "crit": [CRITERES[c] for c in CRITERES if row[col[c]] == "Négatif"] if neg else [],
                   "dm": dm, "dms": [x.strip() for x in re.split(r", (?=[A-ZÉÈÀÂ])", dm) if x.strip()],
                   "st": list(dict.fromkeys(x for x in (row[i].strip() for i in i_st) if x and x != "Hors-structures")),
                   "ty": {row[i].strip() for i in i_ty} - {""},
                   "tags": {t.strip() for t in row[col["Tags Métiers"]].split(",") if t.strip()},
                   **({"texte": row[col["Description"]], "ordre": (row[col["Date de publication"]][:10], row[col["Écrit le"]][:10],
                       int(row[col["ID expérience"]]) if row[col["ID expérience"]].isdigit() else 0)} if texte else {})}


def agreger(lignes):
    c = collections.Counter()
    for x in lignes:
        c["n"] += 1; c["neg"] += x["neg"]
        for m in x["crit"]: c[m] += 1
    motifs = sorted(((m, c[m]) for m in CRITERES.values() if c[m] >= SEUIL_MOTIF), key=lambda x: -x[1])[:MAX_MOTIFS]
    return {"n": c["n"], "neg": c["neg"], "motifs": [list(m) for m in motifs] if c["n"] >= SEUIL_RETOURS else [],
            "vigilance": c["n"] >= SEUIL_RETOURS and bool(motifs)}


def est_etranger(x):
    return bool(x["ty"] & ETR_TYPOLOGIES or x["tags"] & ETR_TAGS
                or any(re.search(ETR_MOTS, d, re.I) and not re.search(FR_ETRANGER, d) for d in x["dms"]))


def domaine_ants(nom, obs_par_nom):
    os_ = obs_par_nom.get(cle(nom), [])
    if len(os_) == 1:
        d = _domaine(os_[0].get("URL Démarche"))
        return (ANTS_DOMAINES[d], "adresse dans l'Observatoire") if d in ANTS_DOMAINES else (None, f"autre service ({d or 'sans adresse'})")
    if len(os_) > 1: return None, "plusieurs lignes de l'Observatoire"
    for motif, dom in ANTS_NOMS:
        if re.search(motif, nom, re.I): return dom, "nom (absent de l'Observatoire)"
    return None, "hors des trois domaines"


def ants_par_domaine(L, obs_par_nom):
    ants = [x for x in L if ANTS in x["st"]]
    noms, par_dom = {}, collections.defaultdict(list); hors = collections.Counter()
    for x in ants:
        if not x["dms"]: hors["sans démarche nommée"] += 1; continue
        ds = {noms.setdefault(d, domaine_ants(d, obs_par_nom))[0] for d in x["dms"]}
        if len(ds) == 1 and None not in ds: par_dom[ds.pop()].append(x)
        else: hors["démarche nommée hors domaine, ou plusieurs domaines"] += 1
    return ants, noms, par_dom, hors


def est_anef(x):
    return "ANEF" in x["ty"] or "Titre de séjour" in x["tags"]


def cibles_spp(chemin, obs_par_nom, debut):
    """Vigilances validées le 25/11/2026 (suite de la PR 94), lues par build_index.py : ANTS par domaine, titres de séjour (ANEF),
    préfectures sans les retours sur les étrangers. France Travail (structure) est écarté. Comptes et critères cochés seulement."""
    L = list(lire_lignes_spp(chemin, debut))
    _, _, par_dom, _ = ants_par_domaine(L, obs_par_nom)
    nom_dom = {v: k for k, v in ANTS_DOMAINES.items()}
    sans = lambda a: {k: v for k, v in a.items() if k != "vigilance"}
    pref = collections.defaultdict(list)
    for x in L:
        if est_etranger(x): continue
        for s in x["st"]:
            if re.match(r"(Sous-)?[Pp]r[ée]fecture", s): pref[(cle(s), s)].append(x)
    return {"ants": [{"adresse": nom_dom[d], "domaine": d, **sans(agreger(xs))} for d, xs in sorted(par_dom.items())],
            "anef": {"adresse": ANEF, "definition": "typologie « ANEF » ou tag métier « Titre de séjour »", **sans(agreger([x for x in L if est_anef(x)]))},
            "prefectures_sans_etrangers": {k: {"nom": nom, **sans(agreger(xs))} for (k, nom), xs in sorted(pref.items())},
            "titres_etrangers": DN_ETR_MOTS}


# ---------- Extraits de retours sous les vigilances (consigne du 3 décembre 2026) : retours_spp.json.
# Pour chaque cible qui a une vigilance (mêmes cibles, mêmes seuils que les comptes), les trois retours négatifs les plus récents
# qui cochent un des critères affichés et dont la description passe texte_publiable(). Choix par règle, sans relecture : le jeu
# est déjà anonymisé et modéré par la DITP, ce filtre est une deuxième couche, sans prétention d'exhaustivité. Échec par défaut :
# un texte douteux est écarté, jamais corrigé. build_index.py garde ensuite les seules cibles affichées et la fiche → cible.
EXTRAITS_MAX, TEXTE_MIN, TEXTE_BORNE, TEXTE_COUPE = 3, 40, 3000, 280
RESERVOIR, RESERVOIR_MAX = 15, 30   # candidats revus par cible ; étendus à 30 si moins de trois A (consigne du 3/12, revue)
JEU_SPP = "https://www.data.gouv.fr/datasets/64c062e02590f67d0f9f7201"
LICENCE_SPP = "Licence Ouverte / Open Licence 2.0 (Etalab)"
MENTION_SPP = "Extraits de retours publiés sur Services Publics+ (DITP), échantillon spontané, non représentatif"
MAJ = "A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸ"; MIN = "a-zàâäçéèêëîïôöùûüÿœæ"
# Noms d'organismes qui contiennent un terme de la liste santé : retirés avant le contrôle (« assurance maladie »).
ORGANISMES_SANTE = re.compile(r"assurance[- ]maladie|mon espace sant[ée]|minist[èe]re[^.;]{0,60}sant[ée]|agence r[ée]gionale de sant[ée]|\bars\b", re.I)
TERMES = {   # listes fermées : un mot de la liste écarte le texte
    "santé": r"maladies?|malades?|cancers?|tumeurs?|handicap\w*|invalidit[ée]s?|enceinte|grossesses?|accouch\w*|hospitalis\w*|h[ôo]pita(?:l|ux)|"
             r"psychiatr\w*|psychologi\w*|d[ée]pressi\w*|suicid\w*|vih|sida|chimioth[ée]rapies?|diab[èe]t\w*|chirurgi\w*|op[ée]r[ée]e?s? du|"
             r"m[ée]dicaments?|m[ée]dica(?:l|le|les|ux)|m[ée]decins?|traitements? m[ée]dica\w*|sant[ée]|aah|mdph|ald|affection de longue dur[ée]e|autis\w*|alzheimer|covid|"
             r"burn[- ]?out|arr[êe]ts? (?:de travail|maladie)|soins|th[ée]rapi\w*|addict\w*|accidents? (?:du|de) travail|bless[ée]\w*|fractur\w*|"
             r"(?:pied|jambe|bras|main|poignet|genou|cheville|dos)s? cass[ée]e?s?",
    "religion": r"religi\w*|musulman\w*|chr[ée]tien\w*|catholiques?|protestant\w*|juifs?|juives?|juda[ïi]\w*|islam\w*|mosqu[ée]es?|[ée]glises?|"
                r"synagogues?|voilée?s?|imams?|pr[êe]tres?|rabbins?",
    "origine": r"origines?|ethni\w*|races?|racis\w*|couleur de peau|nationalit[ée]s?|permis (?:de conduire )?[ée]trangers?|[ée]change de permis",
    "orientation": r"homosexu\w*|gays?|lesbiennes?|bisexu\w*|transgenres?|orientation sexuelle|lgbt\w*",
    "séjour (condition détaillée)": r"sans[- ]papiers|irr[ée]guli[èe]re?s?|oqtf|obligation de quitter|r[ée]fugi[ée]e?s?|asile|protection subsidiaire|"
                                     r"apatrides?|r[ée]tention|expuls\w*|r[ée]gularis\w*|admission exceptionnelle|regroupement familial|r[ée]unification familiale|"
                                     r"changement de statut|passeport talent|carte de r[ée]sident\w*|vie priv[ée]e et familiale|r[ée]c[ée]piss[ée]s?|apr|"
                                     r"autorisation provisoire de s[ée]jour|demandeurs? d.asile|dcem|document de circulation|pluriannuel\w*|naturalis\w*|conjoints? de fran[çc]ais\w*|en qualit[ée] de|visas?|"
                                     r"(?:carte|titre)s? de s[ée]jour (?:de )?(?:\d+|dix|cinq|quatre|deux) ans|[ée]tudiante?s?(?=.*s[ée]jour)|s[ée]jour(?=.*[ée]tudiante?s?)|(?:titre|carte|s[ée]jour)s? (?:de s[ée]jour )?(?:[ée]tudiants?|salari[ée]e?s?|travailleurs?|visiteurs?|conjoints?|parents? d.enfants?)",
    "justice": r"casiers?|condamn\w*|prisons?|d[ée]tenue?s?|incarc[ée]r\w*|garde [àa] vue|proc[èe]s|tribuna(?:l|ux)|avocats?|juges?|plaintes?|"
               r"p[ée]nal\w*|d[ée]lits?|crimes?|criminel\w*|suspension de (?:mon |son |ce |du )?permis|retraits? de points?|pertes? de points?|"
               r"annulation de (?:mon |son |du )?permis|infractions?|amendes? (?:forfaitaire|major[ée]e)s?|suspendue?s?|suspensions?|invalid[ée]e?s?|"
               r"points? (?:de|du) permis|totalit[ée] de (?:mes|ses) points",
    "injure ou menace": r"connards?|connasses?|salauds?|salopes?|encul[ée]\w*|putains?|merdes?|merdiques?|bordels?|abrutis?|cr[ée]tins?|"
                        r"imb[ée]ciles?|d[ée]biles?|idiots?|tuer|crever|buter|menac\w*|br[ûu]ler|d[ée]truire|violence\w*",
}
TERMES_RX = {k: re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % v, re.I) for k, v in TERMES.items()}
REGLES_TEXTE = [   # (règle, motif) ; dans cet ordre, la première qui répond donne le motif d'écart compté
    ("courriel", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("adresse web", re.compile(r"https?://|www\.|\b[\w-]+\.(?:fr|com|org|net|gouv|eu|info|io)\b", re.I)),
    ("téléphone", re.compile(r"(?:\+33\s?|\b0)[1-9](?:[\s.-]?\d{2}){4}\b")),
    ("IBAN", re.compile(r"\bFR\s?\d{2}(?:\s?[0-9A-Z]{4}){2,}", re.I)),
    ("suite de 6 chiffres ou plus", re.compile(r"\d(?:[ .-]?\d){5,}")),
    ("civilité suivie d'un nom", re.compile(r"(?<![\w])(?:M\.|Mr\.?|(?i:mme|mlle|madame|monsieur|mademoiselle|ma[îi]tre|docteur)|Me|Dr\.?)\s+[%s]" % MAJ)),
]
MOT_CAP = r"(?:[%s][%s]+|[%s]{2,})" % (MAJ, MIN, MAJ)
PAIRE_CAP = re.compile(r"(?=(?<![\w'’-])(%s)[ \t]+(%s)(?![\w'’-]))" % (MOT_CAP, MOT_CAP))
# Mots capitalisés admis côte à côte : organismes et sigles courants des retours ; lieux : noms de communes (communes.json) et de
# départements (NOMS_DEPARTEMENTS de moteur.js), mot seul ou paire de mots consécutifs d'un même nom.
ORGANISMES_MOTS = set("""préfecture prefecture sous-préfecture caf cpam cnam ants anef france travail services service public publics
pôle emploi urssaf msa dgfip impôts impots ofii ameli carsat cnav mairie état etat république republique titres titre séjour sejour
carte vitale grise identité permis conduire passeport passeports la poste anct dinum agence nationale caisse allocations familiales
primaire assurance retraite trésor tresor public finances ministère ministere intérieur interieur justice""".split())
_LIEUX = None


def _sans_accents(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").casefold()


def lieux_connus():
    """(mots seuls, paires) des noms de communes et de départements, sans accents ni casse."""
    global _LIEUX
    if _LIEUX is None:
        noms = [c[1] for c in json.loads((D / "assistant" / "communes.json").read_text(encoding="utf-8"))["communes"]]
        mj = (D.parent / "scripts" / "assistant" / "moteur.js").read_text(encoding="utf-8")
        noms += re.search(r'NOMS_DEPARTEMENTS = new Set\("([^"]+)"', mj).group(1).split("|")
        seuls, paires = set(), set()
        for n in noms:
            m = [w for w in re.split(r"[\s'’-]+", _sans_accents(n)) if w]
            if len(m) == 1: seuls.add(m[0])
            paires |= {(a, b) for a, b in zip(m, m[1:])}
        _LIEUX = (seuls | {_sans_accents(w) for w in ORGANISMES_MOTS}, paires)
    return _LIEUX


def motif_ecart(texte):
    """Règle qui écarte le texte (la première, dans l'ordre de la consigne), ou None s'il est publiable."""
    t = " ".join((texte or "").split())
    if len(t) < TEXTE_MIN: return "moins de 40 caractères"
    if len(t) > TEXTE_BORNE: return "plus de 3 000 caractères (borne de sécurité)"
    for nom, rx in REGLES_TEXTE:
        if rx.search(t): return nom
    seuls, paires = lieux_connus()
    for m in PAIRE_CAP.finditer(t):
        a, b = _sans_accents(m.group(1)), _sans_accents(m.group(2))
        if m.group(1).isupper() and m.group(2).isupper(): continue      # deux sigles, ou texte en capitales
        if not ((a in seuls and b in seuls) or (a, b) in paires): return "deux mots capitalisés (nom de personne possible)"
    u = ORGANISMES_SANTE.sub(" ", t)
    for nom, rx in TERMES_RX.items():
        if rx.search(u): return f"terme : {nom}"
    return None


EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]")


def nettoyer(texte):
    """Texte nettoyé : émoticônes retirées, espaces ramenés à un seul. Base de l'empreinte et de l'affichage."""
    return " ".join(EMOJI.sub("", texte or "").split())


def empreinte(texte):
    """SHA-256 du texte nettoyé, 16 premiers caractères : clé des verdicts de revue (retours_spp_revue.json), sans texte."""
    import hashlib
    return hashlib.sha256(nettoyer(texte).encode("utf-8")).hexdigest()[:16]


def texte_publiable(texte):
    """Texte nettoyé (espaces) et tronqué à 280 caractères au mot près, avec « … », ou None si une règle l'écarte."""
    if motif_ecart(texte): return None
    t = nettoyer(texte)   # émoticônes retirées : le texte seul
    if len(t) <= TEXTE_COUPE: return t
    coupe = t[:TEXTE_COUPE - 1]; coupe = coupe[:coupe.rfind(" ")] if " " in coupe else coupe
    return coupe.rstrip(" ,;:.-–—(«\"'") + "…"


DOMAINE_DE = {"immatriculation": "ANTS (immatriculation)", "permis de conduire": "ANTS (permis de conduire)",
              "passeport et carte d'identité": "ANTS (passeports et cartes d'identité)"}
PERIODE_PHRASE = "Retours négatifs des deux dernières années."
# Nom d'une structure dans la phrase de portée : premier mot connu → article et casse (« Préfecture de la Seine-Saint-Denis » →
# « la préfecture de la Seine-Saint-Denis », « CNAM » → « la CNAM ») ; premier mot inconnu → le nom entre guillemets, sans
# article deviné. Règle générale sur le premier mot, jamais une liste de structures.
ARTICLES = {"préfecture": "la préfecture", "sous-préfecture": "la sous-préfecture", "ambassade": "l'ambassade", "consulat": "le consulat",
            "direction": "la direction", "ministère": "le ministère", "caisse": "la caisse", "agence": "l'agence", "mairie": "la mairie",
            "caf": "la CAF", "cpam": "la CPAM", "cnam": "la CNAM", "dgfip": "la DGFiP", "carsat": "la Carsat", "anct": "l'ANCT", "msa": "la MSA",
            "urssaf": "l'Urssaf", "pass": "le pass", "france": "", "office": "l'office", "centre": "le centre", "service": "le service", "tribunal": "le tribunal"}


def nom_dans_phrase(nom):
    m = re.match(r"([^\s]+)(.*)", nom.strip()); premier = m.group(1).casefold()
    if premier in ARTICLES:
        a = ARTICLES[premier]
        return (a + m.group(2)) if a else nom.strip()
    return f"« {nom.strip()} »"


def portee_phrase(sur, perimetre=""):
    return f"Retours sur {sur}{perimetre}. {PERIODE_PHRASE}"


def retours_spp(chemin, obs_par_nom, debut, spp, cibles):
    """Cibles qui ont une vigilance → portée en toutes lettres, réservoir de candidats (les RESERVOIR_MAX plus récents qui passent le
    filtre automatique), comptes par règle. Chaque candidat : empreinte, mois, critères cochés, texte tel qu'il serait affiché.
    Ni pseudonyme, ni identifiant, ni jour. Le choix des trois extraits (revue d'identifiabilité) est fait par build_index.py."""
    L = list(lire_lignes_spp(chemin, debut, texte=True))
    par_dm, par_st = collections.defaultdict(list), collections.defaultdict(list)
    for x in L:
        par_dm[cle(x["dm"])].append(x)
        for s in x["st"]: par_st[cle(s)].append(x)
    groupes = {}
    for k, v in spp["demarche"].items():
        if v["motifs"]: groupes["d:" + k] = (portee_phrase(f"« {v['nom']} »"), par_dm[k], v["motifs"])
    for k, v in spp["structure"].items():
        if v["motifs"]: groupes["s:" + k] = (portee_phrase(nom_dans_phrase(v["nom"]), ", toutes démarches confondues"), par_st[k], v["motifs"])
    for k, v in cibles["prefectures_sans_etrangers"].items():
        if v["n"] >= SEUIL_RETOURS and v["motifs"]:
            groupes["p:" + k] = (portee_phrase(nom_dans_phrase(v["nom"]), ", toutes démarches confondues sauf celles des étrangers"),
                                 [x for x in par_st[k] if not est_etranger(x)], v["motifs"])
    _, _, par_dom, _ = ants_par_domaine(L, obs_par_nom)
    for a in cibles["ants"]:
        if a["n"] >= SEUIL_RETOURS and a["motifs"]:
            groupes["ants:" + a["domaine"]] = (portee_phrase("le domaine " + DOMAINE_DE.get(a["domaine"], f"ANTS ({a['domaine']})")), par_dom[a["domaine"]], a["motifs"])
    a = cibles["anef"]
    if a["n"] >= SEUIL_RETOURS and a["motifs"]:
        groupes["anef"] = (portee_phrase("le domaine titres de séjour (ANEF)"), [x for x in L if est_anef(x)], a["motifs"])
    out, total = {}, collections.Counter()
    for k, (portee, xs, motifs) in sorted(groupes.items()):
        ordre = [m for m, _ in motifs]
        cand = sorted((x for x in xs if x["neg"] and set(x["crit"]) & set(ordre)), key=lambda x: x["ordre"], reverse=True)
        ecartes, reservoir, vus = collections.Counter(), [], set()
        for x in cand:
            m = motif_ecart(x["texte"])
            if m: ecartes[m] += 1; continue
            e = empreinte(x["texte"])
            if len(reservoir) < RESERVOIR_MAX and e not in vus:
                vus.add(e)
                reservoir.append({"empreinte": e, "date": x["date"][:7], "criteres": [m for m in ordre if m in x["crit"]], "texte": texte_publiable(x["texte"])})
        total.update(ecartes); total["candidats"] += len(cand); total["passent"] += len(cand) - sum(ecartes.values())
        out[k] = {"portee": portee, "candidats": len(cand), "passent": len(cand) - sum(ecartes.values()), "ecartes": dict(ecartes), "reservoir": reservoir}
    return out, total


def ecrire_candidats(chemin, cibles_retours, date_spp, debut):
    """Réservoir de candidats, HORS DÉPÔT (textes non revus) : à côté de l'export, dans ~/Documents/cartographie/qualite_spp/.
    Régénéré entièrement à chaque export : un retour retiré de l'export n'y reste pas (purge à la source)."""
    doc = {"objet": "Candidats aux extraits Services Publics+ (filtre automatique passé, revue d'identifiabilité à faire) : hors dépôt, "
                    "lus par build_index.py et revue_spp.py. Régénéré par qualite.py à chaque export.",
           "source": {"jeu": JEU_SPP, "producteur": "DITP", "fichier": "export-experiences.csv", "date": date_spp, "debut": debut, "licence": LICENCE_SPP},
           "mention": MENTION_SPP, "cibles": cibles_retours}
    Path(chemin).write_text(json.dumps(doc, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    return doc

def etude_spp_suite(A, recs, obs_par_nom, debut):
    sp = [r for r in recs if r["k"] == "sp"]
    toutes = list(lire_lignes_spp(A.spp)); L = [x for x in toutes if x["date"] >= debut]
    fiche = lambda r: {"id": r["id"], "titre": r["t"], "url_fiche": r["u"], "service_en_ligne": r.get("l", "")}
    out = {"objet": "Suite de l'étude Services Publics + (qualite.py --proposer-spp) : ANTS par domaine, France Travail, retours sur les "
                    "étrangers, part des étrangers dans les préfectures rattachées aux démarches Démarche Numérique. Rien n'est appliqué.",
           "periode": {"debut": debut, "fichier": A.date_spp}, "seuils": {"retours": SEUIL_RETOURS, "motif": SEUIL_MOTIF, "part_forte": PART_FORTE}}

    # 1. ANTS, découpée par domaine : un retour ne compte pour un domaine que si toutes ses démarches nommées en relèvent.
    ants, noms, par_dom, hors = ants_par_domaine(L, obs_par_nom)
    doms = []
    for d, dom in ANTS_DOMAINES.items():
        fs = [fiche(r) for r in sp if r.get("l") and _domaine(r["l"]) == d]
        dn = collections.Counter(n for x in par_dom[dom] for n in x["dms"])
        doms.append({"domaine": dom, "adresse": d, **agreger(par_dom[dom]), "demarches_nommees": [[k, v, noms[k][1]] for k, v in dn.most_common()],
                     "fiches": fs})
    out["ants"] = {"structure": ANTS, "retours": len(ants), "non_comptes": dict(hors), "domaines": doms,
                   "noms_hors_domaine": sorted([[k, sum(1 for x in ants if k in x["dms"]), v[1]] for k, v in noms.items() if v[0] is None], key=lambda t: -t[1]),
                   "fiches_ants_non_retenues": [fiche(r) for r in sp if r.get("l") and _domaine(r["l"]).endswith("ants.gouv.fr") and _domaine(r["l"]) not in ANTS_DOMAINES]}

    # 2. France Travail : directions régionales additionnées (un retour compté une fois).
    ft = [x for x in L if any(re.match(FT_DR, s) for s in x["st"])]
    autres_ft = [x for x in L if not any(re.match(FT_DR, s) for s in x["st"]) and any(re.search(r"france travail", s, re.I) for s in x["st"])]
    dr = collections.Counter(s for x in ft for s in x["st"] if re.match(FT_DR, s))
    dn = collections.Counter(n for x in ft for n in x["dms"])
    out["france_travail"] = {"structure": "France Travail (directions régionales additionnées)", **agreger(ft),
                             "directions_regionales": dr.most_common(), "retours_sans_demarche_nommee": sum(1 for x in ft if not x["dms"]),
                             "demarches_nommees_distinctes": len(dn), "demarches_nommees": dn.most_common(15),
                             "autres_structures_france_travail_non_comptees": {"structures": len({s for x in autres_ft for s in x["st"] if re.search("france travail", s, re.I)}), "retours": len(autres_ft)},
                             "domaine": FT_DOMAINE, "fiches": [fiche(r) for r in sp if r.get("l") and _domaine(r["l"]) == FT_DOMAINE],
                             "fiches_autres_domaines_france_travail": [fiche(r) for r in sp if r.get("l") and re.search(r"francetravail|pole-emploi", _domaine(r["l"])) and _domaine(r["l"]) != FT_DOMAINE]}

    # 3. Étrangers : tout le fichier, sans seuil.
    def compte(xs): return {"tout_le_fichier": len(xs), "deux_ans": sum(1 for x in xs if x["date"] >= debut)}
    E = [x for x in toutes if est_etranger(x)]
    dms = collections.Counter(d for x in toutes for d in x["dms"] if re.search(ETR_MOTS, d, re.I))
    sts = collections.Counter(s for x in toutes for s in x["st"] if re.search(ETR_MOTS, s, re.I))
    out["etrangers"] = {
        "definition": "retour dont une typologie est %s, ou un tag métier %s, ou une démarche nommée liée aux étrangers (hors Français établis à l'étranger)"
                      % (sorted(ETR_TYPOLOGIES), sorted(ETR_TAGS)),
        "retours": compte(E), "annees": sorted(collections.Counter(x["date"][:4] for x in E).items()),
        "par_typologie": {t: compte([x for x in E if t in x["ty"]]) for t in sorted(ETR_TYPOLOGIES)},
        "par_tag": {t: compte([x for x in E if t in x["tags"]]) for t in sorted(ETR_TAGS)},
        "sans_demarche_nommee": compte([x for x in E if not x["dms"]]),
        "sans_structure": compte([x for x in E if not x["st"]]),
        "demarches_nommees_qui_citent_ces_mots": [[d, n, "Français établis à l'étranger (hors sujet)" if re.search(FR_ETRANGER, d) else "étrangers"] for d, n in dms.most_common()],
        "structures_qui_citent_ces_mots": [[s, n, "Français établis à l'étranger (hors sujet)" if re.search(FR_ETRANGER + r"|à l'étranger", s) else "étrangers"] for s, n in sts.most_common()],
        "structures_des_retours": collections.Counter(s for x in E for s in x["st"]).most_common(30),
        "typologies_des_retours": collections.Counter(t for x in E for t in x["ty"]).most_common(15),
        "lignes_observatoire": [[o[0]["ID Démarche"], o[0]["Nom Démarche"], _domaine(o[0].get("URL Démarche"))] for k, o in obs_par_nom.items()
                                if re.search(ETR_MOTS, o[0]["Nom Démarche"], re.I) and not re.search(FR_ETRANGER, o[0]["Nom Démarche"])],
        "fiches_vers_anef": [fiche(r) for r in sp if r.get("l") and _domaine(r["l"]) == ANEF]}

    # 4. Préfectures rattachées aux démarches DN par leur organisme : part des retours sur les étrangers.
    dn_pref = collections.defaultdict(list)
    for r in recs:
        if r["k"] == "dn" and r.get("spp") and r["spp"][3] and re.match(r"(Sous-)?[Pp]r[ée]fecture", r["spp"][3]): dn_pref[cle(r["spp"][3])].append(r)
    prefs = []
    for k, rs in sorted(dn_pref.items(), key=lambda kv: -len(kv[1])):
        xs = [x for x in L if k in {cle(s) for s in x["st"]}]; e = [x for x in xs if est_etranger(x)]; ne = [x for x in xs if not est_etranger(x)]
        de = [r for r in rs if re.search(DN_ETR_MOTS, r["t"], re.I)]
        sans = agreger(ne)
        prefs.append({"structure": rs[0]["spp"][3], **{k2: v for k2, v in agreger(xs).items() if k2 != "vigilance"}, "etrangers": len(e),
                      "part_etrangers": round(len(e) / len(xs), 3) if xs else 0, "forte": bool(xs) and len(e) / len(xs) >= PART_FORTE,
                      "sans_etrangers": sans, "demarches_dn": len(rs), "demarches_dn_etrangers": [[r["id"], r["t"]] for r in de]})
    forte = [p for p in prefs if p["forte"]]
    out["prefectures"] = {"definition_etrangers": "comme pour la partie étrangers", "structures": prefs,
        "bilan": {"structures": len(prefs), "demarches_dn_avec_vigilance_prefecture": sum(p["demarches_dn"] for p in prefs),
                  "structures_part_forte": len(forte),
                  "demarches_dn_non_etrangers_des_prefectures_part_forte": sum(p["demarches_dn"] - len(p["demarches_dn_etrangers"]) for p in forte),
                  "demarches_dn_etrangers_des_prefectures_part_forte": sum(len(p["demarches_dn_etrangers"]) for p in forte),
                  "variante_sans_etrangers_vigilance_gardee": sum(p["demarches_dn"] - len(p["demarches_dn_etrangers"]) for p in prefs if p["sans_etrangers"]["vigilance"]),
                  "variante_sans_etrangers_vigilance_perdue": sum(p["demarches_dn"] - len(p["demarches_dn_etrangers"]) for p in prefs if not p["sans_etrangers"]["vigilance"])}}
    (D / "assistant" / "spp_suite_propositions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


def rapport_suite(o):
    p = print; mot = lambda m: ", ".join(f"{a} ({b})" for a, b in m) or "aucun"
    a = o["ants"]
    p(f"\n## Partie 3 : ANTS par domaine\n\n{a['retours']} retours sur la structure « {a['structure']} » ; non comptés : "
      + " ; ".join(f"{k} {v}" for k, v in a["non_comptes"].items()) + ".\n")
    p("| Domaine | Retours | Négatifs | Motifs | Vigilance | Fiches (adresse) |\n|---|---|---|---|---|---|")
    for d in a["domaines"]:
        p(f"| {d['domaine']} | {d['n']} | {d['neg']} | {mot(d['motifs'])} | {'oui' if d['vigilance'] else 'non'} | {len(d['fiches'])} ({d['adresse']}) |")
    for d in a["domaines"]:
        p(f"\n**{d['domaine']}** : démarches nommées comptées — " + " ; ".join(f"{k} ({v}, par {m})" for k, v, m in d["demarches_nommees"]))
        p("\nFiches : " + " ; ".join(f"[{f['id']}]({f['url_fiche']}) {f['titre'][:70]}" for f in d["fiches"]))
    p("\nNoms écartés (hors des trois domaines) : " + " ; ".join(f"{k} ({n}, {m})" for k, n, m in a["noms_hors_domaine"][:15]))
    p("\nFiches ANTS d'une autre adresse, non retenues : " + " ; ".join(f"[{f['id']}]({f['url_fiche']}) {f['titre'][:60]} ({_domaine(f['service_en_ligne'])})" for f in a["fiches_ants_non_retenues"]))
    f = o["france_travail"]
    p(f"\n## Partie 4 : France Travail\n\n| | |\n|---|---|\n| Directions régionales additionnées | {len(f['directions_regionales'])} |"
      f"\n| Retours (comptés une fois) | {f['n']} |\n| Négatifs | {f['neg']} |\n| Motifs | {mot(f['motifs'])} |\n| Vigilance | {'oui' if f['vigilance'] else 'non'} |"
      f"\n| Retours sans démarche nommée | {f['retours_sans_demarche_nommee']} |\n| Démarches nommées distinctes | {f['demarches_nommees_distinctes']} |"
      f"\n| Autres structures France Travail, non comptées | {f['autres_structures_france_travail_non_comptees']['structures']} structures, {f['autres_structures_france_travail_non_comptees']['retours']} retours |"
      f"\n| Fiches vers {f['domaine']} | {len(f['fiches'])} |\n")
    p("Démarches nommées les plus citées : " + " ; ".join(f"{k} ({v})" for k, v in f["demarches_nommees"][:10]))
    p("\nFiches : " + " ; ".join(f"[{x['id']}]({x['url_fiche']}) {x['titre'][:70]}" for x in f["fiches"]))
    p("\nFiches vers un autre domaine France Travail, non retenues : " + " ; ".join(f"[{x['id']}]({x['url_fiche']}) {x['titre'][:50]} ({_domaine(x['service_en_ligne'])})" for x in f["fiches_autres_domaines_france_travail"]))
    e = o["etrangers"]; c = lambda v: f"{v['tout_le_fichier']} | {v['deux_ans']}"
    p(f"\n## Partie 5 : étrangers (tout le fichier, sans seuil)\n\nDéfinition : {e['definition']}.\n\n| | Tout le fichier | Deux ans |\n|---|---|---|")
    p(f"| Retours sur les étrangers | {c(e['retours'])} |\n| dont sans démarche nommée | {c(e['sans_demarche_nommee'])} |\n| dont sans structure | {c(e['sans_structure'])} |")
    for t, v in e["par_typologie"].items(): p(f"| typologie « {t} » | {c(v)} |")
    for t, v in e["par_tag"].items(): p(f"| tag métier « {t} » | {c(v)} |")
    p("\nPar année : " + ", ".join(f"{a} : {n}" for a, n in e["annees"]))
    p("\nDémarches nommées qui citent ces mots (tout le fichier) : " + " ; ".join(f"{d} ({n}, {k})" for d, n, k in e["demarches_nommees_qui_citent_ces_mots"] if "," not in d or k == "étrangers"))
    p("\nStructures qui citent ces mots : " + " ; ".join(f"{s} ({n}, {k})" for s, n, k in e["structures_qui_citent_ces_mots"]))
    p("\nStructures des retours sur les étrangers : " + " ; ".join(f"{s} ({n})" for s, n in e["structures_des_retours"][:15]))
    p("\nLignes de l'Observatoire sur les étrangers : " + " ; ".join(f"{i} {n[:70]} ({d})" for i, n, d in e["lignes_observatoire"]))
    p(f"\nFiches service-public vers l'ANEF (administration-etrangers-en-france.interieur.gouv.fr) : {len(e['fiches_vers_anef'])}")
    pr = o["prefectures"]; b = pr["bilan"]
    p(f"\n## Partie 6 : préfectures rattachées aux démarches Démarche Numérique\n\n| Préfecture | Retours | Étrangers | Part | Motifs | Sans les étrangers : retours, motifs | Démarches DN | dont sur les étrangers |\n|---|---|---|---|---|---|---|---|")
    for x in pr["structures"]:
        s = x["sans_etrangers"]
        p(f"| {x['structure']} | {x['n']} | {x['etrangers']} | {round(100 * x['part_etrangers'])} %{' (forte)' if x['forte'] else ''} | {mot(x['motifs'])} | "
          f"{s['n']}, {mot(s['motifs']) if s['vigilance'] else 'plus de vigilance'} | {x['demarches_dn']} | {len(x['demarches_dn_etrangers'])} |")
    p(f"\n{b['structures']} préfectures, {b['demarches_dn_avec_vigilance_prefecture']} démarches DN avec leur vigilance ; part forte (≥ {round(100 * PART_FORTE)} %) : "
      f"{b['structures_part_forte']} préfectures, {b['demarches_dn_non_etrangers_des_prefectures_part_forte']} démarches DN hors étrangers qui perdraient la vigilance, "
      f"{b['demarches_dn_etrangers_des_prefectures_part_forte']} sur les étrangers qui la garderaient. Variante (vigilance recalculée sans les retours sur les étrangers, "
      f"pour toutes les préfectures) : {b['variante_sans_etrangers_vigilance_gardee']} démarches DN hors étrangers la gardent, {b['variante_sans_etrangers_vigilance_perdue']} la perdent.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--observatoire", required=True); ap.add_argument("--edition", required=True)
    ap.add_argument("--spp", required=True); ap.add_argument("--date-spp", required=True, help="date du fichier export-experiences.csv (AAAA-MM-JJ)")
    ap.add_argument("--candidats", help="réservoir des extraits, hors dépôt (défaut : candidats_spp.json à côté de l'export)")
    ap.add_argument("--proposer", action="store_true", help="liste les rattachements univoques Observatoire → index absents de observatoire_rattachement.json")
    ap.add_argument("--proposer-spp", action="store_true", help="étude : propositions de rattachement Services Publics + (démarches nommées, structures), "
                    "écrites dans spp_rattachement_propositions.json et spp_structures_propositions.json ; rapport Markdown sur la sortie ; rien n'est appliqué")
    A = ap.parse_args()
    if A.proposer_spp: proposer_spp(A); return
    obs = []
    for o in lire_observatoire(A.observatoire):
        taux = (o.get("Taux audit RGAA") or "").replace("\xa0", " ").replace(",00 %", " %").strip()
        obs.append({"id": o["ID Démarche"], "nom": o["Nom Démarche"], "url": (o.get("URL Démarche") or "").strip(),
                    "acc": STATUTS.get((o.get("Prise en compte Handicap") or "").strip(), ""), "taux": taux,
                    "fc": (o.get("FranceConnect") or "").strip(), "dlnuf": (o.get("Score DLNUF") or "").strip(),
                    "date_declaration": (o.get("Date Publication Déclaration") or "").strip()})
    if A.proposer: proposer(obs); return
    spp, debut = lire_spp(A.spp, datetime.date.fromisoformat(A.date_spp))
    out = {"objet": "Agrégats d'accessibilité et de vigilance, produits par scripts/assistant/qualite.py et lus par build_index.py. Aucun texte d'usager, aucun pseudonyme.",
           "sources": {"observatoire": {"edition": A.edition, "jeu": "https://www.data.gouv.fr/datasets/observatoire-de-la-qualite-des-demarches-en-ligne"},
                       "spp": {"date": A.date_spp, "debut": debut, "jeu": "https://www.data.gouv.fr/datasets/64c062e02590f67d0f9f7201",
                               "seuil_retours": SEUIL_RETOURS, "seuil_motif": SEUIL_MOTIF, "criteres": CRITERES}},
           "observatoire": obs, "spp": spp}
    obs_par_nom = collections.defaultdict(list)
    for o in lire_toutes_obs(A.observatoire): obs_par_nom[cle(o["Nom Démarche"])].append(o)
    out["spp_cibles"] = cibles_spp(A.spp, obs_par_nom, debut)
    (D / "assistant" / "qualite.json").write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"Observatoire : {len(obs)} démarches ; Services Publics + depuis {debut} : {len(spp['demarche'])} démarches et "
          f"{len(spp['structure'])} structures d'au moins {SEUIL_RETOURS} retours")
    cr, total = retours_spp(A.spp, obs_par_nom, debut, spp, out["spp_cibles"])
    fc = Path(A.candidats).expanduser() if A.candidats else Path(A.spp).expanduser().resolve().parent / "candidats_spp.json"
    ecrire_candidats(fc, cr, A.date_spp, debut)
    print(f"Candidats (hors dépôt) : {fc} ; {sum(1 for v in cr.values() if v['reservoir'])} cibles sur {len(cr)} ; {total['candidats']} retours candidats, "
          f"{total['passent']} passent le filtre ; écartés par règle : " + ", ".join(f"{k} {v}" for k, v in total.most_common() if k not in ("candidats", "passent")))


if __name__ == "__main__":
    main()
