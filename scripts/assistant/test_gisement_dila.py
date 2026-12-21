#!/usr/bin/env python3
"""Tests du gisement DILA (scripts/assistant/gisement_dila.py), avec leurs cas faux. Sans l'export de la DILA : les ressources
de test sont écrites dans un dossier temporaire ; le fichier committé est contrôlé tel quel.

    G1  une valeur de PivotLocal hors des 71 relevées : gardée telle quelle et signalée (ALERTE), jamais rapprochée d'une autre
    G2  NbEtapes : seul « N étape(s) » donne un nombre ; fourchette, conditionnel, texte sans chiffre gardent leur texte
    G3  règle du silence : une formulation hors de la liste fermée ne donne rien, même si elle ressemble à une règle
    G4  aucune donnée de contact dans la sortie : OuSAdresser et OuSAdresserSupport jamais lus, et un numéro ou une adresse
        électronique écrits dans une balise lue sont masqués
    G5  Cout : classement par la liste fermée ; hors liste, aucun classement
    G6  --check : identique sur le fichier produit, différent dès qu'un octet change
    G7  fichier committé : forme, nombres, classes, phrases du silence, PivotLocal dans la liste, aucune donnée de contact
"""
import json, subprocess, sys, tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts" / "assistant")); sys.path.insert(0, str(RACINE / "scripts"))
import gisement_dila as G  # noqa: E402
from retirer_contacts import masquer_donnees, compter  # noqa: E402

echecs = []


def verifie(nom, ok, detail=""):
    print(("ok     " if ok else "ÉCHEC  ") + nom + ("" if ok else f"\n       {detail}"))
    if not ok: echecs.append(nom)


# Données de contact construites à l'exécution, pour que ce fichier n'en contienne pas lui-même.
TEL = "0" + "1 4" + "2 75 80 00"
MEL = "accueil" + "@" + "mairie-test.fr"


def xml(r, corps, ty="Formulaire"):
    return (f'<?xml version="1.0" encoding="UTF-8"?><Publication ID="{r}"><dc:title>T</dc:title>'
            f'<ServiceComplementaire type="{ty}" ID="{r}">{corps}</ServiceComplementaire></Publication>')


CAS = {
    "R1": "<PivotLocal>mairie</PivotLocal><PivotLocal>pivot_inconnu</PivotLocal><NbEtapes>3 étapes</NbEtapes>",
    "R2": "<NbEtapes>3 ou 4 étapes</NbEtapes><Cout>Service gratuit</Cout>",
    "R3": "<NbEtapes>Variable selon votre situation</NbEtapes><Cout>Variable selon la commune</Cout>",
    "R4": "<NbEtapes>5 étapes si la requête est faite avec le formulaire, 12 étapes si la requête est faite sur papier libre</NbEtapes>"
          "<Cout>Timbre fiscal de 50 €</Cout>",
    "R5": "<Delai><Paragraphe>Le délai est de 2 mois. Passé ce délai, votre dossier est annulé.</Paragraphe></Delai>"
          "<Cout>Gratuit, à l’exception des frais d’affranchissement</Cout>",
    "R6": "<Delai><Paragraphe>Le silence gardé par l'administration pendant 2 mois vaut acceptation.</Paragraphe></Delai>",
    "R7": "<Delai><Paragraphe>Le délai d'instruction est de 2 mois. En l'absence de réponse dans ce délai, votre demande est acceptée.</Paragraphe></Delai>",
    "R8": f"<OuSAdresser><Titre>Mairie</Titre><Complement>{MEL}</Complement><Texte>{TEL}</Texte></OuSAdresser>"
          f"<OuSAdresserSupport><Texte>{TEL} {MEL}</Texte></OuSAdresserSupport>"
          f"<Calendrier><Paragraphe>Appeler le {TEL} ou écrire à {MEL}</Paragraphe></Calendrier>",
    "R9": "<Delai><Paragraphe>L’absence de réponse dans le délai de 2 mois vaut décision de rejet.</Paragraphe></Delai>",
}

with tempfile.TemporaryDirectory() as t:
    carto = Path(t)
    d = carto / "dila" / "raw" / "extracted_part"; d.mkdir(parents=True)
    for r, c in CAS.items(): (d / f"{r}.xml").write_text(xml(r, c), encoding="utf-8")
    (carto / "dila" / "export_dila.json").write_text(json.dumps({"particuliers": {"date": "2026-12-08"}}))
    doc, inconnus = G.produire(str(carto))
    R = doc["ressources"]
    sortie = carto / "gisement.json"
    p = subprocess.run([sys.executable, str(RACINE / "scripts/assistant/gisement_dila.py"), "--carto", str(carto), "--sortie", str(sortie)],
                       capture_output=True, text=True)
    chk = subprocess.run([sys.executable, str(RACINE / "scripts/assistant/gisement_dila.py"), "--carto", str(carto), "--sortie", str(sortie), "--check"],
                         capture_output=True, text=True)
    sortie.write_text(sortie.read_text(encoding="utf-8").replace('"mairie"', '"mairie "'), encoding="utf-8")
    chk2 = subprocess.run([sys.executable, str(RACINE / "scripts/assistant/gisement_dila.py"), "--carto", str(carto), "--sortie", str(sortie), "--check"],
                          capture_output=True, text=True)

