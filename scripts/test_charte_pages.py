#!/usr/bin/env python3
"""Charte FORM 2026 (13 décembre 2026) sur TOUTES les pages HTML du dépôt (décision du 22 décembre 2026).

    python3 scripts/test_charte_pages.py            # contrôle
    python3 scripts/test_charte_pages.py --mesure   # écart mesuré page par page (pour tenir l'inventaire)

scripts/assistant/test_charte.py ne regarde que les pages qui lient commun.css (boutons) et la page « Où faire sa
démarche » (couleurs). Ce contrôle couvre toutes les pages, en trois groupes :

- STRICTES : la charte s'applique. Jetons --paper, --surface, --ink, --accent du premier :root égaux à ceux de
  commun.css (un jeton absent et jamais employé n'est pas un écart ; absent mais employé, si) ; famille unique Arial (toute famille déclarée est Arial, Helvetica, Liberation Sans, sans-serif, inherit ou
  une variable qui vaut cela) ; aucune police chargée (ni Google Fonts, ni @font-face, ni hôte tiers) ; tout autre jeton
  du premier :root est un jeton de commun.css avec la même valeur, ou un ajout déclaré dans EXCEPTIONS_PAGES (nom,
  raison, date), et lui seul.
- INVENTAIRE : pages hors charte constatées le 22 décembre 2026, chacune avec son écart MESURÉ (accent constaté,
  polices chargées, autres écarts) et le fait qu'elle soit atteignable depuis index.html (publiée et lue) ou interne.
  Le contrôle échoue si l'écart d'une page s'aggrave (nouvel écart, nouvelle police, autre accent), et si une page de
  l'inventaire devient conforme sans en être retirée (inventaire périmé, comme N4 pour le noindex).
- Toute page nouvelle doit être stricte et conforme, ou inscrite à l'inventaire : aucune page n'échappe au contrôle.
  « Page » = tout fichier .html suivi par git, avec ou sans <!doctype> ni <html> (jusqu'au 23 décembre 2026, les fichiers
  sans l'un ni l'autre étaient ignorés : explorer.html et les deux gabarits des fiches ministères échappaient au contrôle).

Le thème sombre n'est pas évalué (la charte n'en a pas) ; il est seulement relevé dans la mesure.
Cas faux (vus en échec à chaque lancement) : un --accent changé d'un chiffre (le jeton est nommé), un jeton ajouté hors
liste, une police Google Fonts, une entrée d'inventaire sans page, une page nouvelle non listée, une page de l'inventaire qui
s'aggrave, une page de l'inventaire devenue conforme, un jeton de la charte employé mais absent, un fichier .html suivi sans
<!doctype> ni <html> et hors charte (dépôt git temporaire), une exception de cible périmée, une série de données liée à --warn.

Cibles : EXCEPTIONS_CIBLES nomme les cibles de moins de 44 px gardées par décision (page, sélecteur, raison, date) ; une
exception périmée fait échouer le contrôle (CP13), sur le modèle de l'exception noindex de DÉMAT'IA (test_noindex.py, N4).
Séries de données : les jetons de SERIES (--serie-cout) sont des jetons de charte, déclarés dans commun.css avec une valeur
propre (CP15) : la série « coût » a la même couleur que --warn, sans en dépendre.
"""
import json, re, subprocess, sys
from collections import deque
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
JETONS = ("paper", "surface", "ink", "accent")
FAMILLES_CHARTE = {"arial", "helvetica", "liberation sans", "sans-serif", "inherit"}

STRICTES = ["dematia/index.html", "trouver-sa-demarche.html", "trouver-sa-demarche-comment.html",
            "index.html", "publications.html",  # accueil et publications : lot 1, 23 décembre 2026
            "simulateur-gains-dematerialisation.html", "compteur-roi.html", "cadrage-dematerialisation.html",  # outils : lot 2
            "comparer-cadre-fonctionnel.html", "agent-public.html", "atelier-lego.html", "note/index.html",
            "explorer.html",  # lot 6, 23 décembre 2026
            "indicateurs-services-en-ligne.html", "instances-ds.html", "matrice-gains-ftap.html", "obligations-sva/index.html",  # analyses : lot 3, 24 décembre 2026
            "collectivites/index.html", "collectivites/etat-demande.html", "collectivites/etat-demande-imprimable.html",
            # fiches ministères : lot 4, 24 décembre 2026 (gabarits, puis pages régénérées par rejouer.sh)
            "donnees/fiches-ministeres/methode/fiche/gabarit_fiche.html",
            "donnees/fiches-ministeres/methode/fiche/gabarit_index.html",
            "donnees/fiches-ministeres/methode/fiche/gabarit_justice.html",
            "fiches-ministeres/index.html", "fiches-ministeres/education.html", "fiches-ministeres/justice.html", "fiches-ministeres/interieur.html",
            "gains-par-organisme.html",  # sortie de l'explorateur, conforme dès sa création (navigation, PR A, 25 décembre 2026)
            # données et méthode : lot 5, 24 décembre 2026 (pages à la main ; index de la méthode des fiches écrit par integrer_fiches.py)
            "donnees/index.html",
            "donnees/collectivites/index.html",
            "donnees/collectivites/methode/index.html",
            "donnees/fiches-ministeres/methode/index.html",
            "donnees/obligations-sva/index.html",
            "donnees/obligations-sva/methode/index.html",
            "donnees/obligations-sva/methode-outillage/index.html"]
_ACC = "couleurs d'accessibilité et de vigilance gardées par décision du 13 décembre 2026 (EXCEPTIONS de scripts/assistant/test_charte.py)"

