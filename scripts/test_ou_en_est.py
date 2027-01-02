#!/usr/bin/env python3
"""Contrôles de donnees/ou_en_est.json (« Où en est une démarche ? »), sans réseau. Chaque règle est aussi lancée sur un cas faux.

O1 la table du dépôt respecte toutes ses règles (ou_en_est.py --check), identifiants présents dans le répertoire et le registre
O2 cas faux : chaque règle enfreinte est vue, et vue par la bonne règle
O3 relevé simulé : formulaire ou CERFA modifié, démarche close ou disparue, titre ou territoire changé, registre plus ancien
O4 le relevé ne change ni niveau lu, ni constat, ni champ, ni territoire ; relancé, il n'écrit rien de plus
"""
import copy, json, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
import ou_en_est as o  # noqa: E402

T = json.loads(o.TABLE.read_text(encoding="utf-8")); REP = o.reperes(); echecs = 0
def dire(nom, ok, detail=""):
    global echecs
    echecs += not ok; print(("OK      " if ok else "ÉCHEC   ") + nom + ("" if ok else f"\n          {detail}"))
def voie(X, i): return next(v for v in o.voies(X) if v["identifiant"] == i)


e = o.erreurs(T, *REP); dire("O1 table conforme : 20 démarches, 48 voies", not e, e[:8])


def faux(i, recalcule=True, **c):
    X = copy.deepcopy(T); v = voie(X, i); v.update(c)
    if recalcule: v["affichage"] = o.affichage(v)
    return o.erreurs(X, *REP)
piste = [{"libelle": "Nom", "obligatoire": True, "constat": "certain"}]; terr = {"nom": "", "etendue": "local", "public_vise": "", "preuve": {}}
CAS = [("niveau hors des quatre", "hors des quatre", faux("DN-127984", niveau_lu="Bon")), ("voie lue sans date de lecture", "sans date de lecture", faux("DN-127984", date_lecture=None)),
       ("PDF avec « En partie »", "PDF ou papier", faux("CERFA 12156", niveau_lu="En partie")), ("PDF « Non évalué » sans formulaire modifié", "PDF ou papier", faux("CERFA 12156", niveau_lu="Non évalué", constat="", champs=[], motif="x")),
       ("« Non évalué » avec un constat", "affiché comme certain", faux("DN-31921", constat="nom redemandé")), ("« Non évalué » avec un champ certain", "affiché comme certain", faux("DN-31921", champs=piste)),
       ("champ sans source", "sans la source", faux("DN-127984", champs=piste)), ("« Non évalué » sans motif", "sans motif", faux("SP-R1757", motif="")), ("voie à lire avec un niveau", "voie à lire", faux("SP-R1757", niveau_lu="En partie", constat="x", champs=piste)),
       ("civilité comptée comme certaine", "toujours une piste", faux("DN-30015", champs=[{"libelle": "Civilité", "obligatoire": True, "constat": "certain", "source": "x"}])),
       ("adresse électronique", "adresse électronique", faux("DN-127984", constat="écrire à mairie" + "@" + "exemple.fr")), ("téléphone", "téléphone", faux("DN-127984", constat="appeler le 0" + "1 23 45 67 89")),
       ("territoire effacé", "territoire absent", faux("DN-112653", territoire=terr)), ("CERFA inexistant", "absent du registre", faux("CERFA 12156", identifiant="CERFA 99999")), ("fiche inexistante", "absente du répertoire", faux("SP-R1757", identifiant="SP-R0")),
       ("affichage écrit à la main", "affichage différent", faux("CERFA 13406", recalcule=False, affichage={"niveau": "En partie", "mention": "", "ouverte": True})),
       ("téléchargements sans période", "sans période", faux("CERFA 12156", usage={"texte": "1", "unite": "téléchargements", "periode": None}))]
X = copy.deepcopy(T); X["demarches"][4]["voies"].pop(); N = copy.deepcopy(T); next(d for d in N["demarches"] if "note" in d)["note"]["niveau_lu"] = "Peu ou pas"
CAS.append(("une note avec un niveau", "ni niveau ni décompte", o.erreurs(N, *REP))); CAS.append(("une voie retirée", "au lieu de 20 et 48", o.erreurs(X, *REP)))
for nom, attendu, e in CAS: dire(f"O2 cas faux vu : {nom}", any(attendu in x for x in e), e)


