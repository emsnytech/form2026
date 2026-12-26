#!/usr/bin/env python3
"""Codification des démarches nouvelles, champs par règle (consigne du 6 décembre 2026, phase 1).

    python3 scripts/assistant/codification_regles.py [--carto ~/Documents/cartographie] [--export <export>.json.gz] [--a-sec]

Pour toutes les démarches du catalogue FORM en attente d'enrichissement (`enrichissement_en_attente: true` dans
app_demarches_*.json ; depuis la partie A de la consigne « l'explorateur » du 6 décembre 2026, plus seulement celles d'au
moins 10 dossiers ou de l'index du répertoire), applique
à l'export du jour (le plus récent de <carto>/exports/, celui que maj.py télécharge chaque semaine) les règles qui ont
produit les mêmes champs pour les démarches enrichies, reprises telles quelles des scripts SQL de
<carto>/classification/ (identité vérifiée sur les 43 572 démarches de la base de septembre, voir la PR) :

- enrichissement_champs_api.sql : nb_champs, nb_pj, nb_infos_api_isable, nb_pj_api_isable ;
- redondance_siret_localisation.sql : loc_siege_redondante ;
- public_cible : a_siret, a_rna (champ Siret / RNA du formulaire, blocs répétables compris) ;
- selection_v3.sql : cerfa_numeros (numéro CERFA dans une pièce, un titre ou une explication) et fiches_dila (fiche
  service-public.gouv.fr qui renvoie vers l'adresse /commencer/ de la démarche : <carto>/dila/dila_liens_demarches.jsonl,
  écrit par maj_dila.py) ;
- geo_ministere.sql : region (table département → région) ;
- for_individual : forIndividual de l'export ;
- essentielle (règle E1) : la démarche est citée par l'Observatoire des démarches essentielles
  (<carto>/app/app_essentielles.json, `demarche_numerique_id`), règle qui redonne 99,9 % du catalogue enrichi ;
- ministere (règle M1, estimée) : le ministère commun à toutes les démarches enrichies de même organisme, s'il y en a au
  moins 3 et qu'elles ont toutes le même ministère (table recalculée à chaque passage sur le catalogue enrichi ; 98,2 % sur
  l'échantillon de 500, 97,3 % sur le stock) ; sinon rien.

Écrit donnees/assistant/codification_nouvelles.json : {"DN-<n>": {champ: {"valeur": …, "source": "regle", "date":
"AAAA-MM-JJ"}}}. Les champs de source « claude_code » ou « editeur » ne sont jamais touchés ; une démarche devenue enrichie
(ou sortie du catalogue) est retirée du fichier ; jamais une démarche enrichie. Idempotent : sur le même export, un champ
qui ne change pas garde sa date, et le fichier reste identique. Lu par build_index.py en secours seulement.

Démarches de test (consigne du 7 décembre 2026) : une démarche en attente que reconnaît est_demarche_test
(scripts/assistant/demarches_test.py, définition dans donnees/assistant/demarches_test.json) sort de la codification. Son
entrée ne porte plus que demarche_test (true) et test_motif (motif reconnu), source « regle », ou « editeur » si l'éditeur l'a
confirmée dans tests_confirmes ; tout autre champ, jugé compris, en est retiré. Elle n'est pas comptée parmi les démarches
sans public codé ; la ligne « ALERTE : N démarches nouvelles détectées comme tests » les liste pour le rapport de maj.py.

Niveau estimé et gains (consigne « niveau estimé et gains », décembre 2026 ; scripts/assistant/niveau_estime.py, règles
dans donnees/assistant/niveau_estime.json), dans des champs À PART, jamais dans niveau_brut_v7 ni dans un gain_*_v7 (le mix
et les totaux ne lisent que ceux-là) :
- niveau_estime : R1 (nb_pj ≥ 8 → complexe) ou R2 (nb_champs + 5 × nb_pj ≤ 33 et nb_champs ≤ 19 → simple), seulement si la
  règle tient 95 % de précision stricte sur les démarches enrichies ET sur l'échantillon de 500 (revérifié à chaque passage ;
  sinon ALERTE et règle non appliquée) ; ailleurs, pas de niveau ;
- gain_admin_{bas,central,haut}_calcule (règle GA) : dossiers du catalogue × coût évité par dossier, exact sans niveau ;
- gain_demat_{bas,haut}_estime (règle du niveau) : seulement là où un niveau estimé existe ;
- le gain usagers du préremplissage n'est pas calculé.
Mêmes paramètres (donnees/gains/parametres_v10.csv) et même arrondi que le CSV v10. Une démarche de test n'en reçoit aucun.

Le public (categorie) est codé par les règles de codification_regles_public.json quand elles s'appliquent, sinon jugé par
lots (codification_jugement.py). Non codés (restent « en attente ») : evenement, typologie, niveau d'origine
(niveau_brut_v7), durées, gain usagers du préremplissage, categories_detail, opportunités. codification_catalogue.py reporte
ensuite le fichier dans le catalogue.
"""
import argparse, datetime, glob, gzip, json, os, re, sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from demarches_test import est_demarche_test
import niveau_estime as NE
SORTIE = RACINE / "donnees" / "assistant" / "codification_nouvelles.json"
CHAMPS_REGLE = ["nb_champs", "nb_pj", "nb_infos_api_isable", "nb_pj_api_isable", "loc_siege_redondante", "a_siret", "a_rna",
                "for_individual", "region", "fiches_dila", "cerfa_numeros", "essentielle", "ministere"]