# Ajouts à la charte déclarés, page par page : jeton → raison et date. Rien d'autre n'est accepté.
EXCEPTIONS_PAGES = {
    # Lot 4 (24 décembre 2026) : fiches ministères, couleurs qui codent une donnée (D3, à valider).
    "donnees/fiches-ministeres/methode/fiche/gabarit_fiche.html": {
        "q0": "carte des émetteurs, niveau 0 sur 0 à 5 (aucun émetteur), du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q1": "carte des émetteurs, niveau 1 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q2": "carte des émetteurs, niveau 2 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q3": "carte des émetteurs, niveau 3 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q4": "carte des émetteurs, niveau 4 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q5": "carte des émetteurs, niveau 5 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "serie-1": "série 1 des graphiques (nouveaux usages, zone Éducation nationale, autres démarches, RDV Solidarités), teinte de l'ancien --admin ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-2": "série 2 des graphiques (reconductions, zone Jeunesse et sports, listes d'aptitude) et plages de champs, teinte de l'ancien ambre --accent ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-3": "série 3 des graphiques (RDV Service Public), teinte de l'ancien --usager ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-4": "série 4 des graphiques, gris #6b7280 (4,83:1 ; #9ca3af avant la PR finale de la charte) ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
    },
    "fiches-ministeres/education.html": {
        "q0": "carte des émetteurs, niveau 0 sur 0 à 5 (aucun émetteur), du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q1": "carte des émetteurs, niveau 1 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q2": "carte des émetteurs, niveau 2 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q3": "carte des émetteurs, niveau 3 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q4": "carte des émetteurs, niveau 4 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q5": "carte des émetteurs, niveau 5 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "serie-1": "série 1 des graphiques (nouveaux usages, zone Éducation nationale, autres démarches, RDV Solidarités), teinte de l'ancien --admin ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-2": "série 2 des graphiques (reconductions, zone Jeunesse et sports, listes d'aptitude) et plages de champs, teinte de l'ancien ambre --accent ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-3": "série 3 des graphiques (RDV Service Public), teinte de l'ancien --usager ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-4": "série 4 des graphiques, gris #6b7280 (4,83:1 ; #9ca3af avant la PR finale de la charte) ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
    },
    "fiches-ministeres/justice.html": {
        "q0": "carte des émetteurs, niveau 0 sur 0 à 5 (aucun émetteur), du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q1": "carte des émetteurs, niveau 1 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q2": "carte des émetteurs, niveau 2 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q3": "carte des émetteurs, niveau 3 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q4": "carte des émetteurs, niveau 4 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q5": "carte des émetteurs, niveau 5 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "serie-1": "série 1 des graphiques (nouveaux usages, zone Éducation nationale, autres démarches, RDV Solidarités), teinte de l'ancien --admin ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-2": "série 2 des graphiques (reconductions, zone Jeunesse et sports, listes d'aptitude) et plages de champs, teinte de l'ancien ambre --accent ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-3": "série 3 des graphiques (RDV Service Public), teinte de l'ancien --usager ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-4": "série 4 des graphiques, gris #6b7280 (4,83:1 ; #9ca3af avant la PR finale de la charte) ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
    },
    "fiches-ministeres/interieur.html": {
        "q0": "carte des émetteurs, niveau 0 sur 0 à 5 (aucun émetteur), du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q1": "carte des émetteurs, niveau 1 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q2": "carte des émetteurs, niveau 2 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q3": "carte des émetteurs, niveau 3 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q4": "carte des émetteurs, niveau 4 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "q5": "carte des émetteurs, niveau 5 sur 0 à 5, du clair au foncé : la teinte code une valeur (D3, lot 4, validée le 24 décembre 2026)",
        "serie-1": "série 1 des graphiques (nouveaux usages, zone Éducation nationale, autres démarches, RDV Solidarités), teinte de l'ancien --admin ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-2": "série 2 des graphiques (reconductions, zone Jeunesse et sports, listes d'aptitude) et plages de champs, teinte de l'ancien ambre --accent ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-3": "série 3 des graphiques (RDV Service Public), teinte de l'ancien --usager ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
        "serie-4": "série 4 des graphiques, gris #6b7280 (4,83:1 ; #9ca3af avant la PR finale de la charte) ; un jeton propre par série, aucun jeton de sens (D3, lot 4, validée le 24 décembre 2026)",
    },
    # Lot 3 (24 décembre 2026) : couleurs qui codent une donnée (D3).
    "indicateurs-services-en-ligne.html": {
        "ok": "légende de la matrice et de la fraîcheur : publié régulièrement, moins de 3 mois (vert, pastille pleine) ; décision du 24 décembre 2026",
        "part": "légende de la matrice et de la fraîcheur : partiel, 3 à 12 mois (orange, pastille à moitié pleine) ; décision du 24 décembre 2026",
        "ko": "légende de la matrice et de la fraîcheur : non publié, plus de 12 mois (rouge, anneau vide) ; décision du 24 décembre 2026",
        "na": "légende de la matrice : sans objet (trait gris) ; décision du 24 décembre 2026",
    },
    "instances-ds.html": {
        "serie-national": "série de l'instance Démarche Numérique (national), teinte de l'ancien --admin : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-polynesie": "série de l'instance Mes-Démarches (Polynésie), teinte de l'ancien --min : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-adullact": "série de l'instance ADULLACT, teinte de l'ancien --usager : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-sociaux": "série de l'instance Démarches Sociales, teinte de l'ancien ambre --accent : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-armees": "série de l'instance Armées, teinte de l'ancien --violet : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-caledonie": "série de l'instance Nouvelle-Calédonie, gris ardoise (l'ancien --bad, couleur de sens, écarté) : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
        "serie-hdf": "série de l'instance Hauts-de-France, teinte de l'ancien --rose : barres, cartes et légende ; un jeton propre par instance, aucun jeton de sens (décision du 24 décembre 2026)",
    },
    "matrice-gains-ftap.html": {
        "h0": "dégradé de la matrice (temps), h0 : la teinte code la valeur de la case, du clair au foncé (décision du 24 décembre 2026, ordre gardé)",
        "h1": "dégradé de la matrice (temps), h1 : la teinte code la valeur de la case, du clair au foncé (décision du 24 décembre 2026, ordre gardé)",
        "h2": "dégradé de la matrice (temps), h2 : la teinte code la valeur de la case, du clair au foncé (décision du 24 décembre 2026, ordre gardé)",
        "g0": "dégradé de la matrice (gain), g0 : la teinte code la valeur de la case, du clair au foncé (décision du 24 décembre 2026, ordre gardé)",
        "g1": "dégradé de la matrice (gain), g1 : la teinte code la valeur de la case, du clair au foncé (décision du 24 décembre 2026, ordre gardé)",
    },
    "collectivites/index.html": {
        "q1": "montants attribués, sous la part instruite en --admin : bleu clair du dégradé d'origine, seul niveau employé (q0 et q2 à q5 retirés, décision du 24 décembre 2026)",
    },
    "collectivites/etat-demande.html": {
        "q1": "montants attribués, sous la part instruite en --admin : bleu clair du dégradé d'origine, seul niveau employé (q0 et q2 à q5 retirés, décision du 24 décembre 2026)",
    },
    "collectivites/etat-demande-imprimable.html": {
        "q1": "montants attribués, sous la part instruite en --admin : bleu clair du dégradé d'origine, seul niveau employé (q0 et q2 à q5 retirés, décision du 24 décembre 2026)",
    },
    "trouver-sa-demarche.html": {k: _ACC for k in ("acc-tc", "acc-pc", "acc-nc", "vig")},
    "trouver-sa-demarche-comment.html": {k: _ACC for k in ("acc-tc", "acc-pc", "acc-nc", "vig")},
    # Lot 2 (23 décembre 2026) : couleurs qui codent une donnée, gardées au cas par cas (décision D3), soumises à validation.
    "atelier-lego.html": {
        **{f"b{i}": "couleur de la couche n° " + str(i) + " de l'atelier (brique, palette et légende) : distingue les couches empilées ; 23 décembre 2026" for i in range(1, 10)},
        "dn": "brique Démarche Numérique, socle de l'empilement : distincte des neuf couches ; 23 décembre 2026",
        "stud": "relief des tenons des briques (blanc translucide) : propre à la métaphore Lego ; 23 décembre 2026",
    },
    # Lot 6 (23 décembre 2026) : gammes d'onglets, de statuts et de publics de l'explorateur, qui codent une donnée (D3, soumises
    # à validation) ; 13 couleurs foncées au plus juste pour 4,5:1 en texte sur leur fond doux (rapport du lot 6).
    "explorer.html": {
        "tab-simulateur": "onglet « simulateur » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-overview": "onglet « overview » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-overview-soft": "onglet « overview » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-demarches": "onglet « demarches » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-demarches-soft": "onglet « demarches » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-donnees": "onglet « donnees » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-donnees-soft": "onglet « donnees » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-pj": "onglet « pj » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-pj-soft": "onglet « pj » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-evenement": "onglet « evenement » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-evenement-soft": "onglet « evenement » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-dila": "onglet « dila » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-dila-soft": "onglet « dila » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-essentielles": "onglet « essentielles » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-essentielles-soft": "onglet « essentielles » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-toutes": "onglet « toutes » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-toutes-soft": "onglet « toutes » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-cerfa": "onglet « cerfa » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-cerfa-soft": "onglet « cerfa » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-stats": "onglet « stats » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-stats-soft": "onglet « stats » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-registre": "onglet « registre » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-registre-soft": "onglet « registre » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "tab-rida": "onglet « rida » : fond de l'onglet actif et repères de ses vues ; distingue les sources et référentiels ; 23 décembre 2026. PROVISOIRE dans la barre d'onglets : à revoir avec la consigne de navigation de l'explorateur (décision du 24 décembre 2026)",
        "tab-rida-soft": "onglet « rida » : fond doux de ses badges ; distingue les sources et référentiels ; 23 décembre 2026",
        "status-oui": "statut de donnée « oui » (badges, barres de potentiel) ; 23 décembre 2026",
        "status-oui-soft": "statut de donnée « oui » (badges, barres de potentiel) : fond doux ; 23 décembre 2026",
        "status-partiel": "statut de donnée « partiel » (badges, barres de potentiel) ; 23 décembre 2026",
        "status-partiel-soft": "statut de donnée « partiel » (badges, barres de potentiel) : fond doux ; 23 décembre 2026",
        "status-non": "statut de donnée « non » (badges, barres de potentiel) ; 23 décembre 2026",
        "status-non-soft": "statut de donnée « non » (badges, barres de potentiel) : fond doux ; 23 décembre 2026",
        "status-open_data": "statut de donnée « open_data » (badges, barres de potentiel) ; 23 décembre 2026",
        "status-open_data-soft": "statut de donnée « open_data » (badges, barres de potentiel) : fond doux ; 23 décembre 2026",
        "mode-3": "mode de dématérialisation 3 (badges) ; 23 décembre 2026",
        "mode-3-soft": "mode de dématérialisation 3 (badges) : fond doux ; 23 décembre 2026",
        "cat-particulier": "public cible « particulier » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-particulier-soft": "public cible « particulier » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-entreprise": "public cible « entreprise » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-entreprise-soft": "public cible « entreprise » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-association": "public cible « association » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-association-soft": "public cible « association » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-collectivite": "public cible « collectivite » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-collectivite-soft": "public cible « collectivite » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-agent_public": "public cible « agent_public » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-agent_public-soft": "public cible « agent_public » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-mixte": "public cible « mixte » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-mixte-soft": "public cible « mixte » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-indetermine": "public cible « indetermine » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-indetermine-soft": "public cible « indetermine » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-personne_morale": "public cible « personne_morale » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-personne_morale-soft": "public cible « personne_morale » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
        "cat-non_classe": "public cible « non_classe » (barres, pastilles, badges) ; 23 décembre 2026",
        "cat-non_classe-soft": "public cible « non_classe » (barres, pastilles, badges) : fond doux ; 23 décembre 2026",
    },
}

