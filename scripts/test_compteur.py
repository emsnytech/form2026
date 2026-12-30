#!/usr/bin/env python3
"""Lecture des séries mensuelles de data.gouv.fr par update_compteur_parametres.py. Sans réseau : fichiers d'essai fabriqués ici.

    python3 scripts/test_compteur.py

CM1 ancienne forme (un fichier par série) ; CM2 nouvelle forme (fichier regroupé, colonnes dans un autre ordre) ; CM3 cas faux :
colonne absente, arrêt sans écrire, colonne nommée ; CM4 dossiers créés d'une autre définition, jamais mélangés ;
CM8 seuil de 5 %, série toujours reprise en entier en dessous ; CM9 --reprendre-crees remplace tous les mois ; CM5 valeur passée
modifiée, signalée ; CM6 séries plus courtes que le dépôt, arrêt sans écrire ; CM7 liste des ressources muette, identifiants connus.
Page : CM10 démarches créées, jamais d'estimation des démarches publiées ; CM11 borne identique dans la documentation des gains.
"""
import contextlib, io, json, sys, tempfile, urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import update_compteur_parametres as U

RACINE = Path(__file__).resolve().parent.parent

MOIS = ["2026-09", "2026-10", "2026-11", "2026-12"]
DEPO, CREES, PROC = [10, 20, 30, 40], [100, 200, 300, 400], [5, 6, 7, 8]
NOUVEAUX = [80, 150, 210, 290]  # dossiers créés, définition du 11 décembre 2026
D, C, P = "nb_dossiers_deposes_par_mois", "nb_dossiers_crees_par_mois", "nb_procedures_creees_par_mois"
ID_D, ID_G, ID_P = "26131021", U.SERIES["crees"][2], U.SERIES["proc_creees"][2]


def fichier(mois=MOIS, **colonnes):
    lignes = [",".join(["mois", *colonnes])] + [",".join(map(str, l)) for l in zip(mois, *colonnes.values())]
    return "\n".join(lignes).encode()


def essai(fichiers, liste=True, options=()):
    """Lance main() --publier sur un dépôt d'essai arrêté à novembre. fichiers : {id: (titre, contenu)}. Rend (code, journal, avant, après)."""
    def fetch(url, timeout=30):
        fin = url.rstrip("/").rsplit("/", 1)[1]
        if fin == U.DATASET_SLUG and liste:
            return json.dumps({"resources": [{"id": i, "title": t} for i, (t, _) in fichiers.items()]}).encode()
        if fin in fichiers:
            return fichiers[fin][1]
        raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
    avant = {"base_month": "2026-11", "data_updated": "2026-12-01", "plateforme_annuel": 1600000, "plateforme_annuel_libelle": "x",
             "months": {m: {"depo": DEPO[i], "crees": CREES[i], "proc_creees": PROC[i], "proc_publiees": None} for i, m in enumerate(MOIS[:3])}}
    garde = U.fetch, U.PARAMS_FILE, sys.argv
    with tempfile.TemporaryDirectory() as t:
        f = Path(t) / "p.json"; f.write_text(json.dumps(avant), encoding="utf-8")
        U.fetch, U.PARAMS_FILE, sys.argv = fetch, str(f), ["x", "--publier", *options]
        j = io.StringIO()
        try:
            with contextlib.redirect_stdout(j):
                code = U.main()
        finally:
            U.fetch, U.PARAMS_FILE, sys.argv = garde
        return code, j.getvalue(), avant, json.loads(f.read_text(encoding="utf-8"))


PROCS = ("nb-procedures-creees-par-mois20270101-1.csv", fichier(**{P: PROC}))
G = "nb-dossiers-par-mois20270101-1.csv"


def groupe(crees=CREES, depo=DEPO, mois=MOIS):
    return (G, fichier(mois, nb_dossiers_traites_par_mois=[1] * len(mois), **{D: depo, C: crees}))


