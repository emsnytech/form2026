"""Règles communes du référentiel des services de Démarche Numérique (carte des démarches par département).

Ce module n'invente pas de règle : il **importe** celles qui existent déjà dans le dépôt, telles qu'elles sont écrites,
pour les assembler en une seule famille d'organisme (consigne « carte des démarches par département », phase 2, PR A).

  - `07_etablissements.py` (fiche Éducation) : SEC, COL, LYC, SUP (établissement scolaire ou supérieur) ;
  - `32_local_national_interieur.py` : `na()` (normalisation) ;
  - `36_qui_instruit_interieur.py` : INSTR et `instr()` (famille de l'instructeur) ;
  - `40_variete_departements_interieur.py` : REGION (services régionaux de l'État) ;
  - `donnees/collectivites/methode/par.py` : `typ()` (nature de la collectivité) ;
  - `types_guichets.json` : type de guichet (« Où aller »), lu comme `ou_aller.js` ;
  - `departements.py` : noms et codes des départements (`_dans`, `_n`, DEPARTEMENTS).

Les scripts des fiches ministères sont des scripts, pas des modules : leurs règles sont lues par tranche (entre deux
repères écrits dans le script) et exécutées telles quelles. Un repère qui disparaît arrête tout (ImportError), plutôt que
de laisser une règle silencieusement vide. Les fiches gardent leurs règles et leurs chiffres publiés : rien n'y est écrit.

Ajouts propres au référentiel, signalés « (ajout) » : rectorat et académie, justice (absents d'INSTR) ; SDIS avant `typ()`,
qui le classe « Département » ; service régional complété (ARS, DRAJES, DRAC…) ; préfecture de région distinguée.
"""
import json, math, re, unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
FICHES = RACINE / "donnees" / "fiches-ministeres" / "methode" / "scripts"
D = RACINE / "donnees" / "assistant"


def _tranche(chemin, debut, fin, entete=""):
    s = Path(chemin).read_text(encoding="utf-8")
    if debut not in s or fin not in s:
        raise ImportError(f"{Path(chemin).name} : repère introuvable ({debut!r} ou {fin!r}) ; la règle importée a changé de forme")
    return entete + s[s.index(debut):s.index(fin)]


G = {}
exec(_tranche(FICHES / "32_local_national_interieur.py", "def na(", "\nDEP = ", "import re, unicodedata\n"), G)
exec(_tranche(FICHES / "36_qui_instruit_interieur.py", "INSTR = [", 'I = "Ministère'), G)
exec(_tranche(FICHES / "40_variete_departements_interieur.py", "REGION = re.compile", "\ncanon = "), G)
exec(_tranche(FICHES / "07_etablissements.py", "SEC = re.compile", "USAGES = ["), G)
exec(_tranche(RACINE / "donnees" / "collectivites" / "methode" / "par.py", "def typ(", "c['type_coll']", "import re\n"), G)
na, instr, REGION, SEC, SUP, typ = G["na"], G["instr"], G["REGION"], G["SEC"], G["SUP"], G["typ"]

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import departements as DEPMOD  # noqa: E402