# Cibles de moins de 44 px gardées par décision, page par page : (page, sélecteur) → raison et date. Une exception est
# périmée (et le contrôle échoue) si la page disparaît, si le sélecteur n'a plus de règle, ou si sa règle porte désormais
# la cible à 44 px (min-height ou height ≥ 44 px, ou var(--cible-tactile)) : il faut alors la retirer d'ici.
EXCEPTIONS_CIBLES = {
    ("atelier-lego.html", ".chip"): "petits boutons des briques (répartition 100 % à 0 %, « Relier », « ✕ ») : 18 à 21 px de haut, sous les "
        "44 px de la charte et sous les 24 px de WCAG 2.5.8 (à 390 px, 12 sur 24 échouent aussi l'exception d'espacement) ; "
        "les agrandir referait la brique. Décision de l'éditeur du 23 décembre 2026 (lot 2 de la charte)",
    ("matrice-gains-ftap.html", ".ptab input"): "champs des tableaux d'hypothèses (temps par étape, coûts, gains) : 24 px de haut, "
        "le seuil de WCAG 2.5.8, sous les 44 px de la charte ; à 44 px les trois tableaux doubleraient de hauteur. "
        "Décision de l'éditeur du 24 décembre 2026 (lot 3 de la charte)",
    ("matrice-gains-ftap.html", ".drow input[type=checkbox]"): "cases « pièce » des gains déclarés : case de 24 px, dans une étiquette "
        "cliquable d'au moins 24 px (le seuil de WCAG 2.5.8), sous les 44 px de la charte. Décision de l'éditeur du 24 décembre 2026 "
        "(lot 3 de la charte)",
    ("gains-par-organisme.html", ".outil"): "liens « Simuler » et « Cadrer » de chaque ligne du tableau des démarches d'un organisme : "
        "24 px de haut, le seuil de WCAG 2.5.8, sous les 44 px de la charte, comme les .btnl des fiches (tableaux de plusieurs dizaines "
        "de lignes). Décision de l'éditeur du 25 décembre 2026 (navigation, PR A)",
    ("collectivites/index.html", ".btnl"): "liens « Simuler », « Voir le Cerfa » des tableaux de démarches : 24 px de haut, le seuil de "
        "WCAG 2.5.8, sous les 44 px de la charte ; mêmes liens que les fiches ministères. Décision de l'éditeur du 24 décembre 2026 "
        "(PR finale de la charte)",
    ("collectivites/index.html", "th.sortable"): "en-têtes de colonne triables : 33 px de haut, au-dessus des 24 px de WCAG 2.5.8, sous les 44 px de la "
        "charte. Décision de l'éditeur du 24 décembre 2026 (PR finale de la charte)",
    ("commun.css", ".liste-fichiers li>a"): "liens des listes de fichiers des pages de données et de méthode (donnees/…) : zone cliquable "
        "de 24 px au moins, sans chevauchement, sous les 44 px de la charte (liste de dizaines de fichiers, une ligne chacun) ; "
        "dans donnees/index.html (« liste-fichiers pleine »), le lien occupe toute la ligne, au-dessus de 44 px. Décision de l'éditeur "
        "du 24 décembre 2026 (PR finale de la charte)",
    ("donnees/fiches-ministeres/methode/fiche/gabarit_fiche.html", ".btnl"): "liens « Simuler », « Voir le Cerfa » des tableaux de démarches : 24 px de haut (22 avant), le seuil de "
        "WCAG 2.5.8, sous les 44 px de la charte ; à 44 px les tableaux de plusieurs centaines de lignes doubleraient. "
        "Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
    ("donnees/fiches-ministeres/methode/fiche/gabarit_fiche.html", "th.sortable"): "en-têtes de colonne triables : 33 px de haut, au-dessus des 24 px de WCAG 2.5.8, sous les 44 px de la "
        "charte. Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
    ("fiches-ministeres/education.html", ".btnl"): "liens « Simuler », « Voir le Cerfa » des tableaux de démarches : 24 px de haut (22 avant), le seuil de "
        "WCAG 2.5.8, sous les 44 px de la charte ; à 44 px les tableaux de plusieurs centaines de lignes doubleraient. "
        "Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
    ("fiches-ministeres/education.html", "th.sortable"): "en-têtes de colonne triables : 33 px de haut, au-dessus des 24 px de WCAG 2.5.8, sous les 44 px de la "
        "charte. Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
    ("fiches-ministeres/justice.html", ".btnl"): "liens « Simuler », « Voir le Cerfa » des tableaux de démarches : 24 px de haut (22 avant), le seuil de "
        "WCAG 2.5.8, sous les 44 px de la charte ; à 44 px les tableaux de plusieurs centaines de lignes doubleraient. "
        "Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
    ("fiches-ministeres/justice.html", "th.sortable"): "en-têtes de colonne triables : 33 px de haut, au-dessus des 24 px de WCAG 2.5.8, sous les 44 px de la "
        "charte. Décision de l'éditeur du 24 décembre 2026 (lot 4 de la charte ; datée dans la PR finale)",
}
# Jetons de série de données de commun.css : valeur écrite en dur, jamais un renvoi vers une couleur de sens, pour qu'un
# changement de --warn ne déplace pas la série, et inversement (décision du 23 décembre 2026).
SERIES = ("serie-cout",)