# Relevé simulé, construit pour donner exactement le relevé déjà écrit ; champs factices, empreintes lues alignées dessus.
B = copy.deepcopy(T); F = {}; SL = {}; DE = {}; CE = {}; JOUR, JC = "2030-01-01", "2030-01-02"
for v in o.voies(B):
    if v["type"] == "Démarche Numérique":
        n = o.numero(v); p = v["territoire"]["preuve"]; r = v["releve"]; F[n] = [n, [["Text", f"Nom {n}", 1], ["Explication", "aide", 0]]]; v["empreinte_lue"] = o.empreinte(F[n][1])
        c = {"organisme": r["organisme"], "service": "", "siret": "", **({p["champ"]: p["texte"]} if p["champ"] in ("organisme", "service", "siret") else {})}
        SL[n] = [n, "publiee", "", 7, c["siret"], c["organisme"], "", "", r["titre"], c["service"]]; DE[n] = [n, {"description": p["texte"]}]
    elif v["type"] == "PDF ou papier": CE[v["identifiant"][6:]] = {"ID": v["empreinte_lue"], "Titre": v["releve"]["titre"]}
def releve(slim=None, champs=None, details=None, cerfas=None, jc=JC, base=None):
    X = copy.deepcopy(B if base is None else base); return X, o.relever(X, {**SL, **(slim or {})}, {**F, **(champs or {})}, {**DE, **(details or {})}, JOUR, {**CE, **(cerfas or {})}, jc)
B, _ = releve()   # relevé de départ aligné sur ces champs factices
X, a = releve(); dire("O3 rien n'a changé : aucune alerte, dossiers relus", not a and voie(X, "DN-127984")["releve"]["dossiers"] == 7, a)
Y, a2 = releve(base=X); dire("O4 relevé relancé : rien de plus", X == Y and not a2, a2)
EDITORIAL = ("type", "identifiant", "voie", "lien", "niveau_lu", "donnees_reutilisees", "constat", "motif", "piste", "champs", "date_lecture", "empreinte_lue", "territoire")
def attendu(nom, i, niveau, mention, ouverte, mot, **k):
    X, a = releve(**k); v = voie(X, i); A = v["affichage"]
    garde = all(x.get(c) == y.get(c) for x, y in zip(o.voies(X), o.voies(B)) for c in EDITORIAL)
    dire(f"O3 {nom}", A == {"niveau": niveau, "mention": mention, "ouverte": ouverte} and any(i in x and mot in x for x in a) and garde and not o.erreurs(X), (A, a, garde, o.erreurs(X)[:3]))
n = 127984; ligne = lambda **k: {n: [k.get(c, x) for c, x in zip(("n", "etat", "date", "dossiers", "siret", "organisme", "type", "dep", "titre", "service"), SL[n])]}
attendu("libellé changé : « Non évalué », à relire", "DN-127984", "Non évalué", o.MODIFIE, True, "à relire", champs={n: [n, [["Text", "Autre", 1]]]})
attendu("champ devenu facultatif : à relire", "DN-127984", "Non évalué", o.MODIFIE, True, "à relire", champs={n: [n, [["Text", f"Nom {n}", 0]]]})
attendu("seule une explication change : niveau gardé, titre signalé", "DN-127984", "Peu ou pas", "", True, "change de titre", champs={n: [n, [["Text", f"Nom {n}", 1], ["Explication", "autre", 0]]]}, slim=ligne(titre="Nouveau titre"))
attendu("territoire disparu de l'export : signalé", "DN-127984", "Peu ou pas", "", True, "territoire à relire", slim=ligne(organisme="Autre mairie"))
attendu("démarche close : gardée, jamais ouverte", "DN-127984", "Peu ou pas", "Close", False, "Close", slim=ligne(etat="close"))
attendu("démarche disparue : gardée, jamais ouverte", "DN-127984", "Peu ou pas", "Close", False, "absente", slim={n: None})
attendu("nouvelle version d'un CERFA : « Peu ou pas » gardé, constat à relire", "CERFA 12156", "Peu ou pas", o.VERSION, True, "constat à relire", cerfas={"12156": {"ID": "12156*07", "Titre": "Demande de subvention"}})
attendu("démarche close et modifiée : les deux mentions", "DN-127984", "Non évalué", "Close ; " + o.MODIFIE, False, "Close", slim=ligne(etat="close"), champs={n: [n, [["Text", "Autre", 1]]]})
X, a = releve(cerfas={"12156": {"ID": "12156*05", "Titre": "x"}}, jc="2020-01-01"); dire("O3 registre CERFA plus ancien que le relevé : ignoré", not a and voie(X, "CERFA 12156")["releve"] == voie(B, "CERFA 12156")["releve"], a)
print("« Où en est une démarche ? » : tous les tests passent." if not echecs else f"{echecs} échec(s)."); sys.exit(1 if echecs else 0)
