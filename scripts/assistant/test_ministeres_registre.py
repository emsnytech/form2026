#!/usr/bin/env python3
"""Contrôle du rattachement des codes AttributionMinisterielle du registre CERFA aux familles de ministeres.json (consigne
« Ministères, PR 1 », 17 décembre 2026). Chaque contrôle a son cas faux.

MR1  les 15 codes du registre (instantané du 16 décembre 2026, liste figée CODES) sont exactement ceux du registre chargé, et
     chacun est placé une fois et une seule : rattaché à une seule famille du groupe « ministere », ou en attente
     d'arbitrage ; aucun orphelin, aucune famille ne réclame un code déjà pris, aucune famille hors ministères n'en porte.
     Cas faux : un code dupliqué (réclamé par deux familles), un code manquant.
MR2  les rattachements sont ceux de la table (RATTACHES) : dix donnés par Philippe le 17 décembre 2026 (#170), cinq tranchés
     par l'éditeur le même jour (famille « transports ») ; « en_attente » est vide (EN_ATTENTE). Changer l'un ou l'autre est
     une décision de Philippe, pas une correction de test. Cas faux : un code retiré de la table, un code rattaché à une
     famille hors ministères.
MR3  familles, libellés et groupes de ministeres.json égaux à la copie de services_dn.json ; 16 familles ministérielles sur
     21 (décision du 17 décembre 2026 : 21e famille « transports ») ; champs d'une famille limités à code, libellé, groupe,
     libellés, codes du registre et note éditoriale.
MR5  famille « transports » (décision de l'éditeur du 17 décembre 2026) : « Ministère des Transports » et « Ministère de la
     Mer » sont dans « transports » et dans aucune autre famille ; les trois intitulés de la transition écologique (le
     composite qui contient « Mer » compris) restent dans « transition_ecologique » ; la famille est placée entre
     « Transition écologique » et « Travail, Santé et Solidarités », dans l'ordre alphabétique des familles ministérielles ;
     sa note dit l'écart de nomenclature avec le code DILA. Cas faux : un libellé laissé dans « transition_ecologique »
     alors qu'il appartient à « transports », le même libellé dans les deux familles, le composite déplacé.
MR4  l'alerte : un code nouveau au registre, non rattaché, donne une ligne « ALERTE » qui nomme le code et son nombre de
     formulaires ; le script sort en code 0 (jamais de blocage), y compris sur un fichier illisible. Cas témoin : la table
     actuelle ne donne aucune alerte.
"""
import copy, json, subprocess, sys, tempfile, unicodedata
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
D = RACINE / "donnees" / "assistant"
sys.path.insert(0, str(ICI))
import ministeres_registre as MR  # noqa: E402

CODES = ["affairesEtrangeres", "agricultureEtPeche", "cultureEtCom", "defense", "ecologieDevDurable", "economieFinancesIndustrie",
         "educationEnseignementSupRech", "fonctionPublique", "immigration", "interieur", "jeunesseSportsVieAsso", "justice",
         "santeSolidarites", "transportEquiptLogtTourismeMer", "travailEmploiFormationPro"]
RATTACHES = {"agricultureEtPeche": "agriculture", "justice": "justice", "interieur": "interieur", "cultureEtCom": "culture",
             "defense": "armees", "fonctionPublique": "fonction_publique", "affairesEtrangeres": "europe",
             "educationEnseignementSupRech": "education", "economieFinancesIndustrie": "economie", "jeunesseSportsVieAsso": "sports",
             # décision de l'éditeur du 17 décembre 2026 (famille « transports ») : les cinq codes laissés en attente par la #170
             "transportEquiptLogtTourismeMer": "transports", "santeSolidarites": "travail_sante", "travailEmploiFormationPro": "travail_sante",
             "immigration": "interieur", "ecologieDevDurable": "transition_ecologique"}
EN_ATTENTE = set()
TRANSPORTS = ["Ministère des Transports", "Ministère de la Mer"]
ECOLOGIE = ["Ministère de la Transition écologique", "Ministère de la Transition écologique, de la Biodiversité, de la Forêt, de la Mer et de la Pêche",
            "Ministère de la Transition énergétique"]

