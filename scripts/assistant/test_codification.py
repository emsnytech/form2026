#!/usr/bin/env python3
"""Tests de la codification des démarches nouvelles (consigne du 6 décembre 2026, phase 1).

    python3 scripts/assistant/test_codification.py
    python3 scripts/assistant/test_codification.py --script <codification_regles.py> --build-index <build_index.py>
                                                   --fichier <codification_nouvelles.json> --index <index.json>
                                                   (autres versions : cas faux de test_mutations.py)

K1 forme de donnees/assistant/codification_nouvelles.json : identifiants DN-<n> du catalogue, toutes en attente
   d'enrichissement (jamais une démarche enrichie) ; champs connus ; source « regle », « claude_code » ou « editeur » ; date
   AAAA-MM-JJ ; une valeur par champ ; rien de personnel (courriel, téléphone) dans les valeurs.
K2 règles (celles des scripts SQL de classification/, reprises telles quelles) sur des formulaires construits : comptes de
   champs et de pièces, informations et pièces récupérables par API, siège redondant avec le SIRET, SIRET et RNA (blocs
   répétables compris), numéro CERFA, fiche service-public liée, région du département.
K3 jamais d'écrasement : une nouvelle passe des règles ne touche ni un champ jugé (claude_code, editeur) ni sa date, retire une
   démarche devenue enrichie, et garde la date d'un champ qui ne change pas (idempotence).
K4 build_index.py lit le fichier en secours seulement : une démarche enrichie n'en reçoit rien, une démarche en attente reçoit
   la valeur codée.
K5 dans l'index publié, chaque démarche enrichie a la fiche service-public de son catalogue, et chaque démarche en attente
   codée celle du fichier.

Sortie : « OK » ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. En CI (controle-fiches.yml).
"""
import argparse, glob, importlib.util, json, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--script", default=str(Path(__file__).with_name("codification_regles.py")))
ap.add_argument("--build-index", default=str(Path(__file__).with_name("build_index.py")))
ap.add_argument("--fichier", default=str(D / "codification_nouvelles.json"))
ap.add_argument("--index", default=str(D / "index.json"))
A = ap.parse_args()
spec = importlib.util.spec_from_file_location("codif_teste", A.script)
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


CAT = {r["demarche"]: r for f in sorted(glob.glob(str(RACINE / "app_demarches_*.json"))) for r in json.load(open(f, encoding="utf-8"))}
F = json.loads(Path(A.fichier).read_text(encoding="utf-8"))

