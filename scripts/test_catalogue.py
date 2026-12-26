#!/usr/bin/env python3
"""Tests du catalogue des démarches (scripts/update_demarches_catalog.py) : règle de `a_siret` et `a_rna`.

    python3 scripts/test_catalogue.py                      le script du dépôt
    python3 scripts/test_catalogue.py --script <fichier>   une autre version (cas faux de test_mutations.py)

C1 règle de référence (celle des démarches enrichies) : `a_siret` = 1 si le formulaire a un champ de type Siret, `a_rna` = 1
   s'il a un champ RNA, champs des blocs répétables compris ; trois formulaires (avec SIRET, sans, avec RNA dans un bloc).
C2 le SIRET de l'organisme qui publie (`service.siret`) ne donne jamais `a_siret` = 1 à une démarche nouvelle.
C3 l'extraction jq des types (blocs répétables compris) donne les mêmes types que la lecture en Python.
C4 valeurs codifiées (codification_catalogue.py) : la fusion mensuelle avec l'export ne touche que état, dossiers et date
   d'une démarche connue ; une valeur codifiée et son marqueur `codification` restent tels quels, une démarche enrichie
   aussi ; le garde-fou `codifiees_intactes` voit une valeur codifiée effacée.
C5 `--corriger-siret-rna` ne recalcule pas un a_siret / a_rna codifié, et recalcule toujours celui d'une démarche en
   attente non codifiée.
C6 identite_champs.json (étape d'identité, champs reliés à une source) concorde avec le catalogue et les formulaires du
   dépôt ; toute démarche pour personne morale est « entreprise ». Cas faux : un champ relié, une adresse de siège ou un
   for_individual changé est vu ; les listes simples (pays, département…) et le potentiel n'entrent pas dans les champs reliés.

Sortie : « OK » ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. En CI (controle-fiches.yml).
"""
import argparse, base64, importlib.util, json, shutil, subprocess, sys, tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--script", default=str(RACINE / "scripts" / "update_demarches_catalog.py"))
A = ap.parse_args()
sys.path.insert(0, str(RACINE / "scripts"))   # retirer_contacts
spec = importlib.util.spec_from_file_location("catalogue_teste", A.script)
U = importlib.util.module_from_spec(spec); spec.loader.exec_module(U)
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


def descr(t, enfants=None):
    d = {"__typename": f"{t}ChampDescriptor", "label": t}
    if enfants is not None: d["champDescriptors"] = enfants
    return d


SVC = {"organisme": "Préfecture de test", "typeOrganisme": "service_deconcentre_de_l_etat", "siret": "11000000000000", "departement": "75"}
FORMULAIRES = {   # nom : (champs, (a_siret, a_rna) attendus)
    "avec SIRET": ([descr("HeaderSection"), descr("Siret"), descr("Text")], (1, 0)),
    "sans SIRET ni RNA": ([descr("Text"), descr("Email"), descr("PieceJustificative")], (0, 0)),
    "RNA dans un bloc répétable": ([descr("Text"), descr("Repetition", [descr("Text"), descr("RNA")])], (0, 1)),
}


def entree(champs, n=1):
    return {"id": "x", "state": "publiee", "dossiersCount": 12, "datePublication": "2026-11-02T10:00:00+01:00", "title": f"Démarche de test {n}",
            "demarcheURL": f"https://demarche.numerique.gouv.fr/commencer/test-{n}", "service": SVC, "revision": {"champDescriptors": champs}}


obtenu = {}
for i, (nom, (champs, _)) in enumerate(FORMULAIRES.items()):
    e = entree(champs, i); e["types"] = U.types_champs(champs)
    r = U.nouvelle_demarche(1000 + i, e); obtenu[nom] = (r["a_siret"], r["a_rna"])
mauvais = [f"{n} : {obtenu[n]} au lieu de {att}" for n, (_, att) in FORMULAIRES.items() if obtenu[n] != att]
verifie("C1 a_siret / a_rna : champ Siret / RNA du formulaire, blocs répétables compris (trois formulaires)", not mauvais, " ; ".join(mauvais))
sans = entree(FORMULAIRES["sans SIRET ni RNA"][0]); sans["types"] = U.types_champs(sans["revision"]["champDescriptors"])
r = U.nouvelle_demarche(2000, sans)
verifie("C2 le SIRET de l'organisme ne donne pas a_siret = 1 (formulaire sans champ SIRET)", r["a_siret"] == 0, f"a_siret = {r['a_siret']}")

