#!/usr/bin/env python3
"""Colonne FORM de la vue « Couverture RIDA » : scripts/chiffres_rida_form.py, et sa place dans maj.py. ~3 s.

    python3 scripts/test_chiffres_rida.py

RF1 chiffres et dates égaux aux données ; RF2 cas faux : un chiffre faux, une date fausse et la date de l'introduction sont vus, et
--ecrire rend la page aux octets près ; RF3 cas faux : phrase modifiée (un chiffre de trop, valeur fixe changée), rien n'est écrit ;
RF4 données d'un mois suivant simulées (dates calculées depuis celle du jour) : seuls chiffres et dates changent, statuts et phrases gardés, écarts de plus de 5 % signalés ;
RF5 --ecrire est la dernière étape de la préparation de maj.py, avant tous les contrôles, et --check est dans les contrôles ;
RF6 la liste des écarts passe dans le rapport de mise à jour ; RF7 52 attributs ; FORM : 36 gains, 15 égalités, 1 recul ; data.gouv : 11 oui, 18 partiel, 23 non ;
RF8 formulaires_dn.json : mêmes démarches que l'index ; comptage d'un formulaire simulé ; cas faux : champ retiré du descriptif (ALERTE, rien
d'écrit), démarche absente, nombres incohérents ; l'étape passe entre l'index et la colonne.
"""
import datetime, json, re, subprocess, sys
from collections import Counter
from pathlib import Path
RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "scripts"), str(RACINE / "scripts/assistant")]
import chiffres_rida_form as C  # noqa: E402
import maj  # noqa: E402
import extraire_champs as X  # noqa: E402
import formulaires_dn as F  # noqa: E402

page = (RACINE / "explorer.html").read_text(encoding="utf-8")
V = {c: v for c, v, _ in C.calculer(RACINE)}
bloc = lambda p: json.loads(re.search(r'id="data-rida"[^>]*>(.*?)</script>', p, re.S)[1])
nb = lambda n: C.afficher("", n)
echecs = 0


def dire(cle, ok, detail, info=""):
    global echecs
    echecs += not ok
    print("OK   " if ok else "ÉCHEC", cle, detail, "" if ok else info)


neuve, ec, er = C.recalculer(page, V)
dire("RF1", not ec and not er and neuve == page, "chiffres et dates égaux aux données", f"{ec[:5]} {er[:5]}")

vus = []
for vrai, faux, cle in ((f"{nb(V['dn_candidates'])} autres ne sont que", "999 autres ne sont que", "dn_candidates"),
                        (f"lue le {C.jour(V['date_limites'])}", "lue le 3 mars 2020", "date_limites"),
                        (f"Données au {C.INTRO.search(page)[2]}", "Données au 3 mars 2020", "date_dn")):
    p = page.replace(vrai, faux, 1); n, ec, er = C.recalculer(p, V)
    vus.append(p != page and not er and [e[1] for e in ec] == [cle] and n == page)
dire("RF2", all(vus), "cas faux : chiffre, date et introduction vus, page rendue aux octets près", str(vus))

vus = []
for vrai, faux in (("409 autres" if V["dn_candidates"] == 409 else f"{nb(V['dn_candidates'])} autres", "409 autres, dont 3,"), ("ne citent que 12156 ou", "ne citent que 12157 ou")):
    p = page.replace(vrai, faux, 1); n, ec, er = C.recalculer(p, dict(V, dn_repertoire=1)); vus.append(p != page and bool(er) and n == p)
dire("RF3", all(vus), "cas faux : phrase modifiée, erreur nommée et rien d'écrit", str(vus))