# Pages hors charte constatées le 22 décembre 2026 (python3 scripts/test_charte_pages.py --mesure). Écart mesuré :
# accent (valeur constatée, ou « absent »), polices (familles hors charte ou chargées), autres (lien commun.css absent,
# jetons hors charte, couleurs de neutres différentes), atteignable depuis index.html ou interne.
INVENTAIRE = {k: v for k, v in json.loads((Path(__file__).with_name("charte_inventaire.json")).read_text(encoding="utf-8")).items() if not k.startswith("_")}


def pages(racine=None):
    """Tout fichier .html suivi par git, page complète ou fragment : un fichier sans <!doctype> ni <html> (explorer.html,
    gabarits des fiches ministères) est publié ou recopié tel quel et reste soumis à la charte (lot 0, 23 décembre 2026)."""
    out = subprocess.run(["git", "ls-files", "-z", "*.html"], cwd=racine or RACINE, capture_output=True, text=True).stdout
    return [p for p in out.split("\0") if p.endswith(".html")]


def sans_commentaires(t):
    return re.sub(r"/\*.*?\*/", "", t, flags=re.S)


def racine(css):
    m = re.search(r":root\s*\{(.*?)\}", css, re.S)
    return dict((k, v.strip()) for k, v in re.findall(r"--([\w-]+)\s*:\s*([^;}]+)", sans_commentaires(m[1]))) if m else {}