# K1 forme
CONNUS = set(R.CHAMPS_REGLE) | set(R.CHAMPS_JUGES)
PERSO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b0[1-9](?:[ .-]?\d{2}){4}\b")
mal = []
for i, e in F.items():
    if not re.fullmatch(r"DN-\d+", i): mal.append(f"{i} : identifiant"); continue
    r = CAT.get(int(i[3:]))
    if r is None: mal.append(f"{i} absente du catalogue")
    elif not r.get("enrichissement_en_attente"): mal.append(f"{i} est enrichie")
    for k, v in e.items():
        if k not in CONNUS: mal.append(f"{i} champ inconnu {k}")
        if not isinstance(v, dict) or set(v) != {"valeur", "source", "date"}: mal.append(f"{i}.{k} forme {v}"); continue
        if v["source"] not in R.SOURCES: mal.append(f"{i}.{k} source {v['source']}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v["date"])): mal.append(f"{i}.{k} date {v['date']}")
        if v["valeur"] is None or PERSO.search(str(v["valeur"])): mal.append(f"{i}.{k} valeur {str(v['valeur'])[:40]}")
verifie(f"K1 forme du fichier de codification ({len(F)} démarches) : catalogue, en attente seulement, champs, sources, dates", not mal, " ; ".join(mal[:5]))

# K2 règles sur des formulaires construits
def c(t, lib="", desc=None, enfants=None):
    d = {"__typename": f"{t}ChampDescriptor", "label": lib, "description": desc}
    if enfants is not None: d["champDescriptors"] = enfants
    return d
FORMS = {   # nom : (champs, valeurs attendues)
    "entreprise": ([c("HeaderSection", "Identité"), c("Siret", "SIRET"), c("Text", "Raison sociale"), c("Address", "Adresse du siège social"),
                    c("PieceJustificative", "Extrait Kbis de moins de 3 mois"), c("PieceJustificative", "Bilan du dernier exercice comptable"),
                    c("PieceJustificative", "Bilan pédagogique de la formation"), c("PieceJustificative", "Formulaire cerfa n° 12345*02"),
                    c("Explication", "Notice", "Voir le CERFA 15776")],
                   {"nb_champs": 9, "nb_pj": 4, "nb_infos_api_isable": 3, "nb_pj_api_isable": 2, "loc_siege_redondante": True,
                    "a_siret": 1, "a_rna": 0, "cerfa_numeros": "12345; 15776"}),
    "particulier": ([c("Civilite", "Civilité"), c("Text", "Nom"), c("PieceJustificative", "Attestation fiscale des parents"),
                     c("Address", "Adresse du siège social si différente")],
                    {"nb_champs": 4, "nb_pj": 1, "nb_infos_api_isable": 1, "nb_pj_api_isable": 0, "loc_siege_redondante": False,
                     "a_siret": 0, "a_rna": 0, "cerfa_numeros": None}),
    "RNA dans un bloc": ([c("Text", "Objet"), c("Repetition", "Membres", enfants=[c("Text", "Nom"), c("RNA", "Numéro RNA"),
                                                                                  c("Commune", "Commune")])],
                         {"nb_champs": 5, "nb_pj": 0, "nb_infos_api_isable": 2, "nb_pj_api_isable": 0, "loc_siege_redondante": False,
                          "a_siret": 0, "a_rna": 1, "cerfa_numeros": None}),
}
mal = []
for nom, (champs, att) in FORMS.items():
    v = R.regles_champs(list(R.aplatir(champs)))
    mal += [f"{nom}.{k} = {v.get(k)!r} au lieu de {x!r}" for k, x in att.items() if v.get(k) != x]
liens = {"ma-demarche": {"F123", "R45"}}
if R.fiches_dila("https://demarche.numerique.gouv.fr/commencer/ma-demarche", liens) != "F123; R45": mal.append("fiche service-public liée")
if R.fiches_dila("https://demarche.numerique.gouv.fr/commencer/ma-demarche-2", liens) is not None: mal.append("fiche liée sur un préfixe")
if (R.REGION_DE.get("2A"), R.REGION_DE.get("974"), R.REGION_DE.get("69")) != ("Corse", "La Réunion", "Auvergne-Rhône-Alpes"): mal.append("régions")
verifie("K2 règles des scripts SQL d'origine sur trois formulaires construits (comptes, API, siège, SIRET/RNA, CERFA, fiche, région)", not mal, " ; ".join(mal))

# K3 jamais d'écrasement, idempotence
r = lambda v, s="regle", d="2026-11-01": {"valeur": v, "source": s, "date": d}
ancien = {"DN-1": {"nb_champs": r(5), "a_siret": r(0), "categorie": r("particulier", "editeur")},
          "DN-2": {"categorie": r("entreprise", "claude_code"), "nb_pj": r(3)}, "DN-3": {"nb_pj": r(1)}}
calcule = {"DN-1": {"nb_champs": 5, "a_siret": 1, "categorie": "entreprise"}, "DN-2": {"nb_pj": 4}, "DN-3": {"nb_pj": 1}}
n = R.fusionner(ancien, calcule, {"DN-1", "DN-2"}, "2026-12-01")
mal = []
if n.get("DN-1", {}).get("categorie") != ancien["DN-1"]["categorie"]: mal.append("champ « editeur » remplacé")
if n.get("DN-2", {}).get("categorie") != ancien["DN-2"]["categorie"]: mal.append("champ « claude_code » remplacé")
if n.get("DN-1", {}).get("nb_champs") != r(5): mal.append("date d'un champ inchangé modifiée")
if n.get("DN-1", {}).get("a_siret") != r(1, d="2026-12-01"): mal.append("champ par règle non mis à jour")
if "DN-3" in n: mal.append("démarche devenue enrichie gardée")
if R.fusionner(n, calcule, {"DN-1", "DN-2"}, "2026-12-08") != n: mal.append("seconde passe différente (non idempotent)")
verifie("K3 jamais d'écrasement d'un champ jugé ; démarche enrichie retirée ; idempotent", not mal, " ; ".join(mal))

# K4 secours de build_index.py (la fonction est relue dans le script, comme le moteur dans test_moteur.js)
BI = Path(A.build_index).read_text(encoding="utf-8")
m = re.search(r"^def secours\(.*?(?=^\S)", BI, re.S | re.M)
env = {"CODIF": {7: {"categorie": "particulier", "fiches_dila": "F1"}}}
if m: exec(m.group(0), env)
ok = bool(m) and env["secours"]({"enrichissement_en_attente": True}, 7, "fiches_dila") == "F1" \
    and env["secours"]({"enrichissement_en_attente": False, "categorie": "entreprise"}, 7, "categorie") is None \
    and env["secours"]({}, 7, "categorie") is None
verifie("K4 build_index.py : le fichier n'est lu que pour une démarche en attente (une enrichie n'en reçoit rien)", ok,
        "secours() absente" if not m else "une démarche enrichie lit le fichier, ou une démarche en attente ne le lit pas")

# K5 index publié
IX = {x["id"]: x for x in json.load(open(A.index, encoding="utf-8")) if x["id"].startswith("DN-")}
fd = lambda s: [x.strip() for x in (s or "").split(";") if x.strip()]
mal = []
for i, x in IX.items():
    rc = CAT.get(int(i[3:]))
    if rc is None: continue
    att = fd(rc.get("fiches_dila")) if not rc.get("enrichissement_en_attente") else fd(rc.get("fiches_dila") or F.get(i, {}).get("fiches_dila", {}).get("valeur"))
    if x.get("fd", []) != att: mal.append(f"{i} fd {x.get('fd')} au lieu de {att}")
verifie("K5 index : fiche service-public du catalogue pour une démarche enrichie, du fichier pour une démarche en attente", not mal, " ; ".join(mal[:3]))

print("Codification : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