# --- normalisation ---------------------------------------------------------------------------------------------------
def nrm(s):
    s = unicodedata.normalize("NFD", (s or "").replace("’", "'"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def cp(adresse):
    m = re.findall(r"(?<!\d)(\d{5})(?!\d)", adresse or "")
    return m[-1] if m else None


# Codes postaux dont les trois premiers chiffres ne sont pas le département (relecture de la PR B, 10 décembre 2026) :
# Saint-Barthélemy (97133 → 977) et Saint-Martin (97150 → 978) ont gardé les codes postaux de la Guadeloupe ; à l'inverse,
# les codes 977xx et 978xx sont des codes CEDEX de La Réunion (97702 et 97743 Saint-Denis, 97822 Le Port, 97866 Saint-Paul).
CP_COM = {"97133": "977", "97150": "978"}
CEDEX_REUNION = ("977", "978")


def dep_cp(c):
    """Département d'un code postal. Outre-mer sur trois chiffres : 971 à 976, et 975, 977, 978, 986, 987, 988 (les codes
    987xx et 988xx ne sont jamais « 98 », défaut trouvé en phase 1 : 64 fausses divergences)."""
    if not c: return None
    if c in CP_COM: return CP_COM[c]
    if c[:3] in CEDEX_REUNION: return "974"
    if c[:2] in ("97", "98"): return c[:3]
    if c.startswith("20"): return "2A" if int(c) < 20200 else "2B"
    return c[:2]


def dep_insee(insee):
    insee = (insee or "").strip().upper()
    if not insee: return None
    return insee[:3] if insee[:2] in ("97", "98") else insee[:2]


BOITES = {"metro": (41.2, 51.2, -5.3, 9.7), "971": (15.8, 16.6, -61.9, -60.9), "972": (14.3, 15, -61.3, -60.7), "973": (2, 6, -54.7, -51.5),
          "974": (-21.5, -20.8, 55.1, 55.9), "976": (-13.1, -12.5, 44.9, 45.4), "975": (46.7, 47.2, -56.5, -56.1), "977": (17.8, 18, -63, -62.7),
          "978": (17.9, 18.2, -63.2, -62.9), "986": (-14.5, -13, -178.3, -176), "987": (-28, -7.8, -154.8, -134.4), "988": (-23, -19.5, 163.5, 168.2)}


def dans_boite(dep, lat, lon):
    """Le point est dans le territoire du département : boîte de la métropole, de chaque DROM et COM."""
    b = BOITES.get(dep) or (BOITES["metro"] if len(dep) == 2 else None)
    return bool(b) and b[0] <= lat <= b[1] and b[2] <= lon <= b[3]


_COMMUNES = None


def dep_point(lat, lon, rayon=30000):
    """Département de la commune dont le centre est le plus proche (communes.json, API Géo), à moins de 30 km : pour un
    point dont l'adresse n'a pas de code postal (D4 : le lieu est le département du point ou du code postal)."""
    global _COMMUNES
    if _COMMUNES is None:
        c = json.loads((D / "communes.json").read_text(encoding="utf-8")); i = {k: c["champs"].index(k) for k in ("departement", "lat", "lon")}
        _COMMUNES = {}
        for v in c["communes"]:
            if v[i["lat"]] is not None: _COMMUNES.setdefault((round(v[i["lat"]] * 10), round(v[i["lon"]] * 10)), []).append((v[i["lat"]], v[i["lon"]], v[i["departement"]]))
    best = None
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for la, lo, d in _COMMUNES.get((round(lat * 10) + a, round(lon * 10) + b), ()):
                x = dist((lat, lon), (la, lo))
                if x < rayon and (best is None or x < best[0]): best = (x, d)
    return best[1] if best else None


def dist(a, b):
    """Distance en mètres (approximation plane, suffisante sous quelques kilomètres)."""
    return 6371000 * math.hypot(math.radians(b[0] - a[0]), math.radians(b[1] - a[1]) * math.cos(math.radians(a[0])))


TYPES_VOIE = set("rue avenue av bd boulevard place pl quai cours allee chemin route rte impasse faubourg fbg mail esplanade "
                 "square parvis cite rond point voie du de la des le les d l".split())
VOIE = re.compile(r"\b(\d{1,4})(?: (?:bis|ter|b))? ((?:rue|avenue|av|bd|boulevard|place|pl|quai|cours|allee|chemin|route|rte|"
                  r"impasse|faubourg|fbg|mail|esplanade|square|parvis|rond point|voie|promenade|cite)\b(?: [a-z]+){1,5})")


def adr_norm(adresse, dep):
    """(département, numéro, premier mot propre de la voie) : « 131, rue du faubourg-Bannier » et « 131 Faubourg Bannier »
    donnent la même clé."""
    if not dep: return None
    for m in VOIE.finditer(nrm(adresse)):
        mots = [w for w in m.group(2).split() if w not in TYPES_VOIE]
        if mots: return (dep, m.group(1), mots[0])
    return None


GESTION = re.compile(r"\btsa\b|centre de traitement|libre reponse")
CS = re.compile(r"\bcs ?\d")


def adresse_de_gestion(adresse, dep_index):
    """Adresse postale de gestion (cause C du rapport de phase 1) : TSA, centre de traitement, libre réponse, ou CS dans un
    autre département que celui de la démarche. Une CS dans le département (« 181 rue de Bourgogne, CS 80001 ») reste une
    adresse du service."""
    n = nrm(adresse)
    if GESTION.search(n): return True
    return bool(CS.search(n)) and dep_cp(cp(adresse)) not in (None, dep_index)


# --- type de guichet (types_guichets.json, lu comme ou_aller.js) -------------------------------------------------------
def _mots(s):
    return " " + " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFD", (s or "").replace("’", "'")).encode("ascii", "ignore").decode().lower())) + " "