CHAMPS_ESTIMES = NE.CHAMPS   # niveau estimé (R1, R2) et gains, champs à part : jamais niveau_brut_v7 ni gain_*_v7
CHAMPS_JUGES = ["categorie", "evenement"]
CHAMPS_TEST = ["demarche_test", "test_motif"]
SOURCES = ("regle", "claude_code", "editeur")
MINISTERE_SUPPORT_MIN = 3   # règle M1 : au moins 3 démarches enrichies du même organisme, toutes du même ministère


# ---------- ILIKE de DuckDB : insensible à la casse, « % » = n'importe quelle suite, comparaison du texte entier
def _ilike(motif):
    rx = re.compile("".join(".*" if c == "%" else "." if c == "_" else re.escape(c) for c in motif), re.I | re.S)
    return lambda s: s is not None and rx.fullmatch(s) is not None


def _un(*motifs):
    f = [_ilike(m) for m in motifs]
    return lambda s: any(g(s) for g in f)


# enrichissement_champs_api.sql, pj_api_isable (champs PieceJustificative)
_PJ_SIMPLE = _un("%kbis%", "%k-bis%", "%extrait rcs%", "%extrait k%bis%", "%statuts%")
_BILAN = _ilike("%bilan%")
_BILAN_CONTEXTE = _un("%exercice%", "%comptable%", "%compte de r%sultat%", "%commissaire aux comptes%", "%liasse fiscale%")
_BILAN_FAUX_AMIS = _un("%pr%visionnel%", "%formation%", "%p%dagogique%", "%qualitatif%", "%comp%tences%", "%carbone%",
                       "%hydrique%", "%social%", "%de l'action%")
_PJ_SUITE = _un("%liasse fiscale%", "%compte de r%sultat%", "%certificat fiscal%")
_ATT_FISCALE, _PARENT = _ilike("%attestation fiscale%"), _ilike("%parent%")
_PJ_FIN = _un("%attestation urssaf%", "%attestation de vigilance%", "%certificat de situation sociale%", "%attestation msa%",
              "%attestation p%le emploi%", "%attestation france travail%", "%certificat d'immatriculation%", "%carte grise%",
              "%justificatif d'immatriculation%")
