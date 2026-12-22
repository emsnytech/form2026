#!/usr/bin/env python3
"""Tests de la règle casier judiciaire (scripts/pj_casier.py) sur des libellés réels de pièces justificatives
de Démarche Numérique (open data), avec un cas faux vu en échec pour chaque catégorie.

    python3 scripts/test_pj_casier.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pj_casier import categorie  # noqa: E402

CAS = {
    # Les sept libellés les plus fréquents (tableau du 22 décembre 2026) : retenus.
    "Extrait du bulletin n°3 du casier judiciaire du représentant légal :": "retenu",
    "Bulletin n°3 du casier judiciaire daté de moins de 3 mois": "retenu",
    "Casier judiciaire du déclarant": "retenu",
    "Casier judiciaire": "retenu",
    "Bulletin n°3 du casier judiciaire": "retenu",
    "Casier judiciaire du directeur": "retenu",
    "Extrait n°3 du casier judiciaire": "retenu",
    # Autres formes retenues.
    "Extrait de casier judiciaire": "retenu",
    "Casier judiciaire B3": "retenu",
    "Extrait du casier judiciaire (B3)": "retenu",
    "Bulletin numero 3 du casier judiciaire pour chacune des personnes participants à la manifestation": "retenu",
    "Extrait casier judiciaire datant de moins de 3 mois": "retenu",
    "Extrait du casier judiciaire (-3mois)": "retenu",
    "Casiers judiciaires des enseignants": "retenu",
    "Original du bulletin du casier judiciaire du directeur": "retenu",
    # N° 2 et n° 3 cités ensemble : retenu (le n° 3 est demandé). Exemple de l'éditeur (construit).
    "Bulletin n° 3 du casier judiciaire (et non n° 2)": "retenu",
    "2° Extrait de casier judiciaire (bulletin n° 3)": "retenu",  # « 2° » : numéro de la liste, pas le bulletin
    # N° 2 seul : anomalie listée à part.
    "Bulletin n°2 du casier judiciaire": "b2_seul",
    "extrait casier judiciaire N°2": "b2_seul",
    "Insérer ici l'extrait de casier judiciaire n°B2.": "b2_seul",
    "L.04 - Extrait N° 2 du casier judiciaire": "b2_seul",
    "Extrait du bulletin n°2 du casier judiciaire datant de moins de trois mois": "b2_seul",
    "Extrait du bulletin n°2 du casier judiciaire datant de moins de 3 mois ou pour les personnes ne possédant pas la nationalité française, un extrait de casier judiciaire": "b2_seul",
    # Casier étranger seul : listé à part ; français ou étranger : retenu.
    "Casier judiciaire étranger": "etranger",
    "Document de son pays  d’origine équivalent au bulletin n°3 du casier judiciaire": "etranger",
    "Si vous résidez hors de France, un extrait du casier judiciaire ou pièce équivalente du pays dont est ressortissant le demandeur": "etranger",
    "Honorabilite professionnelle (équivalent du casier judiciaire national le cas échéant)": "etranger",
    "Si vous ne possédez pas la nationalité française, un extrait de casier judiciaire ou un document équivalent datant de moins de trois mois": "etranger",
    "2.10. Extrait de casier judiciaire ou document équivalent de moins de 3 mois pour les personnes de nationalité hors UE(i)": "etranger",
    # Construits (aucun libellé réel de pièce de cette forme dans la base) :
    "Extrait de casier judiciaire français ou étranger de moins de 3 mois": "retenu",
    "Extrait de casier judiciaire ou document équivalent de moins de 3 mois": "retenu",
    # Attestation ou déclaration sur l'honneur : listée à part. Construits : aucun libellé réel de pièce
    # justificative de cette forme dans la base de septembre ni dans l'export du 22 décembre.
    "Attestation sur l'honneur de casier judiciaire vierge": "honneur",
    "Déclaration sur l'honneur : casier judiciaire": "honneur",
    # Formulaire de demande d'extrait : listé à part.
    "Formulaire de demande d'extrait de casier judiciaire": "formulaire_demande",
    # Fautes de frappe et formes courtes (ajustement du 22 décembre 2026), libellés réels.
    "9 . Extrait du casier judicaire": "retenu",
    "Joindre un extrait de casier": "retenu",
    "Extrait judiciaire B3 des intervenants": "retenu",
    "Casier judicaire étranger": "etranger",
    "Bulletin n°2 du casier judiciare": "b2_seul",
    # Casier français demandé, équivalent prévu pour les étrangers : retenu (exemples de l'éditeur).
    "Extrait de casier judiciaire (ou équivalent pour les étrangers)": "retenu",
    "Bulletin n°3 du casier judiciaire ; pour les ressortissants étrangers, document équivalent du pays d'origine": "retenu",
    "Casier judiciaire B3 français et étranger": "retenu",
    # Extrait ou attestation, extrait et attestation : retenu ; attestation seule : à part (exemples de l'éditeur).
    "Extrait de casier judiciaire ou attestation sur l'honneur": "retenu",
    "Extrait de casier judiciaire et attestation sur l'honneur": "retenu",
    # Rang de pièce, pas bulletin n° 2 (exemples de l'éditeur, cas faux mesurés sur la première règle).
    "Extrait de casier judiciaire (pièce n°2)": "retenu",
    "Casier judiciaire (bulletin n°3) - annexe n°2": "retenu",
    "Pièce n°3 : bulletin n°2 du casier judiciaire": "b2_seul",  # construit : rang n°3, bulletin n°2
    # Hors règle : ni « casier judiciaire », ni n° 3 / B3 avec « casier » ; jamais le casier viticole.
    "Extrait du casier viticole informatisé": None,  # construit : « extrait de casier » sans « judiciaire »
    "Nouvel(le) apprenant(e) : bulletin n°3 de l'année précédente": None,  # bulletin scolaire (faux positif vu)
    "Fiche Casier Viticole Informatisé (CVI)": None,
    "Attestation de réussite de la formation - Arme d'épaule et arme de poing - B3": None,
    "B-3 - Attestation d'habilitation électrique": None,
    "Situation judiciaire de la personne exerçant la fonction de direction de l'organisme": None,
    "Bulletin judiciaire": None,
}


def main():
    faux = [(l, attendu, categorie(l)) for l, attendu in CAS.items() if categorie(l) != attendu]
    for l, attendu, obtenu in faux:
        print(f"ÉCHEC  {l!r} : attendu {attendu}, obtenu {obtenu}")
    if faux:
        sys.exit(1)
    print(f"OK      règle casier : {len(CAS)} libellés classés comme attendu (réels, sauf ceux marqués « construits »)")


if __name__ == "__main__":
    main()
