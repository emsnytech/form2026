#!/usr/bin/env python3
"""Contrôle du rattachement des codes AttributionMinisterielle du registre CERFA aux familles de ministeres.json (consigne
« Ministères, PR 1 », 17 décembre 2026). Chaque contrôle a son cas faux.

MR1  les 15 codes du registre (instantané du 16 décembre 2026, liste figée CODES) sont exactement ceux du registre chargé, et
     chacun est placé une fois et une seule : rattaché à une seule famille du groupe « ministere », ou en attente
     d'arbitrage ; aucun orphelin, aucune famille ne réclame un code déjà pris, aucune famille hors ministères n'en porte.
     Cas faux : un code dupliqué (réclamé par deux familles), un code manquant.
MR2  les rattachements donnés par Philippe le 17 décembre 2026 sont ceux de la table (RATTACHES), et les cinq codes à
     arbitrer sont en attente (EN_ATTENTE). Changer l'un ou l'autre est une décision de Philippe, pas une correction de test.
MR3  familles, libellés et groupes de ministeres.json inchangés par l'ajout (comparés à services_dn.json, qui en porte la
     copie, et au nombre de familles par groupe).
MR4  l'alerte : un code nouveau au registre, non rattaché, donne une ligne « ALERTE » qui nomme le code et son nombre de
     formulaires ; le script sort en code 0 (jamais de blocage), y compris sur un fichier illisible. Cas témoin : la table
     actuelle ne donne aucune alerte.
"""
import copy, json, subprocess, sys, tempfile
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
             "educationEnseignementSupRech": "education", "economieFinancesIndustrie": "economie", "jeunesseSportsVieAsso": "sports"}
EN_ATTENTE = {"santeSolidarites", "travailEmploiFormationPro", "ecologieDevDurable", "transportEquiptLogtTourismeMer", "immigration"}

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
rat = {c: f["code"] for f in MIN["familles"] for c in f.get("codes_registre_dila") or []}
att = {c for x in MIN.get("registre_dila", {}).get("en_attente", []) for c in x["codes"]}
opts = all(x.get("options") for x in MIN.get("registre_dila", {}).get("en_attente", []))
dit(rat == RATTACHES and att == EN_ATTENTE and opts, f"MR2 {len(RATTACHES)} rattachements de Philippe, {len(EN_ATTENTE)} codes en attente d'arbitrage, chacun avec ses options",
    f"rattachés {rat} ; en attente {sorted(att)}")

# MR3
copie = [[f["code"], f["libelle"], f["groupe"]] for f in MIN["familles"]]
grp = [f["groupe"] for f in MIN["familles"]]
champs = all(set(f) <= {"code", "libelle", "groupe", "libelles", "codes_registre_dila"} and f["libelles"] is not None for f in MIN["familles"])
dit(copie == SV.get("ministeres") and grp.count("ministere") == 15 and len(grp) == 20 and champs,
    "MR3 familles, libellés et groupes inchangés (copie de services_dn.json, 15 familles ministérielles sur 20)")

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