# enrichissement_champs_api.sql, info_api_isable (champs hors pièces, titres et explications)
TYPES_API = {"Siret", "RNA", "Commune", "Departement", "Region", "Pays", "Epci", "AnnuaireEducation", "RNF"}
_INFO = _un("%siren%", "%d%nomination%", "%raison sociale%", "%forme juridique%", "%activit% principale%", "%code ape%",
            "%code naf%", "%chiffre d'affaires%", "%capital social%", "%tva intracommunautaire%", "%effectif de l'entreprise%",
            "%effectif de l'%tablissement%", "%immatriculation du v%hicule%", "%carte grise%", "%si%ge social%",
            "%immatriculation au rcs%")
# redondance_siret_localisation.sql
_SIEGE = _un("%si%ge social%", "%si%ge de l'entreprise%", "%si%ge de la soci%t%")
_SI_DIFF = _ilike("%si diff%")
# selection_v3.sql (demarches_cerfa)
_CERFA = _ilike("%cerfa%")
CERFA_RE = re.compile(r"cerfa[^0-9]{0,10}([0-9]{4,5})")
COMMENCER_RE = re.compile(r"/commencer/([A-Za-z0-9\-]+)")
# geo_ministere.sql, ref_departement_region
REGIONS = {
    "Auvergne-Rhône-Alpes": "01,03,07,15,26,38,42,43,63,69,73,74", "Bourgogne-Franche-Comté": "21,25,39,58,70,71,89,90",
    "Bretagne": "22,29,35,56", "Centre-Val de Loire": "18,28,36,37,41,45", "Corse": "2A,2B,20",
    "Grand Est": "08,10,51,52,54,55,57,67,68,88", "Hauts-de-France": "02,59,60,62,80", "Île-de-France": "75,77,78,91,92,93,94,95",
    "Normandie": "14,27,50,61,76", "Nouvelle-Aquitaine": "16,17,19,23,24,33,40,47,64,79,86,87",
    "Occitanie": "09,11,12,30,31,32,34,46,48,65,66,81,82", "Pays de la Loire": "44,49,53,72,85",
    "Provence-Alpes-Côte d'Azur": "04,05,06,13,83,84", "Guadeloupe": "971", "Martinique": "972", "Guyane": "973",
    "La Réunion": "974", "Saint-Pierre-et-Miquelon": "975", "Mayotte": "976", "Saint-Barthélemy": "977", "Saint-Martin": "978",
    "Polynésie française": "987", "Nouvelle-Calédonie": "988"}
REGION_DE = {d: r for r, ds in REGIONS.items() for d in ds.split(",")}   # virgules : une suite de numéros séparés par des espaces ressemble à un téléphone (retirer_contacts.py --check)


def pj_api_isable(libelle):
    return bool(_PJ_SIMPLE(libelle) or (_BILAN(libelle) and _BILAN_CONTEXTE(libelle) and not _BILAN_FAUX_AMIS(libelle))
                or _PJ_SUITE(libelle) or (_ATT_FISCALE(libelle) and not _PARENT(libelle)) or _PJ_FIN(libelle))


def info_api_isable(type_champ, libelle):
    return type_champ in TYPES_API or _INFO(libelle)


def regles_champs(champs):
    """Champs d'une démarche → valeurs par règle. `champs` : [(type court, libellé, description)], blocs répétables compris
    (aplatis, comme la table `champs` de la base de septembre)."""
    types = {t for t, _, _ in champs}
    siret = "Siret" in types
    cerfa = set()
    for t, lib, desc in champs:
        if t in ("PieceJustificative", "Explication", "HeaderSection") and (_CERFA(lib) or _CERFA(desc)):
            m = CERFA_RE.search(((lib or "") + " " + (desc or "")).lower())
            if m and m.group(1): cerfa.add(m.group(1))
    return {
        "nb_champs": len(champs),
        "nb_pj": sum(t == "PieceJustificative" for t, _, _ in champs),
        "nb_infos_api_isable": sum(info_api_isable(t, lib) for t, lib, _ in champs if t not in ("PieceJustificative", "HeaderSection", "Explication")),
        "nb_pj_api_isable": sum(pj_api_isable(lib) for t, lib, _ in champs if t == "PieceJustificative"),
        "loc_siege_redondante": siret and any(t in ("Address", "Commune", "Departement", "Region") and _SIEGE(lib) and not _SI_DIFF(lib)
                                              for t, lib, _ in champs),
        "a_siret": 1 if siret else 0,
        "a_rna": 1 if "RNA" in types else 0,
        "cerfa_numeros": "; ".join(sorted(cerfa)) or None,
    }