_TG = [(g["libelle"], [_mots(i) for i in g["indices"]]) for g in json.loads((D / "types_guichets.json").read_text(encoding="utf-8"))["regles"]]


def guichet(o):
    n = _mots(o)
    for lib, ind in _TG:
        if any(i in n for i in ind): return lib
    return None


# --- famille de l'organisme --------------------------------------------------------------------------------------------
RE_RECT = re.compile(r"rectorat|acad[ée]mi|r[ée]gion acad[ée]mique|\bdrane\b|\bdrareic\b|\bdafpic?\b", re.I)  # (ajout)
RE_JUST = re.compile(r"tribunal|cour d.appel|\bspip\b|prud.?hom|\bpjj\b|juridiction|\bcdad\b|p[ée]nitentiaire|maison d.arr[êe]t", re.I)  # (ajout)
RE_REG_SUPPL = re.compile(r"\bars\b|agence r[ée]gionale de sant[ée]|\bdrajes\b|\bdrac\b|\bdrdfe\b|\bdrfip\b|direction r[ée]gionale|\bdirm\b|"
                          r"\bdirecte\b|\bdrieat?\b|\bdreal\b|\bdreets\b|\bdraaf\b|\bsgar\b|\bsrias\b|pr[ée]fecture de (la )?r[ée]gion|r[ée]gional", re.I)  # (ajout)
RE_PREF_REG = re.compile(r"\bsgar\b|\bsrias\b|pr[ée]fecture de (la )?r[ée]gion|pr[ée]fet de (la )?r[ée]gion", re.I)
DD_INSTR = "direction départementale ou régionale d'un autre ministère (DDT, DDETS, DREAL, DRIEAT...)"
AUTRE = "autre"


def famille(organisme, service_nom=""):
    """Famille d'un organisme. Ordre : 07 (établissement scolaire, supérieur), guichets (Caf, CPAM, MSA, Impôts, MDPH),
    justice et rectorat (ajouts), SDIS (ajout), collectivités (par.py), directions départementales ou régionales (36 et
    REGION de 40), préfecture ou préfecture de région, autres familles d'INSTR, sinon « autre »."""
    o = organisme or ""; t = o + " | " + (service_nom or "")
    if SEC.search(o) and not SUP.search(o): return "établissement scolaire"
    if SUP.search(o): return "enseignement supérieur"
    gu = guichet(o)
    if gu in ("Caf", "Assurance maladie", "MSA", "Impôts", "MDPH"): return gu
    if RE_JUST.search(o): return "justice"
    if RE_RECT.search(o) and not re.search(r"\bdsden\b|services d[ée]partementaux", o, re.I): return "rectorat ou académie"
    i = instr({"organisme": o, "service_nom": service_nom or ""})
    if re.search(r"incendie|\bsdis\b", o, re.I): return "collectivité : Syndicat / établissement local"
    if i == "sécurité civile et collectivités (SDIS...)" or gu in ("Mairie", "Conseil départemental", "Intercommunalité"):
        return "collectivité : " + typ(o)
    if i == DD_INSTR:
        regional = (REGION.search(na(t)) or RE_REG_SUPPL.search(o)) and not re.search(r"\bdd|d[ée]partement|\bud\b|d[ée]l[ée]gation d[ée]partementale", na(o))
        return "service régional de l'État" if regional else "direction départementale"
    if i == "préfecture ou sous-préfecture":
        return "préfecture (région)" if RE_PREF_REG.search(o) else "préfecture"
    if i and i != AUTRE: return i.split(" (")[0].split(",")[0]
    if REGION.search(na(o)) or RE_REG_SUPPL.search(o): return "service régional de l'État"
    return AUTRE