def charte():
    return {k: v.lower() for k, v in racine((RACINE / "commun.css").read_text(encoding="utf-8")).items()}


def familles(html, jetons):
    """Familles de police déclarées dans les <style> (font-family et font), variables résolues dans le :root de la page."""
    css = sans_commentaires("\n".join(re.findall(r"<style[^>]*>(.*?)</style>", html, re.S)))
    out = set()
    def resoudre(v, profondeur=0):
        for nom in re.findall(r"var\(--([\w-]+)\)", v):
            if nom in jetons and profondeur < 3: resoudre(jetons[nom], profondeur + 1)
            elif nom == "police": pass
        v = re.sub(r"var\([^)]*\)", "", v)
        for f in v.split(","):
            f = f.strip().strip('"\'').lower()
            if f: out.add(f)
    GENERIQUES = r"(?<![\w-])(?:serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-monospace|ui-sans-serif|ui-serif|-apple-system|blinkmacsystemfont|arial|helvetica|menlo|monaco|consolas|courier|georgia|times|verdana|tahoma|inherit)(?![\w-])"
    for decl, v in re.findall(r"(font-family|font)\s*:\s*([^;}]+)", css):
        if decl == "font":
            # Raccourci (« 800 clamp(2rem,4.6vw,3.1rem)/1.15 var(--f-body) ») : les tailles ne sont pas des familles ;
            # on garde les noms entre guillemets, les variables et les familles génériques ou système connues.
            noms = re.findall(r'"([^"]+)"|\'([^\']+)\'', v)
            v = ", ".join([a or b for a, b in noms] + re.findall(r"var\(--[\w-]+\)", v) + re.findall(GENERIQUES, v, re.I))
        resoudre(v)
    for nom in ("f-body", "f-data", "police"):
        if nom in jetons: resoudre(jetons[nom])
    return out


def mesure(page, ch, atteintes):
    html = (RACINE / page).read_text(encoding="utf-8", errors="ignore")
    j = racine(html)
    lie = "commun.css" in html
    vu = {k: (j.get(k, ch[k] if lie else None) or "").lower() or None for k in JETONS}
    fam = familles(html, j)
    hors_familles = sorted(f for f in fam if f not in FAMILLES_CHARTE)
    # Aucune famille déclarée et pas de commun.css : police par défaut du navigateur (souvent à empattements).
    if not fam and not lie: hors_familles = ["aucune famille déclarée (police par défaut du navigateur)"]
    chargees = sorted(set(re.findall(r"https?://(fonts\.(?:googleapis|gstatic)\.com|use\.typekit\.net|fonts\.bunny\.net)", html))
                      | ({"@font-face"} if "@font-face" in html else set()))
    # Un alias vers un jeton de la charte (« --sym: var(--muted) ») n'ajoute aucune couleur : il n'est pas hors charte.
    alias = lambda v: re.fullmatch(r"var\(--([\w-]+)\)", v.strip()) and re.fullmatch(r"var\(--([\w-]+)\)", v.strip())[1] in ch
    ajoutes = sorted(k for k, v in j.items() if (k not in ch or ch[k] != v.lower()) and not alias(v))
    return {
        "accent": vu["accent"] or "absent",
        "neutres_differents": sorted(k for k in ("paper", "surface", "ink") if vu[k] and vu[k] != ch[k]),
        "polices_hors_charte": hors_familles,
        "polices_chargees": chargees,
        "lie_commun_css": lie,
        "theme_sombre": bool(re.search(r"prefers-color-scheme:\s*dark|data-theme=.dark", html)),
        # Jeton de la charte absent du :root mais employé (var(--x)) : la page s'appuie sur une valeur indéfinie.
        "absents_utilises": sorted(k for k in JETONS if vu[k] is None and f"var(--{k})" in html),
        "jetons_hors_charte": ajoutes,
        "atteignable": page in atteintes,
    }


def ecarts(m, page, ch):
    """Écarts à la charte d'une page mesurée (liste de chaînes), exceptions déclarées déduites."""
    e = []
    # Un jeton de la charte absent et inutilisé n'est pas un écart (rien ne s'affiche avec lui) ; absent mais employé, si.
    if m["accent"] not in (ch["accent"], "absent") or "accent" in m.get("absents_utilises", []):
        e.append(f"--accent {m['accent']} (charte {ch['accent']})")
    e += [f"--{k} employé mais non défini" for k in m.get("absents_utilises", []) if k != "accent"]
    e += [f"--{k} différent" for k in m["neutres_differents"]]
    if m["polices_hors_charte"]: e.append("polices hors charte : " + ", ".join(m["polices_hors_charte"]))
    if m["polices_chargees"]: e.append("polices chargées : " + ", ".join(m["polices_chargees"]))
    declares = EXCEPTIONS_PAGES.get(page, {})
    hors = [k for k in m["jetons_hors_charte"] if k not in declares and k not in JETONS]
    if hors: e.append("jetons hors charte non déclarés : " + ", ".join("--" + k for k in hors))
    return e


def regle(css, selecteur):
    """Corps de la première règle dont le sélecteur est exactement `selecteur`, ou None."""
    m = re.search(r"(?:^|[}\s>])" + re.escape(selecteur) + r"\s*\{([^}]*)\}", sans_commentaires(css))
    return m[1] if m else None