# Champs reliés à une source (REFERENCE_champs_relies_demarche_numerique.md, relue le 26 décembre 2026) : reconnus par leur
# seul type, ils récupèrent des données. À part de TYPES_API et de nb_infos_api_isable, qui mesurent le potentiel et ne
# changent pas. Listes simples (rien n'est récupéré) : Pays, Departement, Region, Epci.
TYPES_RELIES = ("Siret", "RNA", "RNF", "AnnuaireEducation", "Address", "Commune", "Referentiel", "QuotientFamilial", "EtudiantBoursier",
                "AAH", "AEEH", "ARS")   # les trois derniers : FranceConnect, juillet 2026, encore absents de l'export
TYPES_LISTES = ("Pays", "Departement", "Region", "Epci")


def champs_relies(types):
    """{type: nombre} des champs reliés à une source, dans l'ordre de TYPES_RELIES."""
    types = list(types)
    return {t: types.count(t) for t in TYPES_RELIES if t in types}


def siege_redemande(champs, for_individual):
    """Piste : adresse du siège demandée à part alors que le SIRET est donné (il donne l'adresse de l'établissement) : étape d'identité d'une personne morale, ou champ Siret.
    Même règle de libellé que loc_siege_redondante, qui ne voyait que le champ Siret. `champs` : [(type, libellé), …]."""
    if for_individual is not False and not any(t == "Siret" for t, _ in champs): return False
    return any(t in ("Address", "Commune", "Departement", "Region") and _SIEGE(lib) and not _SI_DIFF(lib) for t, lib in champs)


def fiches_dila(url, liens):
    m = COMMENCER_RE.search(url or "")
    f = sorted(liens.get(m.group(1), ())) if m else []
    return "; ".join(f) or None


def aplatir(ch):
    for c in ch or []:
        yield ((c.get("__typename") or "").replace("ChampDescriptor", ""), c.get("label"), c.get("description"))
        yield from aplatir(c.get("champDescriptors"))


def catalogue(form):
    return [r for f in sorted(glob.glob(str(Path(form) / "app_demarches_*.json"))) for r in json.load(open(f, encoding="utf-8"))]


def table_ministere(cat):
    """Règle M1 : organisme → ministère, à partir des seules démarches enrichies. Un organisme n'y entre que si toutes ses
    démarches enrichies (au moins MINISTERE_SUPPORT_MIN) ont le même ministère, non vide."""
    g = {}
    for r in cat:
        if r.get("enrichissement_en_attente") or not r.get("organisme"): continue
        g.setdefault(r["organisme"], Counter())[r.get("ministere") or ""] += 1
    return {o: next(iter(c)) for o, c in g.items() if len(c) == 1 and next(iter(c)) and sum(c.values()) >= MINISTERE_SUPPORT_MIN}


def essentielles(liste):
    """Règle E1 : identifiants des démarches citées par l'Observatoire (app_essentielles.json, `demarche_numerique_id`)."""
    return {x["demarche_numerique_id"] for x in liste if x.get("demarche_numerique_id") is not None}


def ministere_par_regle(fiche, table):
    """Ministère estimé d'une démarche EN ATTENTE (jamais une enrichie) : {"valeur", "regle": "M1"} ou None."""
    if fiche.get("enrichissement_en_attente") is not True:
        return None   # jamais une démarche enrichie
    m = table.get(fiche.get("organisme"))
    return {"valeur": m, "regle": "M1"} if m else None