ANCIENNE = {ID_D: ("nb-dossiers-deposes-par-mois20261101-1.csv", fichier(**{D: DEPO})), ID_G: ("nb-dossiers-crees-par-mois20261101-1.csv", fichier(**{C: CREES})), ID_P: PROCS}
bon = lambda a: {k: a["months"]["2026-12"][k] for k in ("depo", "crees", "proc_creees")} == {"depo": 40, "crees": 400, "proc_creees": 8} and a["base_month"] == "2026-12"
echecs = 0


def dire(cle, ok, detail):
    global echecs
    echecs += not ok
    print(("OK   " if ok else "ÉCHEC"), cle, detail)


c, j, a, b = essai(ANCIENNE)
dire("CM1", c == 0 and bon(b) and "SIGNALÉ" not in j, "ancienne forme, un fichier par série")
c, j, a, b = essai({ID_G: groupe(), ID_P: PROCS})
dire("CM2", c == 0 and bon(b) and "SIGNALÉ" not in j, "nouvelle forme, colonnes lues par leur nom")
for absente, reste in ((D, C), (C, D)):
    c, j, a, b = essai({ID_G: (G, fichier(**{reste: DEPO, "nb_dossiers_traites_par_mois": DEPO})), ID_P: PROCS})
    dire("CM3", c == 1 and a == b and absente in j and "ABANDON" in j, f"cas faux, colonne {absente} absente : arrêt sans écrire")
c, j, a, b = essai({ID_G: groupe(NOUVEAUX), ID_P: PROCS})
dire("CM4", c == 0 and [m["crees"] for m in b["months"].values()] == [100, 200, 300, None] and b["months"]["2026-12"]["depo"] == 40 and "SIGNALÉ" in j,
     "dossiers créés d'une autre définition : anciens gardés, nouveau mois vide")
c, j, a, b = essai({ID_G: groupe(depo=[10, 21, 30, 40]), ID_P: PROCS})
dire("CM5", c == 0 and "SIGNALÉ : depo 2026-10, 20 dans le dépôt, 21 publié" in j, "valeur passée modifiée, signalée")
c, j, a, b = essai({ID_G: groupe(mois=MOIS[:2]), ID_P: PROCS})
dire("CM6", c == 1 and a == b, "séries plus courtes que le dépôt : arrêt sans écrire")
c, j, a, b = essai({ID_G: groupe(), ID_P: PROCS}, liste=False)
dire("CM7", c == 0 and bon(b), "liste des ressources muette : identifiants connus")
for taux, attendu in ((1.04, [104, 208, 312, 416]), (1.06, [100, 200, 300, None])):
    c, j, a, b = essai({ID_G: groupe([round(v * taux) for v in CREES]), ID_P: PROCS})
    dire("CM8", c == 0 and [m["crees"] for m in b["months"].values()] == attendu and "SIGNALÉ" in j, f"révision de {round(taux * 100 - 100)} %, seuil de 5 %")
c, j, a, b = essai({ID_G: groupe(NOUVEAUX), ID_P: PROCS}, options=["--reprendre-crees"])
dire("CM9", c == 0 and [m["crees"] for m in b["months"].values()] == NOUVEAUX and [m["depo"] for m in b["months"].values()] == DEPO,
     "--reprendre-crees : toute la nouvelle série, dépôts inchangés")
PAGE = (RACINE / "compteur-roi.html").read_text(encoding="utf-8")
interdits = [x for x in ("ratio_pub", "ratioPub", "(estimation)", "roiApp") if x in PAGE]
dire("CM10", not interdits and "Démarches créées" in PAGE and "ratio_pub" not in (RACINE / "compteur-parametres.json").read_text(encoding="utf-8"),
     f"démarches créées affichées, aucune estimation des démarches publiées {interdits or ''}")
borne = "1,2 à 6,2 € de gains"
dire("CM11", PAGE.count(borne) == 2 and borne in (RACINE / "donnees/gains/LISEZMOI_gains.md").read_text(encoding="utf-8"),
     "borne avec mise en place : même valeur dans la page et dans la documentation des gains")
sys.exit(1 if echecs else 0)