def cibles_perimees(exceptions, lire):
    """Exceptions de cible périmées : [(page, sélecteur, motif)]. `lire(page)` rend le HTML ou None."""
    out = []
    for (page, sel), raison in exceptions.items():
        html = lire(page)
        if html is None: out.append((page, sel, "page absente")); continue
        if not raison.strip(): out.append((page, sel, "raison vide")); continue
        corps = regle(html, sel)
        if corps is None: out.append((page, sel, "aucune règle pour ce sélecteur")); continue
        for prop, val in re.findall(r"(min-height|height)\s*:\s*([^;]+)", corps):
            px = re.fullmatch(r"\s*([\d.]+)px\s*", val)
            if "--cible-tactile" in val or (px and float(px[1]) >= 44): out.append((page, sel, f"{prop}:{val.strip()} : cible atteinte"))
    return out


# Contrastes de texte sous 4,5:1 gardés par décision : (page, sélecteur) → (déclaration attendue dans la règle, contraste, raison et
# date). Périmée si la page ou la règle disparaît, ou si la règle ne porte plus la déclaration (CP18).
EXCEPTIONS_CONTRASTE = {
    ("donnees/fiches-ministeres/methode/fiche/gabarit_fiche.html", ".map text.com-l"): ("fill:var(--ink)", "4,44:1",
        "étiquette d'une collectivité d'outre-mer sur la case q3 (#3b82f6) de la carte : aucune couleur n'y atteint 4,5:1 (blanc 3,68:1) ; "
        "--ink avec un liseré blanc. Décision de l'éditeur du 25 décembre 2026 (PR finale de la charte)"),
}


def contrastes_perimes(exceptions, lire):
    out = []
    for (page, sel), (decl, _, raison) in exceptions.items():
        t = lire(page)
        if t is None: out.append((page, sel, "page absente")); continue
        corps = regle(t, sel)
        if corps is None: out.append((page, sel, "aucune règle pour ce sélecteur")); continue
        if decl not in corps.replace(" ", ""): out.append((page, sel, f"« {decl} » absent de la règle"))
        if not raison.strip(): out.append((page, sel, "raison vide"))
    return out


# Barre de navigation (sync_nav.py) : définie une seule fois, dans commun.css (.topnav a, cible de 44 px ; PR finale de la charte,
# 24 décembre 2026). Une page ne pose que la marge et la taille du texte de sa barre (.topnav), jamais ses liens.
NAV_EXCEPTIONS = {}   # vide depuis la dernière PR de la charte (DÉMAT'IA, 25 décembre 2026)


def nav_redefinie(textes):
    """[(page, sélecteur)] : règles d'une page qui visent les liens de la barre (.topnav a…), hors NAV_EXCEPTIONS."""
    out = []
    for page, t in textes.items():
        if page in NAV_EXCEPTIONS: continue
        css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", t, re.S))
        for sel in re.findall(r"([^{}]+)\{[^{}]*\}", sans_commentaires(css)):
            if any(re.search(r"\.topnav\s+a\b", x) for x in sel.split(",")): out.append((page, sel.strip()[:60]))
    return out


# Un seul thème, clair (D1, décision du 23 décembre 2026 ; dernière page convertie le 25 décembre 2026) : aucun fichier suivi qui
# publie ou produit une page (.html, .css, .js, et les scripts .py qui écrivent des pages) ne porte de thème sombre. Les tests,
# qui en écrivent dans leurs cas faux, sont exclus (test_*.py).
SOMBRE = re.compile(r"prefers-color-scheme\s*:\s*dark|data-theme\s*=\s*[\"']?dark|color-scheme\s*:\s*(?:light\s+)?dark", re.I)


def themes_sombres(textes):
    """[(fichier, extrait)] des fichiers qui portent un thème sombre."""
    return [(f, m.group(0)) for f, t in textes.items() for m in [SOMBRE.search(t)] if m]


def series_dependantes(commun_css):
    """Jetons de série absents de commun.css ou qui renvoient à un autre jeton (var(...)) au lieu d'une valeur propre."""
    j = racine(commun_css)
    return [k for k in SERIES if not re.fullmatch(r"#[0-9a-f]{6}", (j.get(k) or ""))]


def atteignables():
    """Pages HTML atteintes depuis index.html en suivant les liens href internes (publiées et lues)."""
    vues, file = set(), deque(["index.html"])
    tous = set(pages())
    while file:
        p = file.popleft()
        if p in vues or p not in tous: continue
        vues.add(p)
        html = (RACINE / p).read_text(encoding="utf-8", errors="ignore")
        for h in re.findall(r'href\s*=\s*"([^"#?]+)', html):
            if re.match(r"[a-z]+:", h) or h.startswith("//"): continue
            cible = (Path(p).parent / h).as_posix()
            parts = []
            for x in cible.split("/"):
                if x == "..": parts and parts.pop()
                elif x not in ("", "."): parts.append(x)
            cible = "/".join(parts)
            if cible == "" or cible.endswith("/"): cible += "index.html"
            if not cible.endswith(".html") and (RACINE / cible).is_dir(): cible += "/index.html"
            if cible in tous and cible not in vues: file.append(cible)
    return vues


def controle(ps, ch, atteintes, exceptions, inventaire, stricts):
    """Échecs (liste de chaînes) pour un état donné ; sert aussi aux cas faux."""
    echecs = []
    for p in ps:
        m = mesure(p, ch, atteintes)
        e = ecarts(m, p, ch)
        if p in inventaire:
            d = inventaire[p]
            nouveaux = [x for x in e if x not in d["ecarts"]]
            if nouveaux: echecs.append(f"{p} : écart aggravé depuis l'inventaire : " + " ; ".join(nouveaux))
            if not e: echecs.append(f"{p} : conforme, à retirer de l'inventaire (entrée périmée)")
        else:
            if e: echecs.append(f"{p} : " + " ; ".join(e) + ("" if p in stricts else " (page ni stricte ni inscrite à l'inventaire)"))
            for k in exceptions.get(p, {}):
                if k not in m["jetons_hors_charte"]: echecs.append(f"{p} : exception --{k} périmée (le jeton n'est plus hors charte)")
    for p in inventaire:
        if p not in ps: echecs.append(f"{p} : dans l'inventaire mais absent du dépôt (entrée périmée)")
    return echecs