# ---------- public (categorie) par règle : donnees/assistant/codification_regles_public.json (apprendre_regles_public.py)
REGLES_PUBLIC = RACINE / "donnees" / "assistant" / "codification_regles_public.json"
NOMBRES = {"IntegerNumber": "Number", "DecimalNumber": "Number"}
PUBLIC_PERMIS = {"particulier", "entreprise", "association", "collectivite", "mixte", "indetermine", "personne_morale"}


def regle_admise(r, gf):
    """Garde-fous de la consigne, revérifiés à l'exécution (une règle du fichier qui ne les tient pas n'est jamais appliquée) :
    précision stricte >= 95 % sur le stock (support >= 30) et sur l'échantillon de 500 (support >= 10), jamais agent_public."""
    return (r.get("categorie") in PUBLIC_PERMIS and r.get("categorie") != "agent_public"
            and r.get("precision_stricte", 0) >= 0.95 and r.get("support", 0) >= 30
            and r.get("precision_stricte_echantillon", 0) >= 0.95 and r.get("support_echantillon", 0) >= 10
            and gf.get("precision_stricte_min", 0) >= 0.95)


def regles_public(chemin=REGLES_PUBLIC):
    """Règles appliquées : niveau 0 s'il est marqué appliqué, niveau 1 ; chacune revérifiée par regle_admise()."""
    if not Path(chemin).exists(): return []
    R = json.loads(Path(chemin).read_text(encoding="utf-8")); gf = R.get("garde_fous", {})
    n0 = [dict(r, id=r["regle"]) for r in R.get("niveau_0", []) if r.get("appliquee")]
    return [r for r in n0 + R.get("niveau_1", []) if regle_admise(r, gf)]


def condition_vraie(si, d):
    """d = {a_siret, a_rna, for_individual, type_organisme, types} ; si = [[clé, valeur], …] (« sans_champ » : type absent)."""
    for k, v in si:
        if k == "a_siret": ok = str(int(d["a_siret"] == 1)) == v
        elif k == "a_rna": ok = str(int(d["a_rna"] == 1)) == v
        elif k == "for_individual": ok = ("oui" if d["for_individual"] else "non") == v
        elif k == "type_organisme": ok = str(d["type_organisme"]) == v
        elif k == "champ": ok = v in d["types"]
        elif k == "sans_champ": ok = v not in d["types"]
        else: ok = False
        if not ok: return False
    return True


def public_par_regle(fiche, d, regles):
    """Catégorie donnée par les règles à une démarche EN ATTENTE (jamais une enrichie), si toutes celles qui s'appliquent
    s'accordent ; sinon rien (le jugement tranche). Renvoie {"valeur", "regle"} ou None."""
    if not fiche.get("enrichissement_en_attente"): return None
    m = [r for r in regles if condition_vraie(r["si"], d)]
    if not m or len({r["categorie"] for r in m}) > 1: return None
    return {"valeur": m[0]["categorie"], "regle": ", ".join(r["id"] for r in m)}


def niveau_et_gains(v, nb_dossiers, admises, DN):
    """Niveau estimé et gains d'une démarche en attente (consigne « niveau estimé et gains ») : {champ: {"valeur", "regle"}}.
    Gain administration (règle GA) pour toute démarche dont on connaît les dossiers : exact, sans niveau. Niveau estimé
    seulement si une règle admise (R1, R2) s'applique ; gain de dématérialisation seulement dans ce cas, estimé, avec la
    règle du niveau. Jamais de champ d'origine (niveau_brut_v7, gain_*_v7)."""
    out = {}
    if nb_dossiers is not None:
        for k, x in NE.gains_admin(nb_dossiers, DN).items():
            out[f"gain_admin_{k}_calcule"] = {"valeur": x, "regle": DN["gains"]["regle_admin"]}
    niv, rid = NE.niveau_estime(v.get("nb_champs"), v.get("nb_pj"), admises, DN)
    if niv:
        out["niveau_estime"] = {"valeur": niv, "regle": rid}
        g = NE.gains_demat(nb_dossiers, v.get("for_individual"), niv, DN) if nb_dossiers is not None else None
        if g:
            out["gain_demat_bas_estime"] = {"valeur": g["bas"], "regle": rid}
            out["gain_demat_haut_estime"] = {"valeur": g["haut"], "regle": rid}
    return out