if shutil.which("jq"):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "export.json"; p.write_text(json.dumps([entree(c, i) for i, (c, _) in enumerate(FORMULAIRES.values())]), encoding="utf-8")
        out = subprocess.run(["jq", "-c", ".[] | {types: (" + U.JQ_TYPES + ")}", str(p)], capture_output=True, text=True)
        jq = [json.loads(l)["types"] for l in out.stdout.splitlines()]
        py = [sorted(set(U.types_champs(c))) for c, _ in FORMULAIRES.values()]
        verifie("C3 l'extraction jq des types égale la lecture Python (blocs répétables compris)", jq == py, f"jq {jq} / python {py} {out.stderr[:200]}")
else:
    print("        C3 non lancé : jq absent")

# C4 fusion mensuelle et valeurs codifiées
import copy
ENR = {"demarche": 1, "titre": "Enrichie", "etat": "publiee", "nb_dossiers": 50, "date_publication": "2025-01-01 10:00:00",
       "categorie": "particulier", "a_siret": 0, "a_rna": 0, "ministere": "Ministère A", "niveau_brut_v7": "simple", "gain_admin_central_v7": 12.5}
COD = {"demarche": 2, "titre": "Codifiée", "etat": "publiee", "nb_dossiers": 5, "date_publication": "2026-11-01 10:00:00",
       "enrichissement_en_attente": True, "categorie": "association", "a_siret": 0, "a_rna": 1, "ministere": "Ministère B",
       "region": "Bretagne", "nb_champs": 14, "niveau_brut_v7": None, "gain_admin_central_v7": None,
       "codification": {"categorie": "claude_code", "a_siret": "regle", "a_rna": "regle", "ministere": "regle M1", "region": "regle", "nb_champs": "regle"}}
NUE = {"demarche": 3, "titre": "Nouvelle", "etat": "publiee", "nb_dossiers": 1, "date_publication": "2026-11-20 10:00:00",
       "enrichissement_en_attente": True, "categorie": None, "a_siret": 0, "a_rna": 0}
cat = [copy.deepcopy(x) for x in (ENR, COD, NUE)]
fresh = {1: {"state": "close", "dossiersCount": 60, "datePublication": "2025-01-01T10:00:00+01:00"},
         2: {"state": "publiee", "dossiersCount": 9, "datePublication": "2026-11-01T10:00:00+01:00"}}
avant = U.valeurs_codifiees(cat)
kept, n_maj, n_ret = U.fusionner_export(cat, fresh)
k = {x["demarche"]: x for x in kept}
mal = []
if (n_maj, n_ret, sorted(k)) != (2, 1, [1, 2]): mal.append(f"gardées {sorted(k)}, {n_maj} mises à jour, {n_ret} retirée(s)")
TROIS = {"etat", "nb_dossiers", "date_publication"}
for ref in (ENR, COD):
    x = k.get(ref["demarche"], {})
    autres = [c for c in set(ref) | set(x) if c not in TROIS and x.get(c) != ref.get(c)]
    if autres: mal.append(f"{ref['titre']} : {autres} changé(s)")
if k.get(2, {}).get("nb_dossiers") != 9 or k.get(1, {}).get("etat") != "close": mal.append("état / dossiers non mis à jour")
if U.codifiees_intactes(avant, kept): mal.append("garde-fou déclenché sur une fusion correcte")
faux = copy.deepcopy(kept); [x.update({"categorie": None}) for x in faux if x["demarche"] == 2]
if U.codifiees_intactes(avant, faux) != [2]: mal.append("garde-fou aveugle à une catégorie codifiée effacée")
faux = copy.deepcopy(kept); [x.pop("codification", None) for x in faux if x["demarche"] == 2]
if U.codifiees_intactes(avant, faux) != [2]: mal.append("garde-fou aveugle à un marqueur retiré")
if U.codifiees_intactes(avant, U.masquer_donnees(copy.deepcopy(kept))): mal.append("masquer_donnees change une valeur codifiée")
verifie("C4 fusion mensuelle : état, dossiers, date seulement ; valeurs codifiées, marqueur et démarche enrichie intacts ; garde-fou", not mal, " ; ".join(mal))

