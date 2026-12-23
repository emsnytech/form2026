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
K8 démarches de qualification (éditeur, 6 décembre 2026) : la définition unique (est_demarche_test) écarte un titre qui
   commence par « [Qualif …] » (marqueur entre crochets suivi d'autres mots) quel que soit son nombre de dossiers, garde
   « Qualification … » hors crochets ; l'index publié n'en contient aucune.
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
K14 démarches de test, définition (consigne du 7 décembre 2026) : forme de donnees/assistant/demarches_test.json (motifs,
   protections, seuil, décisions de l'éditeur sans recouvrement) ; est_demarche_test reconnaît les tests certains, laisse
   les vraies démarches qui portent le mot (« test de connaissance du français », « test psychotechnique », « Testament »,
   sauvetage aquatique, natation, F414…), garde au-dessus du seuil (revue), ne décide jamais seule sur un motif faible
   (douteux), suit les décisions de l'éditeur.
K15 démarches de test, marquage : les démarches en attente du fichier de codification marquées demarche_test sont exactement
   celles que reconnaît est_demarche_test, sans autre champ ; dans le catalogue, demarche_test et test_motif sur elles
   seulement (jamais sur une démarche enrichie), sans marqueur ni valeur codée ; fusionner et codification_catalogue.py, sur
   des cas construits, retirent les champs (jugés compris), remettent l'état non codé et se défont si la démarche n'est
   plus un test.
K16 démarches de test, répertoire : build_index.py applique est_demarche_test et n'a plus de motifs propres ; l'index publié
   ne contient aucune démarche de test.
K17 démarches de test, explorateur : masquées par défaut (liste des démarches et vue générale), pastille « Tests », totaux
   du corpus inchangés (37 119 démarches chargées).
K18 niveau estimé et gains (consigne « niveau estimé et gains », décembre 2026), définition : donnees/assistant/niveau_estime.json
   porte R1 (nb_pj ≥ 8 → complexe) et R2 (nb_champs + 5 × nb_pj ≤ 33, nb_champs ≤ 19 → simple), cible niveau_brut_v7, seuil
   de 95 % jamais abaissé, échantillon de 500 ; paramètres lus dans parametres_v8.csv ; gains_admin et gains_demat
   reproduisent au centime le CSV v8 (34 185 lignes) ; précision stricte revérifiée sur les démarches enrichies et sur
   l'échantillon (au moins 95 % chacune) ; une règle sous le seuil sur l'un des deux ensembles n'est pas appliquée (cas
   construits) ; le gain usagers du préremplissage n'est pas calculé.
K19 niveau estimé et gains, écriture : chaque démarche en attente du fichier (hors test) porte exactement ce que donnent
   les règles admises et les formules (dossiers du catalogue), dans des champs à part avec leur règle (R1, R2, GA) ; aucune
   démarche enrichie ni de test n'en porte ; codification_catalogue.py les reporte sans toucher un champ d'origine et retire
   un niveau périmé (cas construits).
K20 niveau estimé et gains, totaux : mix, bloc D des statistiques et décomptes par niveau calculés sur tout le catalogue =
   calculés sur les seules démarches enrichies ; update_demarches_catalog.py ne lit aucun champ estimé, garde son
   sous-ensemble du mix, et sa fusion mensuelle ne les efface ni ne les recalcule (cas construit).
K21 niveau estimé et gains, explorateur : colonne « Niveau » par niveauCell (niveau d'origine d'abord, sinon niveau estimé
   avec contour en pointillé et repère « estimé ») ; champs estimés lus seulement par niveauCell, la fiche (Gains,
   Enrichissement) ; bloc D et tri inchangés ; fiche Gains « calculé », « estimé », préremplissage « non calculé ».
K12 explorateur : il connaît « personne_morale » (catégorie, ordre, couleur de son thème unique : le thème sombre est retiré, décision D1, lot 6 de la charte) et repère les valeurs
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
ap.add_argument("--definition", default=str(D / "demarches_test.json"), help="définition des démarches de test")
ap.add_argument("--module", default=str(Path(__file__).with_name("demarches_test.py")), help="est_demarche_test")
ap.add_argument("--niveau-def", default=str(D / "niveau_estime.json"), help="règles du niveau estimé")
ap.add_argument("--niveau-module", default=str(Path(__file__).with_name("niveau_estime.py")), help="niveau estimé et gains")
ap.add_argument("--update-script", default=str(RACINE / "scripts" / "update_demarches_catalog.py"), help="mise à jour mensuelle du catalogue")
ap.add_argument("--gains-csv", default=str(RACINE / "donnees" / "gains" / "demarches_gains_v8.csv"))
ap.add_argument("--parametres", default=str(RACINE / "donnees" / "gains" / "parametres_v8.csv"))
A = ap.parse_args()
spec = importlib.util.spec_from_file_location("niveau_estime_teste", A.niveau_module)
NE = importlib.util.module_from_spec(spec); spec.loader.exec_module(NE)
spec = importlib.util.spec_from_file_location("codif_teste", A.script)
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
R.NE = NE   # le module du niveau estimé testé (version faussée par test_mutations.py le cas échéant)
DN = NE.charger(A.niveau_def, A.parametres)
echecs = []
spec = importlib.util.spec_from_file_location("demarches_test_teste", A.module)
DT = importlib.util.module_from_spec(spec); spec.loader.exec_module(DT)
est = lambda titre, org=None, n=None, etat=None, ident=None: DT.est_demarche_test(titre, org, n, etat, ident, definition=A.definition)


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


CAT = {r["demarche"]: r for f in sorted(glob.glob(str(Path(A.form) / "app_demarches_*.json"))) for r in json.load(open(f, encoding="utf-8"))}
F = json.loads(Path(A.fichier).read_text(encoding="utf-8"))

# K1 forme
CONNUS = set(R.CHAMPS_REGLE) | set(R.CHAMPS_JUGES) | set(R.CHAMPS_TEST) | set(R.CHAMPS_ESTIMES)
TRACES = {"categorie": None, "ministere": {"M1"}, "niveau_estime": {"R1", "R2"}, "gain_demat_bas_estime": {"R1", "R2"},
          "gain_demat_haut_estime": {"R1", "R2"}, "gain_admin_bas_calcule": {"GA"}, "gain_admin_central_calcule": {"GA"}, "gain_admin_haut_calcule": {"GA"}}
PERSO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\b0[1-9](?:[ .-]?\d{2}){4}\b")
mal = []
for i, e in F.items():
    if not re.fullmatch(r"DN-\d+", i): mal.append(f"{i} : identifiant"); continue
    r = CAT.get(int(i[3:]))
    if r is None: mal.append(f"{i} absente du catalogue")
    elif not r.get("enrichissement_en_attente"): mal.append(f"{i} est enrichie")
    if "demarche_test" in e and (set(e) != set(R.CHAMPS_TEST) or e["demarche_test"].get("valeur") is not True
                                 or not isinstance(e["test_motif"].get("valeur"), str) or e["demarche_test"].get("source") not in ("regle", "editeur")):
        mal.append(f"{i} démarche de test : {sorted(e)}"); continue
    for k, v in e.items():
        if k not in CONNUS: mal.append(f"{i} champ inconnu {k}")
        if not isinstance(v, dict) or not ({"valeur", "source", "date"} <= set(v) <= {"valeur", "source", "date", "regle"}) \
                or ("regle" in v and (k not in TRACES or v["source"] != "regle")) \
                or (TRACES.get(k) and v["source"] == "regle" and v.get("regle") not in TRACES[k]) \
                or (k in R.CHAMPS_ESTIMES and (v["source"] != "regle" or "regle" not in v)): mal.append(f"{i}.{k} forme {v}"); continue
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

# K8 démarches de qualification : la définition unique est appliquée (build_index.py : vu par K16), l'index publié est vérifié
ecartes = ["[Qualif sept 2026] Demande d'identifiant RNF", "[QUALIF NOV 2026] Modification d'un fonds de dotation (national)",
           "[ Qualif sept 2026] Création d'une fondation d'entreprise (national)", "[Qualif MEP collision] Création d'une fondation d'entreprise (national)",
           "(Qualification 2026) Création d'un fonds de dotation"]
gardes = ["Qualification professionnelle des artisans", "Demande de qualification d'un fournisseur de service pour FranceConnect", "Avis de vacance 2024-49 I - Chef d'agrès"]
mal = [f"« {x} » (116 dossiers) gardé" for x in ecartes if not est(x, None, 116, "publiee")["test"]]
mal += [f"« {x} » écarté" for x in gardes if est(x, None, 116, "publiee")["verdict"] != "non"]
mal += [f"{x['id']} dans l'index : {x['t'][:60]}" for x in IX.values() if re.match(r"^\s*[\[(]\s*qualif", x.get("t") or "", re.I) and est(x["t"], x.get("o"), 116, "publiee")["test"]]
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
mal += [f"DN-{n} en attente sans marqueur" for n, r in CAT.items() if r.get("enrichissement_en_attente") and f"DN-{n}" in F
        and "demarche_test" not in F[f"DN-{n}"] and not r.get("codification")]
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
if len(re.findall(r"--cat-personne_morale:#[0-9A-Fa-f]{6}; --cat-personne_morale-soft:#[0-9A-Fa-f]{6};", X)) != 1: mal.append("couleur personne_morale absente du thème, ou thème sombre revenu")
if "function codif(d, champ)" not in X or "${codif(d,'categorie')}" not in X or "codif(d,'ministere')" not in X: mal.append("repère des valeurs codifiées absent")
if "s.indexOf('regle ')===0" not in X: mal.append("ministère estimé (regle M1) non distingué")
if "attenteMarker(d)" not in X or "d.enrichissement_en_attente" not in X: mal.append("démarche en attente non repérée")
verifie("K12 explorateur : personne_morale (catégorie, ordre, couleur du thème), repère codé / estimé, démarche en attente", not mal, " ; ".join(mal))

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

# K14 démarches de test : définition (fichier et fonction)
DEF = json.loads(Path(A.definition).read_text(encoding="utf-8"))
mal = []
ids = [m["id"] for m in DEF["motifs"] + DEF["protections"]]
if len(ids) != len(set(ids)): mal.append("identifiants de motif en double")
for m in DEF["motifs"] + DEF["protections"]:
    if not {"id", "motif", "contexte", "source", "date"} <= set(m): mal.append(f"{m.get('id')} : champs {sorted(m)}")
    try: re.compile(m["motif"])
    except (re.error, KeyError) as x: mal.append(f"{m.get('id')} : motif illisible ({x})")
mal += [f"{m['id']} : niveau {m.get('niveau')}" for m in DEF["motifs"] if m.get("niveau") not in ("certain", "douteux")]
if not isinstance(DEF.get("seuil_revue_dossiers"), int) or DEF["seuil_revue_dossiers"] <= 0: mal.append("seuil de dossiers")
for cle in ("tests_confirmes", "vraies_demarches"):
    mal += [f"{cle} : {x}" for x in DEF[cle] if not re.fullmatch(r"DN-\d+", str(x.get("id"))) or x.get("source") != "editeur" or not x.get("date") or not x.get("decision")]
deux = {x["id"] for x in DEF["tests_confirmes"]} & {x["id"] for x in DEF["vraies_demarches"]}
if deux: mal.append(f"dans les deux listes : {sorted(deux)[:3]}")
TESTS = ["TEST - Déclaration CENTRE des contrôles techniques", "TEST: formulaire de test de Démarches-simplifiées pour personne physique",
         "Demande d'acte de naissance (Demande fictive pour TEST)", "01 TEST PP DTPP SG DSI", "DGEFP-Test _ Demande d'agrément",
         "Saisine CST - Test", "[PREPROD] Modification d'une fondation d'entreprise (national)", "Démo demarches-simplfiees.fr Particulierv2",
         "Label Diversité brouillon 1", "Acquisition d'un bien culturel - Musée de France (VERSION TEST)", "[STAGING] Calvados (14)",
         "Demande de notification d'affectation_test", "Recette HC 20210427-FinalVersion1.1", "ESSAI ETABLISSEMENT 1", "[DEV] Modification d'un fonds de dotation"]
VRAIES = ["Test de connaissance du français pour la naturalisation", "Test psychotechnique : rendez-vous", "Testament olographe : dépôt",
          "Test de positionnement en langue", "Attestation de déplacement dérogatoire", "Contester une amende", "Inscription au test de l'école municipale de natation de Castanet-Tolosan 2026",
          "TEST D'APTITUDE AU SAUVETAGE AQUATIQUE 2026/2027", "F414 - Commande de moyens d’identification électronique de test", "Essais cliniques RIPH2 et RIPH3", "Demande d'accès aux tests ABC Pix",
          "Qualification professionnelle des artisans", "Formulaire pour les fabricants de masques grand public titulaires de résultats de test"]
JAMAIS_SEULES = ["Formulaire de demande de recette (facture client) - ISAE-Supméca", "Journées nationales de la réparation - Stand - Démonstration au sein de la CMA IDF",
                 "CD92 - Demande d'APA à domicile - clone de production (DATN)", "Hébergement Essai"]
mal += [f"« {x} » non reconnu" for x in TESTS if not est(x, None, 3, "publiee")["test"]]
mal += [f"« {x} » écarté ou douteux ({est(x, None, 3, 'publiee')['verdict']})" for x in VRAIES if est(x, None, 3, "publiee")["verdict"] not in ("non", "protegee")]
mal += [f"« {x} » écarté sur un motif faible" for x in JAMAIS_SEULES if est(x, None, 3, "publiee")["test"]]
v = est("TEST - Déclaration CENTRE des contrôles techniques", None, DEF["seuil_revue_dossiers"], "close")
if v["test"] or v["verdict"] != "revue": mal.append(f"au seuil de dossiers : {v['verdict']} au lieu de revue")
v = est("Appel à candidatures territorial de l'ARS TEST", None, 1, "publiee")
if v["test"] or v["verdict"] != "douteux": mal.append(f"motif faible : {v['verdict']} au lieu de douteux")
v = est("[Qualif] Test de positionnement", None, 1, "publiee")
if v["test"] or v["verdict"] != "douteux": mal.append(f"protection et marqueur fort : {v['verdict']} au lieu de douteux")
if DEF["tests_confirmes"]:
    i = DEF["tests_confirmes"][0]["id"]
    if not est("Demande ordinaire", None, 500, "publiee", i)["test"]: mal.append(f"{i} confirmé par l'éditeur non écarté")
if DEF["vraies_demarches"]:
    i = DEF["vraies_demarches"][0]["id"]
    if est("TEST - Démarche", None, 1, "publiee", i)["test"]: mal.append(f"{i} gardée par l'éditeur écartée")
verifie(f"K14 démarches de test, définition : {len(DEF['motifs'])} motifs, {len(DEF['protections'])} protections, seuil {DEF.get('seuil_revue_dossiers')} ; "
        f"vraies démarches protégées (« test de connaissance du français », « Testament »…), douteux et revue jamais écartés seuls, décisions de l'éditeur", not mal, " ; ".join(mal[:5]))

# K15 démarches de test : marquage dans le fichier et dans le catalogue
mal = []
attendus = {f"DN-{n}" for n, r in CAT.items() if r.get("enrichissement_en_attente") and est(r.get("titre"), r.get("organisme"), r.get("nb_dossiers"), r.get("etat"), n)["test"]}
marques = {i for i, e in F.items() if "demarche_test" in e}
mal += [f"{i} reconnue test, non marquée" for i in sorted(attendus - marques)[:3]] + [f"{i} marquée, non reconnue" for i in sorted(marques - attendus)[:3]]
for n, r in CAT.items():
    i = f"DN-{n}"
    if "demarche_test" in r or "test_motif" in r:
        if not r.get("enrichissement_en_attente"): mal.append(f"{i} enrichie marquée test"); continue
        if i not in marques or r.get("demarche_test") is not True or r.get("test_motif") != F[i]["test_motif"]["valeur"]: mal.append(f"{i} marque du catalogue ≠ fichier")
        if r.get("codification") or any(r.get(k) is not None for k in ("categorie", "nb_champs", "nb_pj", "region", "ministere", "essentielle")):
            mal.append(f"{i} test encore codé")
    elif i in marques: mal.append(f"{i} test non reporté dans le catalogue")
rr = lambda v, s="regle", d="2026-11-01": {"valeur": v, "source": s, "date": d}
anc = {"DN-5": {"categorie": rr("indetermine", "claude_code"), "nb_pj": rr(2)}}
n1 = R.fusionner(anc, {"DN-5": {"nb_pj": 2}}, {"DN-5"}, "2026-12-07", {"DN-5": ("mot_tete", "regle")})
if n1 != {"DN-5": {"demarche_test": rr(True, d="2026-12-07"), "test_motif": rr("mot_tete", d="2026-12-07")}}: mal.append(f"fusionner : {n1}")
if R.fusionner(n1, {"DN-5": {"nb_pj": 2}}, {"DN-5"}, "2026-12-14", {"DN-5": ("mot_tete", "regle")}) != n1: mal.append("fusionner : seconde passe différente")
if any(k in R.fusionner(n1, {"DN-5": {"nb_pj": 2}}, {"DN-5"}, "2026-12-14", {}).get("DN-5", {}) for k in R.CHAMPS_TEST): mal.append("fusionner : marque gardée hors test")
ENR2 = {"demarche": 1, "titre": "TEST - enrichie", "categorie": "particulier"}
ATT2 = {"demarche": 2, "enrichissement_en_attente": True, "categorie": "indetermine", "a_siret": 1, "for_individual": True, "nb_pj": 3,
        "codification": {"categorie": "claude_code", "a_siret": "regle", "for_individual": "regle", "nb_pj": "regle"}}
cat = [copy.deepcopy(ENR2), copy.deepcopy(ATT2)]
c, err = C.appliquer(cat, {"DN-2": {"demarche_test": rr(True), "test_motif": rr("mot_tete")}})
x = cat[1]
if err or cat[0] != ENR2 or x.get("categorie") is not None or x.get("nb_pj") is not None or x.get("a_siret") != 1 or "for_individual" in x \
        or "codification" in x or x.get("demarche_test") is not True or x.get("test_motif") != "mot_tete":
    mal.append(f"codification_catalogue.py, test : {cat} {err}")
C.appliquer(cat, {"DN-2": {"nb_pj": rr(3)}})
if "demarche_test" in cat[1] or "test_motif" in cat[1] or cat[1].get("nb_pj") != 3: mal.append(f"codification_catalogue.py, plus un test : {cat[1]}")
verifie(f"K15 démarches de test, marquage : fichier = est_demarche_test ({len(marques)} en attente), catalogue sans valeur codée, aucune enrichie marquée ; retrait et retour sur cas construits", not mal, " ; ".join(mal[:5]))

# K16 démarches de test : répertoire
mal = []
if "from demarches_test import est_demarche_test" not in BI or not re.search(r"^\s*vt=est_demarche_test\(titre,org,nd,state,num\)", BI, re.M) \
        or not re.search(r"^\s*if vt\['test'\]:[^\n]*continue", BI, re.M): mal.append("build_index.py n'applique pas est_demarche_test")
for propre in ("QUALIF_CROCHETS", "RECETTE_DEBUT", r"\b(test|essai|brouillon)\b"):
    if propre in BI: mal.append(f"motif propre à build_index.py : {propre}")
mal += [f"{x['id']} dans l'index : {x['t'][:60]}" for x in IX.values() if est(x.get("t"), x.get("o"), x.get("n"), "publiee", x["id"])["test"]]
verifie(f"K16 démarches de test, répertoire : build_index.py applique la définition unique, aucune démarche de test dans l'index ({len(IX)})", not mal, " ; ".join(mal[:5]))

# K17 démarches de test : explorateur (lecture statique)
mal = []
if "const estTest = d => d.demarche_test === true;" not in X: mal.append("estTest absent")
if "let rows = demBase().filter(" not in X: mal.append("liste des démarches sans masque des tests")
if 'id="filter-tests"' not in X or "state.demFilterTests = !state.demFilterTests" not in X: mal.append("pastille « Tests » absente")
if "if(estTest(d)) return false;" not in X: mal.append("vue générale sans masque des tests")
if '${fmtInt(DEMARCHES.length)}</div><div class="l">démarches démarche numérique chargées (corpus complet)' not in X: mal.append("total du corpus modifié")
verifie("K17 démarches de test, explorateur : masquées par défaut (liste, vue générale), pastille « Tests », total du corpus inchangé", not mal, " ; ".join(mal))

# K18 niveau estimé et gains : définition, formules, précision revérifiée
import csv
mal = []
RG = {r["id"]: r for r in DN["regles"]}
if DN.get("precision_min") != 0.95: mal.append(f"seuil de précision {DN.get('precision_min')} au lieu de 0,95 (jamais abaissé)")
if DN.get("cible") != "niveau_brut_v7": mal.append(f"cible {DN.get('cible')}")
if set(RG) != {"R1", "R2"} or RG["R1"].get("niveau") != "complexe" or RG["R1"].get("nb_pj_min") != 8 or RG["R2"].get("niveau") != "simple" \
        or RG["R2"].get("score_max") != 33 or RG["R2"].get("nb_champs_max") != 19: mal.append(f"règles {DN['regles']}")
if len(DN["_echantillon"]) != 500: mal.append(f"échantillon de {len(DN['_echantillon'])}")
g = DN["_gains"]
if g["admin"] != {"bas": 6.79, "central": 8.96, "haut": 10.70} or g["minutes_bas"] != {"simple": 2, "modere": 4, "complexe": 8} \
        or g["minutes_haut"] != {"simple": 9.5, "modere": 14.5, "complexe": 26.5} or g["taux"] != {True: 7.28, False: 44.70}:
    mal.append(f"paramètres {g}")
if any("usagers" in k or "realise" in k or "preremplissage" in k for k in NE.CHAMPS): mal.append(f"gain usagers du préremplissage calculé : {NE.CHAMPS}")
n_csv = faux = 0
for r in csv.DictReader(open(A.gains_csv, encoding="utf-8")):
    n_csv += 1; nd = int(r["nb_dossiers"])
    ga = NE.gains_admin(nd, DN); gd = NE.gains_demat(nd, r["for_individual"] == "True", r["niveau_brut"], DN)
    faux += any(ga[k] != float(r[f"gain_admin_{k}"]) for k in ga) + any(gd[k] != float(r[f"gain_usagers_demat_{k}"]) for k in gd)
if faux or n_csv < 34000: mal.append(f"CSV v8 : {faux} valeur(s) non reproduite(s) au centime sur {n_csv} lignes")
admises, mesures = NE.regles_admises(list(CAT.values()), DN)
for rid in ("R1", "R2"):
    for k, v in mesures.items():
        if v[rid]["precision"] < 0.95: mal.append(f"{rid} sous 95 % sur {k} ({v[rid]})")
if admises != {"R1", "R2"}: mal.append(f"règles admises {admises}")
if mesures["echantillon_500"]["R1"]["couvertes"] + mesures["echantillon_500"]["R2"]["couvertes"] < 200: mal.append(f"échantillon peu couvert {mesures['echantillon_500']}")
# cas construits : une règle sous le seuil sur l'un des deux ensembles n'est pas appliquée
def construit(prec_enr, prec_ech):
    rows = [{"demarche": i, "nb_champs": 5, "nb_pj": 0, "niveau_brut_v7": "simple" if i % 100 >= prec_enr else "modere"} for i in range(1000)]
    rows += [{"demarche": 5000 + i, "nb_champs": 5, "nb_pj": 0, "niveau_brut_v7": "simple" if i >= 100 - prec_ech else "modere"} for i in range(100)]
    rows += [{"demarche": 9000 + i, "nb_champs": 40, "nb_pj": 9, "niveau_brut_v7": "complexe"} for i in range(20)]
    rows += [{"demarche": 99999, "nb_champs": 5, "nb_pj": 0, "enrichissement_en_attente": True, "niveau_brut_v7": None}]
    d = dict(DN, _echantillon=frozenset(range(5000, 5100)) | {9000})
    return NE.regles_admises(rows, d)[0]
for (pe, pc), attendu in (((96, 96), {"R1", "R2"}), ((90, 96), {"R1"}), ((96, 90), {"R1"})):
    a = construit(100 - pe, pc)
    if a != attendu: mal.append(f"cas construit (enrichies {pe} %, échantillon {pc} %) : admises {sorted(a)} au lieu de {sorted(attendu)}")
for (ch, pj, ad), att in (((40, 8, {"R1", "R2"}), ("complexe", "R1")), ((19, 2, {"R1", "R2"}), ("simple", "R2")), ((20, 2, {"R1", "R2"}), (None, None)),
                          ((19, 3, {"R1", "R2"}), (None, None)), ((19, 2, {"R1"}), (None, None)), ((None, 9, {"R1", "R2"}), (None, None))):
    if NE.niveau_estime(ch, pj, ad, DN) != att: mal.append(f"niveau_estime({ch}, {pj}, {sorted(ad)}) = {NE.niveau_estime(ch, pj, ad, DN)} au lieu de {att}")
pc = lambda x: f"{x * 100:.1f} %".replace(".", ",")
verifie(f"K18 niveau estimé, définition : R1 et R2 à 95 % ou plus (R1 {pc(mesures['enrichies']['R1']['precision'])} / {pc(mesures['echantillon_500']['R1']['precision'])}, "
        f"R2 {pc(mesures['enrichies']['R2']['precision'])} / {pc(mesures['echantillon_500']['R2']['precision'])}), seuil non abaissé, gains du CSV v8 reproduits au centime ({n_csv} lignes)",
        not mal, " ; ".join(mal[:5]))

# K19 niveau estimé et gains : écriture (fichier, catalogue), démarches en attente seulement
mal = []
n_niv = n_ga = 0
for i, e in F.items():
    r = CAT.get(int(i[3:]))
    if r is None or not r.get("enrichissement_en_attente") or "demarche_test" in e: continue
    v = {k: (e.get(k) or {}).get("valeur") for k in ("nb_champs", "nb_pj", "for_individual")}
    att = R.niveau_et_gains(v, r.get("nb_dossiers"), admises, DN)
    eu = {k: {"valeur": e[k]["valeur"], "regle": e[k].get("regle")} for k in R.CHAMPS_ESTIMES if k in e}
    if eu != att: mal.append(f"{i} : {eu} au lieu de {att}")
    n_niv += "niveau_estime" in e; n_ga += "gain_admin_central_calcule" in e
mal += [f"DN-{n} enrichie porte {k}" for n, r in CAT.items() if not r.get("enrichissement_en_attente") for k in R.CHAMPS_ESTIMES if k in r]
mal += [f"DN-{n} de test porte {k}" for n, r in CAT.items() if r.get("demarche_test") for k in R.CHAMPS_ESTIMES if k in r]
TOUS = {"R1", "R2"}
for v, nd, ad, cles in (({"nb_champs": 40, "nb_pj": 9, "for_individual": False}, 10, TOUS, {"niveau_estime", "gain_demat_bas_estime", "gain_demat_haut_estime"}),
                        ({"nb_champs": 10, "nb_pj": 2, "for_individual": True}, 10, TOUS, {"niveau_estime", "gain_demat_bas_estime", "gain_demat_haut_estime"}),
                        ({"nb_champs": 30, "nb_pj": 1, "for_individual": True}, 10, TOUS, set()),
                        ({"nb_champs": 10, "nb_pj": 2, "for_individual": True}, 10, {"R1"}, set()),
                        ({"nb_champs": 10, "nb_pj": 2, "for_individual": True}, None, TOUS, None)):
    o = R.niveau_et_gains(v, nd, ad, DN)
    attendu = {"niveau_estime"} if cles is None else cles | set(NE.CHAMPS_GAIN_ADMIN)   # sans dossiers : niveau seul, aucun gain
    if set(o) != attendu: mal.append(f"niveau_et_gains({v}, {nd}, {sorted(ad)}) : {sorted(o)} au lieu de {sorted(attendu)}")
    if set(o) - set(NE.CHAMPS): mal.append(f"champ d'origine écrit : {sorted(set(o) - set(NE.CHAMPS))}")
ATT0 = {"demarche": 7, "enrichissement_en_attente": True, "nb_dossiers": 10, "niveau_brut_v7": None, "gain_admin_central_v7": None}
FF = {"DN-7": {"niveau_estime": {"valeur": "simple", "source": "regle", "date": "2026-12-07", "regle": "R2"},
               "gain_admin_central_calcule": {"valeur": 89.6, "source": "regle", "date": "2026-12-07", "regle": "GA"}}}
cat = [copy.deepcopy(ATT0)]; c, err = C.appliquer(cat, FF)
if err or cat[0].get("niveau_estime") != "simple" or cat[0].get("gain_admin_central_calcule") != 89.6 or cat[0].get("niveau_brut_v7") is not None \
        or cat[0].get("gain_admin_central_v7") is not None or cat[0].get("codification") != {"niveau_estime": "regle R2", "gain_admin_central_calcule": "regle GA"}:
    mal.append(f"report construit : {cat[0]} {err}")
c, err = C.appliquer(cat, {"DN-7": {"gain_admin_central_calcule": FF["DN-7"]["gain_admin_central_calcule"]}})
if "niveau_estime" in cat[0]: mal.append("niveau estimé périmé laissé dans le catalogue")
verifie(f"K19 niveau estimé, écriture : fichier = règles admises et formules ({n_niv} niveaux, {n_ga} gains administration), champs à part, "
        "jamais sur une démarche enrichie ni de test, report dans le catalogue sans champ d'origine", not mal, " ; ".join(mal[:5]))

# K20 niveau estimé et gains : totaux inchangés (mix, bloc D, décomptes par niveau), update_demarches_catalog.py n'y touche pas
mal = []
def totaux(rows):
    e = [x for x in rows if x.get("gain_admin_central_v7") is not None]
    return {"n": len(e), "mix": {k: (sum(1 for x in e if x.get("niveau_brut_v7") == k), sum(x["nb_dossiers"] for x in e if x.get("niveau_brut_v7") == k)) for k in ("simple", "modere", "complexe")},
            "bloc_D": {k: round(sum(x.get(k) or 0 for x in e), 2) for k in ("gain_admin_bas_v7", "gain_admin_central_v7", "gain_admin_haut_v7", "gain_usagers_realise_30", "gain_usagers_realise_60")},
            "par_niveau": sorted(Counter(x.get("niveau_brut_v7") for x in rows if x.get("niveau_brut_v7")).items())}
from collections import Counter
tout, enrichies = totaux(list(CAT.values())), totaux([x for x in CAT.values() if not x.get("enrichissement_en_attente")])
if tout != enrichies: mal.append(f"une démarche en attente entre dans un total : {tout} contre {enrichies}")
US = Path(A.update_script).read_text(encoding="utf-8")
mal += [f"update_demarches_catalog.py lit {k}" for k in R.CHAMPS_ESTIMES if k in US]
if 'enrichis = [x for x in kept if x.get("gain_admin_central_v7") is not None]' not in US: mal.append("sous-ensemble du mix modifié")
sys.path.insert(0, str(RACINE / "scripts"))   # retirer_contacts, importé par le script (copie faussée comprise)
spec = importlib.util.spec_from_file_location("maj_catalogue_teste", A.update_script)
U = importlib.util.module_from_spec(spec); spec.loader.exec_module(U)
X1 = {"demarche": 7, "enrichissement_en_attente": True, "etat": "publiee", "nb_dossiers": 10, "date_publication": "2026-01-01 00:00:00",
      "niveau_estime": "simple", "gain_admin_central_calcule": 89.6, "codification": {"niveau_estime": "regle R2", "gain_admin_central_calcule": "regle GA"}}
avant = U.valeurs_codifiees([X1])
if set(avant.get(7, {})) != {"niveau_estime", "gain_admin_central_calcule", "codification"}: mal.append(f"valeurs codifiées : {avant}")
kept, _, _ = U.fusionner_export([copy.deepcopy(X1)], {7: {"state": "publiee", "dossiersCount": 25, "datePublication": "2026-01-01T00:00:00"}})
if not kept or kept[0].get("niveau_estime") != "simple" or kept[0].get("gain_admin_central_calcule") != 89.6 or U.codifiees_intactes(avant, kept):
    mal.append(f"mise à jour du catalogue : {kept}")
verifie(f"K20 niveau estimé, totaux : mix ({tout['n']} démarches), bloc D et décomptes par niveau identiques sans les démarches en attente ; "
        "update_demarches_catalog.py ne les efface ni ne les recalcule", not mal, " ; ".join(mal[:5]))

# K21 niveau estimé et gains : explorateur (lecture statique)
mal = []
LUS = {"niveauCell", "renderFicheGainsAttente", "renderFichePresentation"}
for m_ in re.finditer(r"niveau_estime|gain_admin_(?:bas|central|haut)_calcule|gain_demat_(?:bas|haut)_estime", X):
    ligne = X[X.rfind("\n", 0, m_.start()) + 1:m_.start()]
    if ligne.strip().startswith("//"): continue
    f = re.findall(r"function (\w+)\(", X[:m_.start()])
    if not f or f[-1] not in LUS: mal.append(f"{m_.group(0)} lu dans {f[-1] if f else '?'}")
if "<td>${niveauCell(d)}</td>" not in X: mal.append("colonne Niveau sans niveauCell")
if "badge(d.niveau_estime, true)" not in X or "<sup class=\"codif estime\"" not in X or ".badge.estime{" not in X: mal.append("niveau estimé sans repère")
if "if(d.niveau_brut_v7) return badge(d.niveau_brut_v7, false);" not in X: mal.append("niveau d'origine pas prioritaire")
if 'data-key="niveau_brut_v7"' not in X: mal.append("tri de la colonne Niveau modifié")
if "const dnAvecGains = DEMARCHES.filter(d=>d.gain_admin_central_v7!=null);" not in X: mal.append("bloc D modifié")
if "if(d.enrichissement_en_attente) return renderFicheGainsAttente(d);" not in X or ">calculé</sup>" not in X or "(non calculé : durées par champ" not in X:
    mal.append("fiche Gains d'une démarche en attente : calculé / estimé / non calculé absents")
verifie("K21 niveau estimé, explorateur : niveau estimé avec repère, gains calculés et estimés dans la fiche seulement, aucun total ni tri ne les lit", not mal, " ; ".join(mal[:5]))

print("Codification : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