def douteuses_en_attente(attente):
    """[(DN-n, verdict, motif)] des démarches en attente douteuses ou au-dessus du seuil (« revue ») que l'éditeur n'a pas
    encore tranchées : présentées dans le rapport de maj.py, jamais écartées seules."""
    out = []
    for n, r in sorted(attente.items()):
        v = est_demarche_test(r.get("titre"), r.get("organisme"), r.get("nb_dossiers"), r.get("etat"), n)
        if v["verdict"] in ("douteux", "revue"): out.append((f"DN-{n}", v["verdict"], v["motif"]))
    return out


def tests_en_attente(attente):
    """{DN-n: (motif, source)} des démarches en attente que reconnaît est_demarche_test (source « editeur » si l'éditeur
    l'a confirmée, sinon « regle »)."""
    out = {}
    for n, r in attente.items():
        v = est_demarche_test(r.get("titre"), r.get("organisme"), r.get("nb_dossiers"), r.get("etat"), n)
        if v["test"]: out[f"DN-{n}"] = (v["motif"], "editeur" if v["motif"] == "editeur" else "regle")
    return out


def fusionner(ancien, calcule, en_attente, date, tests=None):
    """Nouveau contenu du fichier : champs « regle » remplacés (date gardée si la valeur ne change pas), champs jugés
    (claude_code, editeur) gardés tels quels, démarches qui ne sont plus en attente retirées. Une démarche de test (tests :
    {ident: (motif, source)}) ne garde que demarche_test et test_motif ; tous ses autres champs sont retirés."""
    out, tests = {}, tests or {}
    for ident in sorted(set(ancien) | set(calcule) | set(tests), key=lambda i: int(i[3:])):
        if ident not in en_attente: continue
        a = ancien.get(ident) or {}
        if ident in tests:
            motif, src = tests[ident]
            e = {}
            for k, v in (("demarche_test", True), ("test_motif", motif)):
                meme = a.get(k) and a[k].get("valeur") == v and a[k].get("source") == src
                e[k] = {"valeur": v, "source": src, "date": a[k]["date"] if meme else date}
            out[ident] = e; continue
        e = {k: v for k, v in a.items() if v.get("source") != "regle" and k not in CHAMPS_TEST}
        for k, v in (calcule.get(ident) or {}).items():
            if v is None or k in e: continue
            trace = v if isinstance(v, dict) else {"valeur": v}   # {"valeur", "regle"} : règle du public tracée
            a = (ancien.get(ident) or {}).get(k)
            meme = a and a.get("source") == "regle" and all(a.get(x) == y for x, y in trace.items())
            e[k] = {"valeur": trace["valeur"], "source": "regle", "date": a["date"] if meme else date, **{x: y for x, y in trace.items() if x != "valeur"}}
        if e: out[ident] = dict(sorted(e.items()))
    return out