# Vocabulaire des bureaux et directions de préfecture, pour le seul nom du service (`service.nom`, signal de D2') : un nom
# comme « Direction de la légalité et de la citoyenneté » ou « Bureau des Migrations… » ne nomme pas son organisme.
# « Intégration » seul n'y est pas : les unités « accueil et intégration » des demandeurs d'asile sont souvent en DDETS.
# « Archives départementales » non plus : elles sont au Conseil départemental.
# « Bureau de… » seul n'y est pas non plus : « Bureau de la prévention des risques » ou « Bureau de l'éducation routière »
# sont des bureaux de DDT(M).
RE_NOM_PREF = re.compile(r"l[ée]galit[ée]|citoyennet[ée]|\bmigrations?\b|coordination des politiques publiques|collectivit[ée]s locales", re.I)


def famille_nom_service(nom):
    """Famille du nom du service : celle de famille(), sinon « préfecture » si le nom est celui d'un bureau ou d'une
    direction de préfecture (RE_NOM_PREF)."""
    f = famille(nom)
    if f in (AUTRE, "collectivité : Non classé") and RE_NOM_PREF.search(nom or "") and not re.search(r"archives", nom or "", re.I): return "préfecture"
    return f


# Familles de l'Annuaire de l'administration (pivot type_service_local) ; administration centrale exclue ailleurs.
PIV = {"prefecture": "préfecture", "sous_pref": "préfecture", "paris_ppp": "préfecture", "prefecture_region": "préfecture (région)",
       "sgar": "préfecture (région)", "ddt": "direction départementale", "ddpp": "direction départementale", "ddcspp": "direction départementale",
       "ddets": "direction départementale", "ddetspp": "direction départementale", "inspection_academique": "direction départementale",
       "ud_dreets": "direction départementale", "dd_fip": "Impôts", "ddfip": "Impôts", "drfip": "Impôts",
       "dreal": "service régional de l'État", "draf": "service régional de l'État", "dreets": "service régional de l'État",
       "drajes": "service régional de l'État", "ars": "service régional de l'État", "ars_antenne": "service régional de l'État",
       "drac": "service régional de l'État", "rectorat": "rectorat ou académie",
       "cg": "collectivité : Département", "mda": "collectivité : Département", "cr": "collectivité : Région / collectivité unique",
       "mairie": "collectivité : Commune", "epci": "collectivité : Intercommunalité", "caf": "Caf", "cpam": "Assurance maladie", "msa": "MSA",
       "tgi": "justice", "ti": "justice", "spip": "justice", "cour_appel": "justice", "prudhommes": "justice", "ta": "justice",
       "sdis": "collectivité : Syndicat / établissement local"}
# Groupes de familles : deux familles du même groupe ne se contredisent pas (une DDT et une DREAL sont de l'État déconcentré).
GROUPE = {"direction départementale": "État déconcentré", "service régional de l'État": "État déconcentré", "rectorat ou académie": "État déconcentré",
          "administration centrale de l'Intérieur": "État déconcentré", "opérateurs": "État déconcentré", "police": "État déconcentré",
          "préfecture": "préfecture", "préfecture (région)": "préfecture"}


def grp(f): return GROUPE.get(f, f)


# Établissement ou commune nommés : l'intitulé l'emporte sur le SIRET (Lycée Rémi Belleau sous le SIRET du rectorat).
NOMMES = {"établissement scolaire", "enseignement supérieur", "collectivité : Commune"}
# Familles qui n'ont qu'un service par département : seules à rattacher un intitulé sans lieu au service du département.
UNIQUE_DEP = {"préfecture", "direction départementale", "Caf", "Assurance maladie", "MSA", "collectivité : Département", "MDPH", "Impôts"}

# --- départements nommés, échelon, périmètre ---------------------------------------------------------------------------
_NOMDEP = re.compile(r"(?<![a-z-])(" + "|".join(sorted({re.escape(DEPMOD._n(v).strip()) for v in DEPMOD.DEPARTEMENTS.values()}, key=len, reverse=True)) + r")(?![a-z-])")
_AMBIGUS = set("nord var cher ain lot eure gers orne aube oise loire marne somme gard doubs vienne indre allier paris vendee loiret sarthe creuse "
               "manche landes jura meuse yonne tarn vosges savoie correze cantal lozere ariege herault rhone isere drome mayenne dordogne "
               "charente ardennes moselle aisne ardeche aude aveyron calvados finistere gironde".split())