verifie("G1 PivotLocal hors liste : gardé tel quel, signalé en ALERTE (sortie standard, reprise par maj.py), la valeur connue reste",
        R["R1"]["pivot"] == ["mairie", "pivot_inconnu"] and inconnus == {"pivot_inconnu": 1}
        and "ALERTE" in p.stdout and "pivot_inconnu" in p.stdout, str((R["R1"], inconnus, p.stdout)))
verifie("G2 NbEtapes : « 3 étapes » donne 3 ; fourchette, texte sans chiffre et conditionnel ne donnent pas de nombre",
        R["R1"]["etapes"] == {"n": 3}
        and R["R2"]["etapes"] == {"texte": "3 ou 4 étapes", "forme": "fourchette"}
        and R["R3"]["etapes"] == {"texte": "Variable selon votre situation", "forme": "sans_chiffre"}
        and R["R4"]["etapes"]["forme"] == "conditionnel" and "n" not in R["R4"]["etapes"], json.dumps({r: R[r].get("etapes") for r in R}, ensure_ascii=False))
verifie("G3 silence : « passé ce délai, dossier annulé » et « le silence gardé vaut acceptation » (hors liste) ne donnent rien ; "
        "les deux formulations de la liste donnent accord et refus, avec leur phrase d'origine",
        "silence" not in R["R5"]["delai"] and "silence" not in R["R6"]["delai"]
        and R["R7"]["delai"]["silence"] == "accord" and R["R7"]["delai"]["silence_phrases"] == ["En l'absence de réponse dans ce délai, votre demande est acceptée."]
        and R["R9"]["delai"]["silence"] == "refus", json.dumps({r: R[r].get("delai") for r in ("R5", "R6", "R7", "R9")}, ensure_ascii=False))
s = json.dumps(doc, ensure_ascii=False)
verifie("G4 contacts : rien d'OuSAdresser ni d'OuSAdresserSupport ; numéro et adresse du Calendrier masqués ; retirer_contacts n'en compte aucun",
        TEL not in s and MEL not in s and "Mairie" not in s and compter(s) == 0
        and "retiré" in R["R8"]["calendrier"] and "retirée" in R["R8"]["calendrier"], str(R.get("R8")))
verifie("G5 Cout : gratuit, variable, montant par la liste ; « gratuit, à l’exception… » non classé (jamais deviné)",
        (R["R2"]["cout"]["classe"], R["R3"]["cout"]["classe"], R["R4"]["cout"]["classe"], R["R5"]["cout"]["classe"]) == ("gratuit", "variable", "montant", None),
        json.dumps({r: R[r].get("cout") for r in R}, ensure_ascii=False))
verifie("G6 --check : IDENTIQUE sur le fichier produit (code 0), DIFFÉRENT après un octet changé (code 1)",
        p.returncode == 0 and chk.returncode == 0 and "IDENTIQUE" in chk.stdout and chk2.returncode == 1 and "DIFFÉRENT" in chk2.stdout,
        str((p.returncode, chk.stdout, chk2.stdout)))

# G7 fichier committé
f = RACINE / "donnees" / "assistant" / "gisement_dila.json"
D = json.loads(f.read_text(encoding="utf-8"))
RR = D["ressources"]
pb = []
for r, e in RR.items():
    if not set(e) <= {"type", "cerfa", "pivot", "etapes", "cout", "delai", "calendrier", "recours"}: pb.append(f"{r} clés {sorted(e)}")
    for v in e.get("pivot", []):
        if v not in G.PIVOTS: pb.append(f"{r} pivot {v}")
    et = e.get("etapes")
    if et and not (set(et) == {"n"} and isinstance(et["n"], int) or set(et) == {"texte", "forme"} and not G.ETAPES_NOMBRE.match(G.plat(et["texte"]))):
        pb.append(f"{r} etapes {et}")
    if "cout" in e and e["cout"]["classe"] not in ("gratuit", "montant", "variable", None): pb.append(f"{r} cout {e['cout']}")
    dl = e.get("delai") or {}
    for ph in dl.get("silence_phrases", []):
        if not any(m.search(G.plat(ph)) for _, m in G.SILENCE) or ph not in dl["texte"]: pb.append(f"{r} phrase {ph}")
    if dl.get("silence") and not dl.get("silence_phrases"): pb.append(f"{r} silence sans phrase")
verifie(f"G7 fichier committé ({len(RR)} ressources) : clés connues, pivots dans la liste, nombres d'étapes seulement pour « N étapes », "
        "classes de coût connues, chaque règle du silence portée par une phrase de la liste citée du texte",
        not pb and len(RR) > 0, "; ".join(pb[:10]))
verifie("G7 bis fichier committé : aucune donnée de contact (masquer_donnees ne change rien), aucune trace d'OuSAdresser",
        masquer_donnees(D) == D and "OuSAdresser" not in json.dumps(D["ressources"]), "")

print("Gisement DILA : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