REG = json.loads((D / "cerfa_registre.json").read_text(encoding="utf-8"))
MIN = json.loads((D / "ministeres.json").read_text(encoding="utf-8"))
SV = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
echecs = []


def dit(ok, quoi, detail=""):
    print(("ok    " if ok else "ÉCHEC ") + quoi + ("" if ok or not detail else f" — {detail}"))
    if not ok: echecs.append(quoi)


def famille(m, code):
    return next(f for f in m["familles"] if f["code"] == code)


# MR1
codes_reg = sorted(MR.formulaires(REG))
e = MR.ecarts(MIN, CODES)
dup = copy.deepcopy(MIN); famille(dup, "economie")["codes_registre_dila"].append("justice")
man = copy.deepcopy(MIN); famille(man, "culture")["codes_registre_dila"] = []
hors = copy.deepcopy(MIN); next(f for f in hors["familles"] if f["groupe"] != "ministere")["codes_registre_dila"] = ["immigration"]
e_dup, e_man, e_hors = MR.ecarts(dup, CODES), MR.ecarts(man, CODES), MR.ecarts(hors, CODES)
dit(codes_reg == CODES and not e and any("justice réclamé par" in x for x in e_dup) and any("cultureEtCom orphelin" in x for x in e_man)
    and any("porte des codes" in x for x in e_hors),
    f"MR1 {len(CODES)} codes du registre, chacun placé une fois et une seule ; cas faux vus : code dupliqué ({e_dup}), code manquant ({e_man}), famille hors ministères",
    f"registre {codes_reg} ; écarts {e} ; dup {e_dup} ; manquant {e_man} ; hors {e_hors}")

# MR2
def mr2(m):
    rat = {c: f["code"] for f in m["familles"] if f.get("groupe") == "ministere" for c in f.get("codes_registre_dila") or []}
    hors = [c for f in m["familles"] if f.get("groupe") != "ministere" for c in f.get("codes_registre_dila") or []]
    att = {c for x in m.get("registre_dila", {}).get("en_attente", []) for c in x["codes"]}
    opts = all(x.get("options") for x in m.get("registre_dila", {}).get("en_attente", []))
    return rat == RATTACHES and att == EN_ATTENTE and opts and not hors
retire = copy.deepcopy(MIN); famille(retire, "interieur")["codes_registre_dila"] = ["interieur"]
hors2 = copy.deepcopy(MIN); famille(hors2, "travail_sante")["codes_registre_dila"] = ["santeSolidarites"]
famille(hors2, "collectivite")["codes_registre_dila"] = ["travailEmploiFormationPro"]
e_ret, e_hors2 = MR.ecarts(retire, CODES), MR.ecarts(hors2, CODES)
dit(mr2(MIN) and not mr2(retire) and not mr2(hors2) and e_ret and e_hors2,
    f"MR2 {len(RATTACHES)} rattachements (10 de Philippe, 5 de l'éditeur le 17 décembre 2026), en attente vide ; cas faux vus par MR2 et MR1 : code retiré ({e_ret}), code rattaché hors ministères ({e_hors2})",
    f"rattachés {[(c, f['code']) for f in MIN['familles'] for c in f.get('codes_registre_dila') or []]}")

# MR3
copie = [[f["code"], f["libelle"], f["groupe"]] for f in MIN["familles"]]
grp = [f["groupe"] for f in MIN["familles"]]
champs = all(set(f) <= {"code", "libelle", "groupe", "libelles", "codes_registre_dila", "note"} and f["libelles"] is not None for f in MIN["familles"])
dit(copie == SV.get("ministeres") and grp.count("ministere") == 16 and len(grp) == 21 and champs,
    "MR3 familles, libellés et groupes égaux à la copie de services_dn.json, 16 familles ministérielles sur 21")


