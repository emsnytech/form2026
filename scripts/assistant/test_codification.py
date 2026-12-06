#!/usr/bin/env python3
"""Tests de la codification des démarches nouvelles (consigne du 6 décembre 2026, phase 1).

    python3 scripts/assistant/test_codification.py
    python3 scripts/assistant/test_codification.py --script <codification_regles.py> --build-index <build_index.py>
                                                   --fichier <codification_nouvelles.json> --index <index.json>
                                                   (autres versions : cas faux de test_mutations.py)

K1 forme de donnees/assistant/codification_nouvelles.json : identifiants DN-<n> du catalogue, toutes en attente
   d'enrichissement (jamais une démarche enrichie) ; champs connus ; source « regle », « claude_code » ou « editeur » ; date
   AAAA-MM-JJ ; une valeur par champ ; trace `regle` seulement sur le public (P…) et sur le ministère estimé (M1) ; rien de
   personnel (courriel, téléphone) dans les valeurs.
K2 règles (celles des scripts SQL de classification/, reprises telles quelles) sur des formulaires construits : comptes de
   champs et de pièces, informations et pièces récupérables par API, siège redondant avec le SIRET, SIRET et RNA (blocs
   répétables compris), numéro CERFA, fiche service-public liée, région du département.
K3 jamais d'écrasement : une nouvelle passe des règles ne touche ni un champ jugé (claude_code, editeur) ni sa date, retire une
   démarche devenue enrichie, et garde la date d'un champ qui ne change pas (idempotence).
K4 build_index.py lit le fichier en secours seulement : une démarche enrichie n'en reçoit rien, une démarche en attente reçoit
   la valeur codée.
K5 dans l'index publié, chaque démarche enrichie a la fiche service-public de son catalogue, et chaque démarche en attente
   codée celle du fichier.
K6 garde-fous des règles du public : une règle sous 95 % (stock ou échantillon de 500) ou sous son support est refusée,
   une règle qui produirait agent_public est refusée, aucune règle ne s'applique à une démarche enrichie, deux règles en
   désaccord laissent la démarche au jugement.
K7 donnees/assistant/codification_regles_public.json : chaque règle tient les garde-fous et se lit (condition, catégorie,
   précision, support) ; chaque public codé par règle cite une règle du fichier.
K8 démarches de qualification (éditeur, 6 décembre 2026) : build_index.py écarte un titre qui commence par « [Qualif …] »
   (marqueur entre crochets suivi d'autres mots) quel que soit son nombre de dossiers, garde « Qualification … » hors
   crochets ; l'index publié n'en contient aucune.
K9 catalogue (partie A, codification_catalogue.py) : chaque champ codé du fichier est dans app_demarches_*.json, même
   valeur, avec son marqueur `codification` (source, « regle M1 » pour le ministère estimé) ; aucune démarche enrichie
   n'a de marqueur ; aucune démarche en attente sans marqueur.
K10 totaux inchangés : aucune démarche en attente n'a de niveau, de typologie, de durée ni de gain ; le mix du compteur
   (compteur-roi.html) est celui des démarches enrichies du catalogue.
K11 codification_catalogue.py : une seconde passe ne change rien (idempotence) ; une démarche enrichie dans le fichier
   fait abandonner sans rien modifier ; une valeur codée remplace la valeur en attente et pose son marqueur.
K13 règles E1 et M1, sur un catalogue construit : essentielle si l'Observatoire cite la démarche ; ministère estimé
   seulement pour une démarche en attente dont l'organisme a au moins 3 démarches enrichies, toutes du même ministère
   (jamais pour une démarche enrichie, jamais sous 3, jamais si l'organisme a deux ministères).
K12 explorateur : il connaît « personne_morale » (catégorie, ordre, couleur des trois thèmes) et repère les valeurs
   codifiées (marqueur, ministère estimé « regle M1 », démarche en attente).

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
ap.add_argument("--regles", default=str(D / "codification_regles_public.json"))
ap.add_argument("--form", default=str(RACINE), help="dossier des app_demarches_*.json")
ap.add_argument("--catalogue-script", default=str(Path(__file__).with_name("codification_catalogue.py")))
ap.add_argument("--explorer", default=str(RACINE / "explorer.html"))
ap.add_argument("--compteur", default=str(RACINE / "compteur-roi.html"))
A = ap.parse_args()
spec = importlib.util.spec_from_file_location("codif_teste", A.script)
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


CAT = {r["demarche"]: r for f in sorted(glob.glob(str(Path(A.form) / "app_demarches_*.json"))) for r in json.load(open(f, encoding="utf-8"))}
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
        if not isinstance(v, dict) or not ({"valeur", "source", "date"} <= set(v) <= {"valeur", "source", "date", "regle"}) \
                or ("regle" in v and (k not in ("categorie", "ministere") or v["source"] != "regle")) \
                or (k == "ministere" and v["source"] == "regle" and v.get("regle") != "M1"): mal.append(f"{i}.{k} forme {v}"); continue
        # public : une règle ne donne jamais agent_public (seul un jugement ou l'éditeur le peut : la démarche sort du répertoire)
        if k == "categorie" and v["valeur"] not in (R.PUBLIC_PERMIS if v["source"] == "regle" else R.PUBLIC_PERMIS | {"agent_public"}):
            mal.append(f"{i}.categorie valeur {v['valeur']} ({v['source']})")
        if v["source"] not in R.SOURCES: mal.append(f"{i}.{k} source {v['source']}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v["date"])): mal.append(f"{i}.{k} date {v['date']}")
        if v["valeur"] is None or PERSO.search(str(v["valeur"])): mal.append(f"{i}.{k} valeur {str(v['valeur'])[:40]}")
verifie(f"K1 forme du fichier de codification ({len(F)} démarches) : catalogue, en attente seulement, champs, sources, dates, valeurs du public", not mal, " ; ".join(mal[:5]))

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

# K6 garde-fous des règles du public (consigne du 6 décembre 2026, PR 2), sur des règles construites
GF = {"precision_stricte_min": 0.95}
bonne = {"id": "X1", "si": [["type_organisme", "etablissement_enseignement"]], "categorie": "particulier", "support": 100,
         "precision_stricte": 0.97, "support_echantillon": 20, "precision_stricte_echantillon": 1.0}
d_ens = {"a_siret": 0, "a_rna": 0, "for_individual": True, "type_organisme": "etablissement_enseignement", "types": {"Civilite"}}
mal = []
if not R.regle_admise(bonne, GF): mal.append("règle valide refusée")
if R.regle_admise(dict(bonne, precision_stricte=0.94), GF): mal.append("règle sous 95 % sur le stock admise")
if R.regle_admise(dict(bonne, precision_stricte_echantillon=0.90), GF): mal.append("règle sous 95 % sur l'échantillon admise")
if R.regle_admise(dict(bonne, support=12), GF): mal.append("règle à moins de 30 démarches admise")
if R.regle_admise(dict(bonne, categorie="agent_public"), GF): mal.append("règle produisant agent_public admise")
if R.public_par_regle({"enrichissement_en_attente": True}, d_ens, [bonne]) != {"valeur": "particulier", "regle": "X1"}: mal.append("règle valide non appliquée")
if R.public_par_regle({"categorie": "entreprise"}, d_ens, [bonne]) is not None: mal.append("règle appliquée à une démarche enrichie")
if R.public_par_regle({"enrichissement_en_attente": True}, d_ens, [bonne, dict(bonne, id="X2", categorie="entreprise")]) is not None: mal.append("règles en désaccord appliquées")
verifie("K6 garde-fous des règles du public : sous 95 % ou sous le support refusée, agent_public refusé, jamais sur une enrichie, désaccord laissé au jugement", not mal, " ; ".join(mal))

# K7 fichier des règles publié et traces
RP_ = json.loads(Path(A.regles).read_text(encoding="utf-8")) if Path(A.regles).exists() else {}
toutes = RP_.get("niveau_1", []) + [r for r in RP_.get("niveau_0", []) if r.get("appliquee")]
ids = {r.get("id") or r.get("regle") for r in toutes}
mal = [f"{r.get('id')} ne tient pas les garde-fous" for r in toutes if not R.regle_admise(r, RP_.get("garde_fous", {}))]
mal += [f"{r.get('id')} sans condition lisible" for r in toutes if not r.get("si") or any(len(x) != 2 for x in r["si"])]
for i, e in F.items():
    c = e.get("categorie")
    if c and c["source"] == "regle" and not set(x.strip() for x in c.get("regle", "").split(",")) <= ids: mal.append(f"{i} : règle {c.get('regle')} absente du fichier des règles")
verifie(f"K7 codification_regles_public.json : chaque règle tient les garde-fous et se lit ; chaque public codé par règle cite une règle du fichier ({len(toutes)} règles)", not mal, " ; ".join(mal[:5]))

# K8 démarches de qualification : la règle est relue dans build_index.py, l'index publié est vérifié
m = re.search(r"^QUALIF_CROCHETS=.*$", BI, re.M)
env = {"re": re}
if m: exec(m.group(0), env)
Q = env.get("QUALIF_CROCHETS")
ecartes = ["[Qualif sept 2026] Demande d'identifiant RNF", "[QUALIF NOV 2026] Modification d'un fonds de dotation (national)",
           "[ Qualif sept 2026] Création d'une fondation d'entreprise (national)", "[Qualif MEP collision] Création d'une fondation d'entreprise (national)",
           "(Qualification 2026) Création d'un fonds de dotation"]
gardes = ["Qualification professionnelle des artisans", "Demande de qualification [Qualif sept 2026]", "Avis de vacance 2024-49 I - Chef d'agrès"]
mal = ["QUALIF_CROCHETS absente de build_index.py"] if not Q else []
if Q:
    mal += [f"« {t} » gardé" for t in ecartes if not Q.match(t)] + [f"« {t} » écarté" for t in gardes if Q.match(t)]
    if not re.search(r"^\s*if QUALIF_CROCHETS\.match\(titre or ''\):[^\n]*continue", BI, re.M): mal.append("QUALIF_CROCHETS non appliquée (ou sous condition)")
    mal += [f"{x['id']} dans l'index : {x['t'][:60]}" for x in IX.values() if Q.match(x.get("t") or "")]
verifie("K8 démarches de qualification : « [Qualif …] » écarté quel que soit le nombre de dossiers, aucune dans l'index", not mal, " ; ".join(mal[:5]))

# K9 catalogue
import copy
spec = importlib.util.spec_from_file_location("catalogue_teste", A.catalogue_script)
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
mal = []
for i, e in F.items():
    r = CAT.get(int(i[3:]))
    if r is None or not r.get("enrichissement_en_attente"): continue   # vu par K1
    att = {k: C.marque(k, v) for k, v in e.items() if k in C.CHAMPS_CATALOGUE}
    if (r.get("codification") or {}) != att: mal.append(f"{i} marqueur {r.get('codification')} au lieu de {att}")
    mal += [f"{i}.{k} = {r.get(k)!r} au lieu de {e[k]['valeur']!r}" for k in att if r.get(k) != e[k]["valeur"]]
mal += [f"DN-{n} enrichie porte un marqueur" for n, r in CAT.items() if not r.get("enrichissement_en_attente") and "codification" in r]
mal += [f"DN-{n} en attente sans marqueur" for n, r in CAT.items() if r.get("enrichissement_en_attente") and f"DN-{n}" in F and not r.get("codification")]
verifie(f"K9 catalogue : champs codés reportés avec leur marqueur, aucune démarche enrichie marquée ({sum(1 for r in CAT.values() if r.get('codification'))} démarches)", not mal, " ; ".join(mal[:5]))

# K10 totaux
NON_CODES = ["niveau_brut", "niveau_net", "typologie", "niveau_brut_v7", "categories_detail", "nb_champs_opportunite", "nb_pj_opportunite",
             "duree_estimee_totale_s", "duree_realise_s_30", "duree_realise_s_60", "ratio_realise_30", "ratio_realise_60",
             "gain_admin_bas", "gain_admin_central", "gain_admin_haut", "gain_usagers_bas", "gain_usagers_central", "gain_usagers_haut",
             "gain_admin_bas_v7", "gain_admin_central_v7", "gain_admin_haut_v7", "gain_usagers_realise_30", "gain_usagers_realise_60",
             "gain_usagers_potentiel_v7", "gain_usagers_demat_bas_v7", "gain_usagers_demat_haut_v7"]
mal = [f"DN-{n}.{k} = {r[k]!r}" for n, r in CAT.items() if r.get("enrichissement_en_attente") for k in NON_CODES if r.get(k) is not None]
enr = [r for r in CAT.values() if r.get("gain_admin_central_v7") is not None]
nv = {k: sum(1 for r in enr if r.get("niveau_brut_v7") == k) for k in ("simple", "modere", "complexe")}
dv = {k: sum(r["nb_dossiers"] for r in enr if r.get("niveau_brut_v7") == k) for k in nv}
td = sum(r["nb_dossiers"] for r in enr)
attendu = ["mix_dossiers:{simple:%s,modere:%s,complexe:%s}" % tuple(round(dv[k] / td, 4) for k in nv),
           "mix_demarches:{simple:%d/%d,modere:%d/%d,complexe:%d/%d}" % (nv["simple"], len(enr), nv["modere"], len(enr), nv["complexe"], len(enr))]
page = Path(A.compteur).read_text(encoding="utf-8")
mal += [f"compteur-roi.html n'a pas {x}" for x in attendu if x not in page]
verifie(f"K10 totaux : rien de niveau ni de gain sur une démarche en attente ; mix du compteur = démarches enrichies du catalogue ({len(enr)})", not mal, " ; ".join(mal[:5]))

# K11 codification_catalogue.py : idempotence et garde-fous, sur le catalogue et sur un cas construit
mal = []
ATTENTE = [r for r in CAT.values() if r.get("enrichissement_en_attente")]   # le report ne lit que celles-ci (garde-fou des enrichies : cas construit)
cat = [copy.deepcopy(r) for r in ATTENTE]
c, err = C.appliquer(cat, F)
if err or c["modifiees"] or cat != ATTENTE:
    mal.append(f"seconde passe : {c['modifiees']} valeur(s) changée(s) {err[:2]}")
ENR = {"demarche": 1, "categorie": "particulier", "a_siret": 0, "ministere": "Ministère A"}
ATT = {"demarche": 2, "enrichissement_en_attente": True, "categorie": None, "a_siret": 0, "ministere": None, "niveau_brut_v7": None}
FF = {"DN-2": {"categorie": {"valeur": "personne_morale", "source": "claude_code", "date": "2026-12-07"},
               "a_siret": {"valeur": 1, "source": "regle", "date": "2026-12-07"},
               "ministere": {"valeur": "Ministère B", "source": "regle", "date": "2026-12-07", "regle": "M1"}}}
cat = [copy.deepcopy(ENR), copy.deepcopy(ATT)]
c, err = C.appliquer(cat, FF)
if err or cat[1].get("categorie") != "personne_morale" or cat[1].get("a_siret") != 1 \
        or cat[1].get("codification") != {"categorie": "claude_code", "a_siret": "regle", "ministere": "regle M1"} or cat[0] != ENR:
    mal.append(f"cas construit : {cat} {err}")
une = json.dumps(cat); C.appliquer(cat, FF)
if json.dumps(cat) != une: mal.append("cas construit : seconde passe différente")
cat = [copy.deepcopy(ENR), copy.deepcopy(ATT)]
c, err = C.appliquer(cat, {"DN-1": {"categorie": {"valeur": "entreprise", "source": "claude_code", "date": "2026-12-07"}}})
if not err or cat[0] != ENR: mal.append(f"démarche enrichie écrite sans abandon : {cat[0]}")
verifie("K11 codification_catalogue.py : idempotent, une démarche enrichie fait abandonner sans être touchée, valeur et marqueur posés", not mal, " ; ".join(mal[:3]))

# K12 explorateur (lecture statique de explorer.html)
X = Path(A.explorer).read_text(encoding="utf-8")
mal = []
if not re.search(r'personne_morale:\s*\{label:"Personne morale"\}', X): mal.append("CATS sans personne_morale")
if not re.search(r'const CAT_ORDER = \[[^\]]*"personne_morale"', X): mal.append("CAT_ORDER sans personne_morale")
if len(re.findall(r"--cat-personne_morale:#[0-9A-Fa-f]{6}; --cat-personne_morale-soft:#[0-9A-Fa-f]{6};", X)) != 3: mal.append("couleur personne_morale absente d'un thème")
if "function codif(d, champ)" not in X or "${codif(d,'categorie')}" not in X or "codif(d,'ministere')" not in X: mal.append("repère des valeurs codifiées absent")
if "s.indexOf('regle ')===0" not in X: mal.append("ministère estimé (regle M1) non distingué")
if "attenteMarker(d)" not in X or "d.enrichissement_en_attente" not in X: mal.append("démarche en attente non repérée")
verifie("K12 explorateur : personne_morale (catégorie, ordre, trois thèmes), repère codé / estimé, démarche en attente", not mal, " ; ".join(mal))

# K13 règles E1 et M1
mal = []
if R.essentielles([{"demarche_numerique_id": 12}, {"demarche_numerique_id": None}, {"id": 3}]) != {12}: mal.append("E1 : identifiants de l'Observatoire")
def enr(n, org, mi): return {"demarche": n, "organisme": org, "ministere": mi}
cc = [enr(1, "A", "MA"), enr(2, "A", "MA"), enr(3, "A", "MA"), enr(4, "B", "MB"), enr(5, "B", "MB"),
      enr(6, "C", "MC"), enr(7, "C", "MC"), enr(8, "C", "MX"), enr(9, "D", None), enr(10, "D", None), enr(11, "D", None)]
TM = R.table_ministere(cc + [{"demarche": 99, "organisme": "B", "ministere": "MB", "enrichissement_en_attente": True}])
if TM != {"A": "MA"}: mal.append(f"M1 : table {TM} au lieu de {{'A': 'MA'}} (support 3, un seul ministère, démarches en attente ignorées)")
if (R.ministere_par_regle({"organisme": "A", "enrichissement_en_attente": True}, TM) or {}).get("valeur") != "MA": mal.append("M1 : démarche en attente de A")
if R.ministere_par_regle({"organisme": "A"}, TM) is not None: mal.append("M1 : appliqué à une démarche enrichie")
if R.ministere_par_regle({"organisme": "B", "enrichissement_en_attente": True}, TM) is not None: mal.append("M1 : organisme sous le support")
verifie("K13 règles E1 (Observatoire) et M1 (ministère estimé : support 3, un seul ministère, jamais sur une enrichie)", not mal, " ; ".join(mal))

print("Codification : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