def main():
    ch = charte()
    ps = pages()
    atteintes = atteignables()
    if "--mesure" in sys.argv:
        out = {}
        for p in ps:
            if p in STRICTES: continue
            m = mesure(p, ch, atteintes)
            e = ecarts(m, p, ch)
            if e: out[p] = {"atteignable": m["atteignable"], "accent": m["accent"], "polices_chargees": m["polices_chargees"],
                            "polices_hors_charte": m["polices_hors_charte"], "lie_commun_css": m["lie_commun_css"],
                            "theme_sombre": m["theme_sombre"], "ecarts": e}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    ok = True
    def verifie(nom, cond, detail=""):
        nonlocal ok
        print(("OK      " if cond else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not cond else ""))
        ok &= cond
    conformes = [p for p in ps if p not in INVENTAIRE]
    verifie(f"CP1 {len(ps)} pages HTML : {len(conformes)} contrôlées strictement, {len(INVENTAIRE)} à l'inventaire "
            f"({sum(INVENTAIRE[p]['atteignable'] for p in INVENTAIRE)} atteignables depuis index.html, "
            f"{sum(not INVENTAIRE[p]['atteignable'] for p in INVENTAIRE)} internes)", True)
    e = controle(ps, ch, atteintes, EXCEPTIONS_PAGES, INVENTAIRE, STRICTES)
    verifie("CP2 pages strictes conformes ; inventaire ni aggravé ni périmé ; aucune page hors contrôle", not e, " | ".join(e))
    verifie("CP3 l'atteignabilité inscrite à l'inventaire est celle mesurée",
            all(INVENTAIRE[p]["atteignable"] == (p in atteintes) for p in INVENTAIRE if p in ps),
            ", ".join(p for p in INVENTAIRE if p in ps and INVENTAIRE[p]["atteignable"] != (p in atteintes)))
    # Cas faux, sur une copie de dematia/index.html servie à la place de l'original.
    vrai = (RACINE / "dematia/index.html").read_text(encoding="utf-8")
    def avec(texte, inventaire=None, stricts=STRICTES):
        orig = mesure.__globals__["RACINE"]
        tmp = Path(__file__).with_name("_cas_faux_charte")
        (tmp / "dematia").mkdir(parents=True, exist_ok=True)
        (tmp / "commun.css").write_text((RACINE / "commun.css").read_text(encoding="utf-8"), encoding="utf-8")
        (tmp / "dematia/index.html").write_text(texte, encoding="utf-8")
        mesure.__globals__["RACINE"] = tmp
        try: return controle(["dematia/index.html"], ch, {"dematia/index.html"}, EXCEPTIONS_PAGES, inventaire or {}, stricts)
        finally:
            mesure.__globals__["RACINE"] = orig
            for f in sorted(tmp.rglob("*"), reverse=True): f.unlink() if f.is_file() else f.rmdir()
            tmp.rmdir()
    racine_faux = lambda decl: vrai.replace("<style>", "<style>\n:root{" + decl + "}", 1)   # DÉMAT'IA n'a plus de :root propre
    assert "<style>" in vrai
    f1 = avec(racine_faux("--paper:#fbf9f5; --accent:#0B5D53;"))
    verifie("CP4 cas faux : --accent changé d'un chiffre échoue en nommant le jeton", any("--accent #0b5d53" in x for x in f1), str(f1))
    f2 = avec(racine_faux("--paper:#fbf9f5; --rose:#ff00aa;"))
    verifie("CP5 cas faux : un jeton ajouté hors liste échoue", any("--rose" in x for x in f2), str(f2))
    f3 = avec(vrai.replace("</head>", '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">\n<style>h2{font-family:"Inter",sans-serif}</style>\n</head>', 1))
    verifie("CP6 cas faux : une police Google Fonts échoue", any("fonts.googleapis.com" in x for x in f3) and any("inter" in x for x in f3), str(f3))
    f4 = controle([], ch, set(), EXCEPTIONS_PAGES, {"disparue.html": {"ecarts": [], "atteignable": False}}, STRICTES)
    verifie("CP7 cas faux : une entrée d'inventaire sans page échoue (périmée)", any("disparue.html" in x for x in f4), str(f4))
    fonte = vrai.replace("</head>", '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">\n</head>', 1)
    f5 = avec(fonte, stricts=[])
    verifie("CP8 cas faux : une page ni stricte ni inscrite à l'inventaire, hors charte, échoue", any("ni stricte ni inscrite" in x for x in f5), str(f5))
    f6 = avec(fonte, inventaire={"dematia/index.html": {"ecarts": [], "atteignable": True}}, stricts=[])
    verifie("CP9 cas faux : une page de l'inventaire dont l'écart s'aggrave (police chargée) échoue", any("aggravé" in x for x in f6), str(f6))
    f7 = avec(vrai, inventaire={"dematia/index.html": {"ecarts": ["--accent #b45309 (charte #0b5d52)"], "atteignable": True}}, stricts=[])
    verifie("CP10 cas faux : une page de l'inventaire devenue conforme échoue tant qu'elle n'en est pas retirée", any("périmée" in x for x in f7), str(f7))
    # sans commun.css (lien retiré, et le nom retiré du commentaire, que la mesure lit aussi), var(--paper) n'est plus défini
    f8 = avec(vrai.replace('<link rel="stylesheet" href="../commun.css">\n', "", 1).replace("commun.css", "feuille commune"))
    verifie("CP11 cas faux : un jeton de la charte employé (var(--paper)) mais absent du :root échoue", any("--paper employé mais non défini" in x for x in f8), str(f8))
    # Cas faux : un fragment .html suivi par git, sans <!doctype> ni <html>, hors charte (accent bleu, Google Fonts),
    # dans un dépôt git temporaire. pages() doit le retenir, et le contrôle échouer.
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "commun.css").write_text((RACINE / "commun.css").read_text(encoding="utf-8"), encoding="utf-8")
        (Path(d) / "fragment.html").write_text('<meta charset="utf-8">\n<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter">\n'
                                               '<style>:root{--accent:#1d4ed8}body{font-family:"Inter",sans-serif;color:var(--accent)}</style>\n<p>x</p>\n', encoding="utf-8")
        subprocess.run(["git", "init", "-q", d], check=True)
        subprocess.run(["git", "add", "fragment.html", "commun.css"], cwd=d, check=True)
        orig = mesure.__globals__["RACINE"]
        mesure.__globals__["RACINE"] = Path(d)
        try:
            vus = pages(d)
            f9 = controle(vus, ch, set(), EXCEPTIONS_PAGES, {}, STRICTES)
        finally:
            mesure.__globals__["RACINE"] = orig
    verifie("CP12 cas faux : un fichier .html suivi sans <!doctype> ni <html>, hors charte, est contrôlé et échoue",
            vus == ["fragment.html"] and any("fragment.html" in x and "--accent #1d4ed8" in x and "fonts.googleapis.com" in x for x in f9), f"{vus} {f9}")
    lire = lambda p: (RACINE / p).read_text(encoding="utf-8", errors="ignore") if (RACINE / p).exists() else None
    per = cibles_perimees(EXCEPTIONS_CIBLES, lire)
    verifie(f"CP13 {len(EXCEPTIONS_CIBLES)} exception(s) de cible nommée(s), datée(s), motivée(s), non périmée(s) : "
            + ", ".join(f"{p} {s}" for p, s in EXCEPTIONS_CIBLES), not per, str(per))
    ex = {("atelier-lego.html", ".chip"): "raison"}
    f10 = cibles_perimees(ex, lambda p: "<style>.chip{min-height:var(--cible-tactile);padding:2px 6px}</style>")
    f11 = cibles_perimees(ex, lambda p: "<style>.puce{padding:2px 6px}</style>")
    f12 = cibles_perimees(ex, lambda p: None)
    verifie("CP14 cas faux : une exception de cible périmée échoue (cible portée à 44 px, sélecteur disparu, page absente)",
            len(f10) == 1 and "cible atteinte" in f10[0][2] and len(f11) == 1 and len(f12) == 1, f"{f10} {f11} {f12}")
    commun = (RACINE / "commun.css").read_text(encoding="utf-8")
    verifie(f"CP15 jetons de série de commun.css à valeur propre, indépendants des couleurs de sens : {', '.join('--' + k for k in SERIES)}",
            not series_dependantes(commun), str(series_dependantes(commun)))
    faux = commun.replace("--serie-cout:#b45309;", "--serie-cout:var(--warn);", 1)
    verifie("CP16 cas faux : --serie-cout:var(--warn) (série liée à la vigilance) échoue", faux != commun and series_dependantes(faux) == ["serie-cout"])
    cp = contrastes_perimes(EXCEPTIONS_CONTRASTE, lire)
    verifie(f"CP18 {len(EXCEPTIONS_CONTRASTE)} exception(s) de contraste nommée(s), datée(s), motivée(s), non périmée(s) : "
            + ", ".join(f"{p} {s} ({c})" for (p, s), (_, c, _) in EXCEPTIONS_CONTRASTE.items()), not cp, str(cp))
    f18 = contrastes_perimes({("x.html", ".map text.com-l"): ("fill:var(--ink)", "4,44:1", "raison")}, lambda p: "<style>.map text.com-l{fill:var(--muted)}</style>")
    verifie("CP18 cas faux : une exception dont la règle ne porte plus la déclaration échoue", len(f18) == 1, str(f18))
    suivis = subprocess.run(["git", "ls-files", "-z", "*.html", "*.css", "*.js", "*.py"], cwd=RACINE, capture_output=True, text=True).stdout.split("\0")
    suivis = [f for f in suivis if f and not Path(f).name.startswith("test_")]
    ts = themes_sombres({f: (RACINE / f).read_text(encoding="utf-8", errors="ignore") for f in suivis if (RACINE / f).exists()})
    verifie(f"CP19 un seul thème, clair : aucun thème sombre dans les {len(suivis)} fichiers suivis qui publient ou produisent une page (.html, .css, .js, .py hors tests)",
            not ts, str(ts[:5]))
    f19 = themes_sombres({"a.html": "<style>@media (prefers-color-scheme: dark){:root{--ink:#fff}}</style>", "b.py": "x = ':root[data-theme=\"dark\"]{}'",
                          "c.css": ":root{color-scheme:light dark}", "d.html": "<p>clair</p>"})
    verifie("CP19 cas faux : un @media sombre, un data-theme sombre et un color-scheme sombre sont vus ; une page claire passe",
            sorted(f for f, _ in f19) == ["a.html", "b.py", "c.css"], str(f19))
    textes = {x: (RACINE / x).read_text(encoding="utf-8", errors="ignore") for x in ps}
    nr = nav_redefinie(textes)
    verifie(f"CP17 barre de navigation définie une seule fois, dans commun.css (.topnav a, 44 px) : aucune page ne la redéfinit "
            f"(exception nommée : {', '.join(NAV_EXCEPTIONS) or 'aucune'})", not nr and "min-height:var(--cible-tactile)" in (regle(commun, ".topnav a") or ""), str(nr[:5]))
    f17 = nav_redefinie({"faux.html": "<style>.topnav{margin:0}\n.x,.topnav a:hover{color:red}</style>"})
    verifie("CP17 cas faux : une page qui redéfinit .topnav a:hover échoue ; la marge de .topnav seule passe", len(f17) == 1, str(f17))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