# MR5
def mr5(m):
    """Défauts de la famille « transports » (liste vide : conforme)."""
    d, fam = [], {f["code"]: f for f in m["familles"]}
    if "transports" not in fam: return ["famille transports absente"]
    for l in TRANSPORTS:
        ou = [f["code"] for f in m["familles"] if l in f.get("libelles", [])]
        if ou != ["transports"]: d.append(f"« {l} » dans {ou}")
    for l in ECOLOGIE:
        ou = [f["code"] for f in m["familles"] if l in f.get("libelles", [])]
        if ou != ["transition_ecologique"]: d.append(f"« {l} » dans {ou}")
    mins = [f for f in m["familles"] if f["groupe"] == "ministere"]; codes = [f["code"] for f in mins]
    i = codes.index("transports")
    if not (0 < i < len(codes) - 1 and codes[i - 1] == "transition_ecologique" and codes[i + 1] == "travail_sante"): d.append(f"position : {codes}")
    cle = lambda f: unicodedata.normalize("NFD", f["libelle"]).encode("ascii", "ignore").decode().casefold()   # « Économie » avec les E
    if [f["code"] for f in sorted(mins, key=cle)] != codes: d.append("familles ministérielles hors de l'ordre alphabétique des libellés")
    if "transportEquiptLogtTourismeMer" not in (fam["transports"].get("note") or ""): d.append("note sans l'écart de nomenclature")
    return d
laisse = copy.deepcopy(MIN); famille(laisse, "transports")["libelles"].remove("Ministère de la Mer"); famille(laisse, "transition_ecologique")["libelles"].append("Ministère de la Mer")
double = copy.deepcopy(MIN); famille(double, "transition_ecologique")["libelles"].append("Ministère des Transports")
composite = copy.deepcopy(MIN); famille(composite, "transition_ecologique")["libelles"].remove(ECOLOGIE[1]); famille(composite, "transports")["libelles"].append(ECOLOGIE[1])
f_l, f_d, f_c = mr5(laisse), mr5(double), mr5(composite)
dit(not mr5(MIN) and f_l and f_d and f_c,
    f"MR5 famille « transports » : Transports et Mer réunis, intitulés de l'écologie (composite compris) gardés, position et ordre, note ; cas faux vus : libellé laissé dans transition_ecologique ({f_l}), libellé dans les deux familles ({f_d}), composite déplacé ({f_c})",
    f"{mr5(MIN)}")

# MR4
with tempfile.TemporaryDirectory() as t:
    t = Path(t); neuf = copy.deepcopy(REG)
    neuf["versions"] += [{"code": "99999", "AttributionMinisterielle": ["mersEtOceans"]}, {"code": "99998", "AttributionMinisterielle": ["mersEtOceans"]}]
    (t / "r.json").write_text(json.dumps(neuf)); (t / "m.json").write_text(json.dumps(MIN)); (t / "x.json").write_text("{")
    run = lambda r: subprocess.run([sys.executable, str(ICI / "ministeres_registre.py"), "--registre", str(t / r), "--ministeres", str(t / "m.json")],
                                   capture_output=True, text=True)
    a, b, c = run("r.json"), subprocess.run([sys.executable, str(ICI / "ministeres_registre.py")], capture_output=True, text=True), run("x.json")
vu = [l for l in a.stdout.splitlines() if l.startswith("ALERTE")] and any("mersEtOceans" in l and "2 formulaire" in l for l in a.stdout.splitlines())
dit(a.returncode == 0 and vu and b.returncode == 0 and "ALERTE" not in b.stdout and c.returncode == 0 and c.stdout.startswith("ALERTE"),
    "MR4 code nouveau au registre → ALERTE nommant le code et ses formulaires, code 0 ; fichier illisible → ALERTE, code 0 ; table actuelle sans alerte",
    f"nouveau : {a.returncode} {a.stdout!r} ; actuel : {b.returncode} {b.stdout!r} ; illisible : {c.returncode} {c.stdout!r}")

print("tous les tests passent" if not echecs else f"{len(echecs)} échec(s)")
sys.exit(1 if echecs else 0)