def ecrire(chemin, d):
    """Une démarche par ligne (diff lisible)."""
    lignes = [f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in d.items()]
    Path(chemin).write_text("{\n" + ",\n".join(lignes) + "\n}\n" if lignes else "{}\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--form", default=str(RACINE), help="dépôt (app_demarches_*.json)")
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--export", help="export complet du descriptif (.json.gz) ; défaut : le plus récent de <carto>/exports/")
    ap.add_argument("--sortie", default=str(SORTIE))
    ap.add_argument("--regles-public", default=str(REGLES_PUBLIC), help="règles du public apprises (apprendre_regles_public.py)")
    ap.add_argument("--index", default=str(RACINE / "donnees" / "assistant" / "index.json"), help="ignoré depuis la partie A (toutes les démarches en attente sont codées) ; gardé pour les appels existants")
    ap.add_argument("--niveau-estime", default=str(NE.DEFINITION), help="règles du niveau estimé (donnees/assistant/niveau_estime.json)")
    ap.add_argument("--a-sec", action="store_true", help="calcule et résume, n'écrit rien")
    a = ap.parse_args()
    try:
        import ijson
    except ImportError:
        sys.exit("ijson est nécessaire (pip install ijson) : l'export complet pèse plus de 700 Mo décompressé")
    exports = sorted(glob.glob(os.path.join(a.carto, "exports", "*-demarches.json.gz")))
    src = a.export or (exports[-1] if exports else sys.exit("aucun export dans <carto>/exports/ : passer --export"))
    m = re.search(r"(\d{4})(\d{2})(\d{2})", os.path.basename(src))
    date = f"{m[1]}-{m[2]}-{m[3]}" if m else datetime.date.today().isoformat()
    cat = catalogue(a.form)
    attente = {r["demarche"]: r for r in cat if r.get("enrichissement_en_attente")}
    liens = {}
    for l in open(os.path.join(a.carto, "dila", "dila_liens_demarches.jsonl"), encoding="utf-8"):
        x = json.loads(l); liens.setdefault(x["slug"], set()).add(x["fiche_id"])
    RP = regles_public(a.regles_public)
    TM = table_ministere(cat)
    ess = essentielles(json.load(open(os.path.join(a.carto, "app", "app_essentielles.json"), encoding="utf-8")))
    DN = NE.charger(a.niveau_estime)
    admises, mesures = NE.regles_admises(cat, DN)
    calcule, vus, dossiers_export = {}, set(), {}
    with gzip.open(src, "rb") as f:
        for it in ijson.items(f, "item"):
            n = it.get("number")
            if n not in attente: continue
            vus.add(n); dossiers_export[f"DN-{n}"] = it.get("dossiersCount") or 0
            v = regles_champs(list(aplatir((it.get("revision") or {}).get("champDescriptors"))))
            v["for_individual"] = it.get("forIndividual")
            v["region"] = REGION_DE.get((it.get("service") or {}).get("departement"))
            v["fiches_dila"] = fiches_dila(it.get("demarcheURL"), liens)
            d = {"a_siret": v["a_siret"], "a_rna": v["a_rna"], "for_individual": v["for_individual"], "type_organisme": attente[n].get("type_organisme"),
                 "types": {NOMBRES.get(t, t) for t, _, _ in aplatir((it.get("revision") or {}).get("champDescriptors"))}}
            v["categorie"] = public_par_regle(attente[n], d, RP)
            v["essentielle"] = n in ess   # E1
            v["ministere"] = ministere_par_regle(attente[n], TM)
            v.update(niveau_et_gains(v, attente[n].get("nb_dossiers"), admises, DN))
            calcule[f"DN-{n}"] = v
    # Démarche en attente absente de l'export du jour (close ou retirée entre deux exports) : aucun champ lu dans le
    # formulaire, mais le gain administration (règle GA, exact, sans niveau) ne dépend que des dossiers du catalogue.
    for n in attente:
        if n not in vus: calcule[f"DN-{n}"] = niveau_et_gains({}, attente[n].get("nb_dossiers"), admises, DN)
    ancien = json.loads(Path(a.sortie).read_text(encoding="utf-8")) if Path(a.sortie).exists() else {}
    tests = tests_en_attente(attente)
    nouveau = fusionner(ancien, calcule, {f"DN-{n}" for n in attente}, date, tests)
    sans_public = [i for i in nouveau if "categorie" not in nouveau[i] and i not in tests]
    nouveaux_tests = sorted((i for i in tests if "demarche_test" not in (ancien.get(i) or {})), key=lambda i: int(i[3:]))
    par_source = Counter(e["categorie"]["source"] for e in nouveau.values() if "categorie" in e)
    print(f"Public : {len(RP)} règle(s) admise(s) ; codé par règle {par_source['regle']}, jugé {par_source['claude_code']}, "
          f"relu par l'éditeur {par_source['editeur']}.")
    dossiers = sum(dossiers_export.get(i, 0) for i in sans_public)
    print(f"Export {os.path.basename(src)} ({date}) : {len(attente)} démarches en attente dans le catalogue, {len(vus)} dans l'export, "
          f"{len(calcule)} codées ; ministère estimé (M1, {len(TM)} organismes) : {sum('ministere' in e for e in nouveau.values())}.")
    print(f"Champs par règle : {', '.join(CHAMPS_REGLE)} ; fiche service-public liée : {sum('fiches_dila' in e for e in nouveau.values())} ; "
          f"numéro CERFA : {sum('cerfa_numeros' in e for e in nouveau.values())}.")
    pct = lambda x: f"{x * 100:.1f} %".replace(".", ",")
    niv = Counter(e["niveau_estime"]["regle"] for e in nouveau.values() if "niveau_estime" in e)
    print("Niveau estimé (règles sûres, hors mix et totaux) : " + " ; ".join(
        f"{r['id']} ({r['niveau']}) {pct(mesures['enrichies'][r['id']]['precision'])} sur les enrichies, "
        f"{pct(mesures['echantillon_500'][r['id']]['precision'])} sur l'échantillon de 500, "
        + (f"{niv[r['id']]} démarches" if r["id"] in admises else "NON APPLIQUÉE") for r in DN["regles"])
        + f" ; gain administration calculé : {sum('gain_admin_central_calcule' in e for e in nouveau.values())} démarches.")
    for r in DN["regles"]:
        if r["id"] not in admises:
            print(f"ALERTE : règle {r['id']} du niveau estimé sous {DN['precision_min']:.0%} de précision (enrichies ou échantillon de 500) : "
                  f"non appliquée ; le seuil ne s'abaisse pas (donnees/assistant/niveau_estime.json).")
    print(f"Démarches de test : {len(tests)} en attente, hors codification ({sum(attente[int(i[3:])].get('nb_dossiers') or 0 for i in tests)} dossiers).")
    if nouveaux_tests:
        print(f"ALERTE : {len(nouveaux_tests)} démarches nouvelles détectées comme tests (écartées de la codification, du répertoire "
              f"et des vues par défaut de l'explorateur ; à corriger dans donnees/assistant/demarches_test.json, vraies_demarches) :")
        for i in nouveaux_tests:
            r_ = attente[int(i[3:])]
            print(f"  {i}\t{tests[i][0]}\t{r_.get('nb_dossiers') or 0} dossiers\t{(r_.get('titre') or '').strip()[:100]}\t{(r_.get('organisme') or '')[:60]}")
    douteuses = douteuses_en_attente(attente)
    if douteuses:
        print(f"ALERTE : {len(douteuses)} démarches nouvelles douteuses (motif de test sans contexte sûr, ou test au-dessus du seuil "
              f"de dossiers) : gardées et codifiées ; à trancher dans donnees/assistant/demarches_test.json (tests_confirmes ou vraies_demarches) :")
        for i, verdict, motif in douteuses:
            r_ = attente[int(i[3:])]
            print(f"  {i}\t{verdict} ({motif})\t{r_.get('nb_dossiers') or 0} dossiers\t{(r_.get('titre') or '').strip()[:100]}\t{(r_.get('organisme') or '')[:60]}")
    if not a.a_sec:
        ecrire(a.sortie, nouveau)
        print(f"Écrit : {a.sortie} ({len(nouveau)} démarches){' — inchangé' if nouveau == ancien else ''}.")
    print(f"ALERTE : {len(sans_public)} démarches nouvelles sans codification du public ({dossiers} dossiers)." if sans_public
          else "Toutes les démarches nouvelles du périmètre ont un public codé.")


if __name__ == "__main__":
    main()