def deps_nommes(texte):
    """Noms de départements cités. Un nom ambigu (« Loire », « Nord ») ne compte qu'après « préfecture(s) du… » ou
    « département(s) du… » : « Centre-Val de Loire » ne nomme pas la Loire."""
    n = DEPMOD._n(texte or "")
    trouves = set(_NOMDEP.findall(n))
    sur = {m for m in trouves if m not in _AMBIGUS}
    if re.search(r"pr[eé]fectures? (du|de la|des|de l)|departements? (du|de la|des|de l)", n): sur |= trouves
    return sur


def deps_du_nom(texte):
    """Départements nommés par un nom de service : deps_nommes, plus un nom ambigu précédé de « de la », « du », « des »,
    « de l' » ou « d' » (« Direction départementale des territoires de la Meuse »)."""
    n = re.sub(r"pays de la loire|iles du nord", " ", DEPMOD._n(texte or ""))
    return deps_nommes(texte) | {m.group(2) for m in re.finditer(r"(?<![a-z])(de la|du|des|de l|d) (" + _NOMDEP.pattern[len("(?<![a-z-])("):-len(")(?![a-z-])")] + r")(?![a-z-])", n)}


def code_dep_nomme(nom_norm):
    """Code du département d'un nom normalisé (« meuse » → « 55 »)."""
    for c, v in DEPMOD.DEPARTEMENTS.items():
        if DEPMOD._n(v).strip() == nom_norm: return c
    return None


# Nature juridique INSEE (catégorie juridique de niveau III) → échelon (D5'). 7179 et absence de nature : familles.
NJ_ECHELON = {"7172": "loc", "7171": "reg", "7385": "reg", "7113": "nat", "7120": "nat", "7331": "etab", "7383": "etab",
              "7210": "loc", "7220": "loc", "7230": "reg"}
FAM_REG = ("service régional de l'État", "rectorat ou académie", "préfecture (région)", "collectivité : Région / collectivité unique")
FAM_NAT = ("administration centrale de l'Intérieur", "opérateurs")
FAM_ETAB = ("établissement scolaire", "enseignement supérieur")


def echelon(fam, intitules, nj=None):
    """Échelon d'un service : multi (plus de la moitié de ses démarches ont un intitulé qui nomme au moins deux
    départements, ou « interdépartemental »), puis nature juridique,
    puis famille. Valeurs : loc, reg, multi, nat, etab, ind (indéterminé)."""
    multi = sum(1 for o in intitules if len(deps_nommes(o)) >= 2 or re.search(r"interd[ée]partement|bi-?d[ée]partement", o or "", re.I))
    if intitules and multi * 2 > len(intitules): return "multi"
    if nj in NJ_ECHELON: return NJ_ECHELON[nj]
    if fam in FAM_REG: return "reg"
    if fam in FAM_NAT: return "nat"
    if fam in FAM_ETAB: return "etab"
    if fam == AUTRE: return "ind"
    return "loc"


PM = ("departement", "region", "academie", "zone", "ressort", "commune", "intercommunalite", "etablissement", "national", "demarche", "indetermine")


def perimetre(titre, organisme, fam):
    """Périmètre géographique d'une démarche (D11') : ne remplace ni `dep` ni `po`. « demarche » : au moins deux
    départements nommés (liste de départements) ; « etablissement » : établissement scolaire ou supérieur (le Cnam
    tombait à tort dans « commune »)."""
    if len(deps_nommes(titre) | deps_nommes(organisme)) >= 2: return "demarche"
    if re.search(r"zone de d[ée]fense|\bsgami\b|\bemzd?\b|zonal", (organisme or "") + " " + (titre or ""), re.I): return "zone"
    if fam == "justice" or re.search(r"cour d.appel|ressort", organisme or "", re.I): return "ressort"
    titre_dep = DEPMOD._dans(titre or "", titre=True)[0]
    if fam == "rectorat ou académie" or (re.search(r"\bdrajes\b|acad[ée]mi|\binspe\b", organisme or "", re.I)
                                         and not re.search(r"dsden|services d[ée]partementaux", organisme or "", re.I)):
        return "departement" if titre_dep else "academie"
    if fam in ("service régional de l'État", "préfecture (région)", "collectivité : Région / collectivité unique"):
        return "departement" if titre_dep else "region"
    if fam in FAM_NAT: return "national"
    if fam in FAM_ETAB: return "etablissement"
    if fam == "collectivité : Commune": return "commune"
    if fam == "collectivité : Intercommunalité": return "intercommunalite"
    if fam == AUTRE: return "indetermine"
    return "departement"