# Dates simulées après aujourd'hui et après les données : le 1er et le 2 du mois suivant (« 1er » et un autre jour écrits tous deux).
apres = max([datetime.date.today()] + [datetime.date.fromisoformat(V[k]) for k in ("date_dn", "date_contacts")])
suivant = (apres.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
J = dict(V, date_dn=suivant.replace(day=2).isoformat(), dn_repertoire=V["dn_repertoire"] + 100, dila_delai=V["dila_delai"] * 2, date_contacts=suivant.isoformat())
n, ec, er = C.recalculer(page, J); a, b = bloc(page), bloc(n)
lisse = lambda t: C.JETON.sub("#", t)
memes = all({k: v for k, v in x.items() if k != "form_apport"} == {k: v for k, v in y.items() if k != "form_apport"} and lisse(x["form_apport"]) == lisse(y["form_apport"]) for x, y in zip(a, b))
forts = {e[1] for e in ec if e[4] is not None and abs(e[4]) > C.SEUIL_ECART}
dire("RF4", not er and memes and {e[1] for e in ec} == {"date_dn", "dn_repertoire", "dila_delai", "date_contacts"} and forts == {"dila_delai"}
     and f"Données au {C.jour(J['date_dn'])} (Démarche Numérique) et au " in n and C.jour(J["date_contacts"]) in n and C.jour(J["date_contacts"]).startswith("1er ") and C.recalculer(n, J)[1:] == ([], []),
     "données d'un mois suivant simulées : seuls chiffres et dates changent, puis plus rien à changer", f"{er} {forts} {memes}")

S = json.loads((RACINE / "donnees/assistant/sources.json").read_text(encoding="utf-8")); der = S["preparation"][-1]
r = subprocess.run([sys.executable, "scripts/maj.py", "--a-sec", "--observatoire", "observatoire.ods"], cwd=RACINE, capture_output=True, text=True).stdout
ie, ic, ik = r.find("chiffres_rida_form.py --ecrire"), r.find("## Contrôles"), r.find("chiffres_rida_form.py --check")
dire("RF5", der["commande"] == ["scripts/chiffres_rida_form.py", "--ecrire"] and der.get("alerte") is True and 0 < ie < ic < ik,
     "maj.py : --ecrire en fin de préparation, avant les contrôles", f"{ie} {ic} {ik}")
s = maj.alertes("colonne_rida", "ALERTE : 2 chiffres\n" + "\n".join(C.ligne(e) for e in ec))
dire("RF6", len(s) == 1 and s[0].count("\n  - ") == len(ec) and "(plus de 5 %)" in s[0], "écarts repris dans le rapport de mise à jour", str(s))
dire("RF7", len(a) == 52 and Counter(x["form_effet"] for x in a) == {"gain": 36, "égal": 15, "recul": 1} and Counter(x["data_gouv"] for x in a) == {"oui": 11, "partiel": 18, "non": 23},
     "52 attributs ; FORM 36 gains, 15 égalités, 1 recul ; data.gouv 11 oui, 18 partiel, 23 non")

ch = lambda t, o, k, e=None: {"__typename": t + "ChampDescriptor", "required": o, "conditional": k, **({"champDescriptors": e} if e else {})}
form = [ch("HeaderSection", False, True), ch("Text", True, False), ch("Repetition", False, True, [ch("Text", True, False), ch("PieceJustificative", True, True)]), ch("PieceJustificative", False, True), ch("PieceJustificative", True, False)]
bon = {"jdma": "12", "tags": ["Santé"], "conditions": X.conditions(form)}; ids = F.index(); T = json.loads(F.FICHIER.read_text(encoding="utf-8"))
comptes = X.conditions(form) == [1, 3, 2, 3, 2, 1] and X.conditions([{"__typename": "TextChampDescriptor", "required": True}]) is None
t1, a1 = F.construire({1: bon}, [1], "2030-01-01"); faux = [F.construire({1: dict(bon, conditions=None)}, [1], ""), F.construire({1: {k: v for k, v in bon.items() if k != "jdma"}}, [1], ""), F.construire({1: bon}, [1, 2], "")]
mauvais = json.loads(json.dumps(t1)); mauvais["demarches"]["DN-1"][2] = 9
ordre = [x["id"] for x in S["preparation"]]
dire("RF8", not F.erreurs(T, ids) and comptes and not a1 and t1["demarches"]["DN-1"] == ["12", [0], 1, 3, 2, 3, 2, 1] and all(t is None and len(x) == 1 for t, x in faux) and F.erreurs(mauvais, [1]) and F.erreurs(t1, [1, 2])
     and ordre.index("index") < ordre.index("formulaires_dn") < ordre.index("colonne_rida"), "formulaires_dn.json égal à l'index ; comptage simulé ; cas faux vus", str((F.erreurs(T, ids)[:3], comptes, a1, faux)))
sys.exit(1 if echecs else 0)