# C5 --corriger-siret-rna saute un champ codifié
with tempfile.TemporaryDirectory() as tmp:
    U.SITE, U.APP_FILE, U.LOG_FILE = tmp, str(Path(tmp) / "absente.json"), str(Path(tmp) / "journal.log")
    parts = [[copy.deepcopy(ENR)], [copy.deepcopy(COD)], [copy.deepcopy(NUE)], []]
    for i, p in enumerate(parts): (Path(tmp) / f"app_demarches_{i}.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
    ch = Path(tmp) / "champs.jsonl"   # les trois formulaires ont un champ Siret
    ch.write_text("".join(json.dumps([n, [["Siret", "SIRET"], ["Text", "Nom"]]]) + "\n" for n in (1, 2, 3)), encoding="utf-8")
    import contextlib, io as _io
    with contextlib.redirect_stdout(_io.StringIO()): code = U.corriger_siret_rna(str(ch))
    lu = {x["demarche"]: x for i in range(4) for x in json.loads((Path(tmp) / f"app_demarches_{i}.json").read_text(encoding="utf-8"))}
    mal = []
    if code != 0: mal.append(f"code {code}")
    if lu[2]["a_siret"] != 0 or lu[2]["codification"] != COD["codification"]: mal.append(f"a_siret codifié recalculé ({lu[2]['a_siret']})")
    if lu[3]["a_siret"] != 1: mal.append("a_siret d'une démarche non codifiée non recalculé")
    if lu[1] != ENR: mal.append("démarche enrichie modifiée")
verifie("C5 --corriger-siret-rna : a_siret / a_rna codifié jamais recalculé, non codifié recalculé, enrichie intacte", not mal, " ; ".join(mal))

# C6 étape d'identité et champs reliés
sys.path.insert(0, str(RACINE / "scripts" / "assistant"))
import codification_regles as CR, identite_champs as IC
cat, F, D = CR.catalogue(RACINE), IC.formulaires_du_depot(RACINE), json.loads(IC.SORTIE.read_text(encoding="utf-8"))
e = IC.ecarts(cat, D, F)
verifie(f"C6 identite_champs.json concorde avec le catalogue ({len(cat)} démarches) et les formulaires du dépôt", not e, " ; ".join(e))
mal, k = [], next(iter(D["relies"]))
for nom, changer in (("champ relié retiré", lambda x: x["relies"].pop(k)), ("siège retiré", lambda x: x["siege"].pop(0)),
                     ("for_individual contredit", lambda x: x["for_individual"].update({str(cat[0]["demarche"]): False}))):
    faux = copy.deepcopy(D); changer(faux)
    if not IC.ecarts(cat, faux, F): mal.append(nom + " non vu")
if CR.champs_relies(["Pays", "Region", "Departement", "Epci", "Text", "Siret", "Address", "Address"]) != {"Siret": 1, "Address": 2}: mal.append("types reliés")
S = [("Address", "Adresse du siège social")]
if not CR.siege_redemande(S, False) or CR.siege_redemande(S, True) or CR.siege_redemande(S, None) or not CR.siege_redemande(S + [("Siret", "SIRET")], True) \
        or CR.siege_redemande([("Address", "Adresse, si différente du siège social")], False) or CR.siege_redemande([("Text", "Siège social")], False): mal.append("règle du siège")
verifie("C6 cas faux : chaque écart est vu ; listes simples hors des champs reliés ; règle du siège", not mal, " ; ".join(mal))

# C7 gains de la copie de travail : la mise à jour mensuelle s'arrête, sans rien écrire, si d'anciens montants y reviennent
pub = [x for i in range(4) for x in json.loads((RACINE / f"app_demarches_{i}.json").read_text(encoding="utf-8"))]
mal = [] if not U.gains_perimes(pub) else ["catalogue publié refusé"]
j = next(i for i, x in enumerate(pub) if x.get("gain_usagers_realise_30"))
for nom, v in (("ancien montant", pub[j]["gain_usagers_realise_30"] + 1), ("gain absent", None)):
    if not U.gains_perimes(pub[:j] + [dict(pub[j], gain_usagers_realise_30=v)] + pub[j + 1:]): mal.append(nom + " non vu")
with tempfile.TemporaryDirectory() as tmp:
    import gzip
    copie = Path(tmp) / "copie.json"; copie.write_text(json.dumps([dict(pub[j], gain_usagers_realise_30=1)]), encoding="utf-8"); avant = copie.read_bytes()
    garde = (U.APP_FILE, U.LOG_FILE, U.fetch_fresh_export, sys.argv)
    U.APP_FILE, U.LOG_FILE, sys.argv = str(copie), str(Path(tmp) / "journal.log"), ["x", "--dry-run"]
    export = [{"id": base64.b64encode(f"Procedure-{pub[j]['demarche']}".encode()).decode(), "state": "publiee", "dossiersCount": 20,
               "datePublication": "2026-01-01", "title": "t", "demarcheURL": "", "service": {}, "revision": {"champDescriptors": []}}]
    U.fetch_fresh_export = lambda p: Path(p).write_bytes(gzip.compress(json.dumps(export).encode()))
    code = U.main(); journal = Path(tmp, "journal.log").read_text(encoding="utf-8") if Path(tmp, "journal.log").exists() else ""
    U.APP_FILE, U.LOG_FILE, U.fetch_fresh_export, sys.argv = garde
    if code != 1 or "gain(s) différents du CSV publié" not in journal or copie.read_bytes() != avant: mal.append(f"mise à jour non arrêtée (code {code}) : {journal[-200:]}")
verifie("C7 copie de travail : anciens gains ou gains absents vus, mise à jour mensuelle arrêtée sans écriture ; catalogue publié accepté", not mal, " ; ".join(mal))

print("Catalogue : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
