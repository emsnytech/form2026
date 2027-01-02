#!/usr/bin/env python3
"""Produit le cadre d'entrée des pages qui s'appuient sur le descriptif ouvert des démarches, et l'écrit entre deux marqueurs.

Le cadre dit ce que la page décrit (le corpus publié, pas l'activité complète) et quel rattachement elle retient. Il n'est jamais
écrit à la main : ce script en est la seule source, comme sync_nav.py pour la barre de navigation.

    python3 scripts/sync_cadre.py           # écrit le cadre dans chaque page de PAGES
    python3 scripts/sync_cadre.py --check   # n'écrit rien, sort en erreur si une page manque de cadre ou diffère

Une nouvelle page qui publie des chiffres tirés du descriptif ouvert s'ajoute à PAGES. Les fiches ministères produisent le même
premier paragraphe par leurs gabarits ; le contrôle vérifie qu'il est identique à celui de ce script.
"""
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DEBUT, FIN = "<!-- cadre:début -->", "<!-- cadre:fin -->"
STATS = '<a href="https://demarche.numerique.gouv.fr/stats" target="_blank" rel="noopener">compteur public de la plateforme</a>'
STYLE = ("<style>.cadre{margin:22px 0 0;padding:14px 18px;border-left:4px solid var(--warn,#b45309);background:var(--surface,transparent);"
         "border-radius:0 8px 8px 0;max-width:78ch}.cadre p{margin:0 0 10px;font-size:.98rem;line-height:1.55}.cadre p:last-child{margin:0}</style>")
# Texte commun, une seule source. Les gabarits des fiches portent la même phrase centrale : le contrôle le vérifie.
CENTRE = ("À l'échelle de la plateforme, environ un dossier sur huit ne figure pas dans ce descriptif, en moyenne sur l'ensemble de l'historique de la plateforme, "
          "et environ un quart des démarches, cette seconde part comprenant une forte proportion de démarches n'ayant jamais reçu de dossier. "
          "Ces ordres de grandeur s'obtiennent en retranchant le fichier ouvert du " + STATS + ", relevé le 24 octobre 2026. "
          "Les absences s'expliquent par les règles de publication inscrites dans le code de la plateforme (paramètre de publication désactivé par le service, "
          "absence de dossier, adresse de site web contenant « mail » ou « intra »), et par la suppression de démarches.")

PAGES = {
    "collectivites/etat-demande.html": {
        "decrit": "<b>Ce que cette page décrit.</b> Elle porte sur les démarches publiées dans le descriptif ouvert de la plateforme, et non sur l'ensemble des démarches que l'État adresse aux collectivités. ",
        "fin": " Les nombres de démarches et de dossiers donnés ci-dessous portent donc sur un corpus publié.",
        "rattachement": "<b>Comment les démarches sont rattachées aux collectivités.</b> Sont retenues les démarches d'un organisme qui n'est pas une collectivité, dont le titre désigne les collectivités ou une dotation : un rattachement par l'objet, et un plancher, une démarche pouvant s'adresser aux collectivités sans le dire dans son titre.",
    },
    "collectivites/etat-demande-imprimable.html": None,  # même cadre que la page web
    "collectivites/index.html": {
        "decrit": "<b>Ce que cette page décrit.</b> Elle porte sur les démarches publiées dans le descriptif ouvert de la plateforme, et non sur l'ensemble des démarches dématérialisées des collectivités ou destinées aux collectivités. ",
        "fin": " Les nombres de démarches et de dossiers donnés ci-dessous portent donc sur un corpus publié. Les montants de subventions viennent d'autres sources ouvertes, citées dans la méthode.",
        "rattachement": "<b>Comment les démarches sont rattachées aux collectivités.</b> Deux ensembles sont distingués. « Par les collectivités » : les démarches dont le service a déclaré le type d'organisme « collectivité territoriale », c'est-à-dire un rattachement par l'employeur. « Pour les collectivités » : les démarches d'autres organismes dont le titre désigne les collectivités ou une dotation, c'est-à-dire un rattachement par l'objet. Le second ensemble est un plancher, une démarche pouvant s'adresser aux collectivités sans le dire dans son titre.",
    },
    "trouver-sa-demarche-comment.html": {
        "decrit": "<b>Ce que le répertoire recense.</b> La recherche porte sur les démarches publiées dans le descriptif ouvert de la plateforme, et non sur l'ensemble des démarches en ligne de la plateforme. ",
        "fin": " Les démarches proposées et les nombres de dossiers affichés portent donc sur un corpus publié. Les fiches de service-public.gouv.fr viennent d'une autre source ouverte, citée plus bas. Ce n'est pas l'ensemble des démarches administratives. N'y figurent pas les démarches qui ne sont ni décrites simplement ni accessibles en ligne : celles des autres sites publics, celles qui restent sur papier ou par courriel, celles qu'aucune fiche ne présente.",
        "rattachement": "<b>Quelles démarches sont retenues, et pour quel territoire.</b> Les démarches publiées à la date de l'extraction, hors démarches réservées aux agents publics et intitulés de test. Une démarche porte le département de son organisme ; celles des administrations centrales et des opérateurs de l'État, hors services territoriaux, sont traitées comme nationales et proposées quel que soit le département choisi.",
    },
    "gains-par-organisme.html": {   # textes validés par l'éditeur le 25 décembre 2026 ; placé sous les résultats de la recherche
        "decrit": "<b>Ce que cette page décrit.</b> Elle porte sur des démarches publiées dans le descriptif ouvert de la plateforme, et non sur toute l'activité de chaque organisme. ",
        "fin": " Les gains sont des estimations calculées à partir du nombre de dossiers, et non des économies constatées.",
        "rattachement": "<b>Comment les démarches sont rattachées aux organismes.</b> Par le SIRET du service qui publie la démarche. Le nom est celui qu'a déclaré l'un des services, ou celui du répertoire Sirene quand le même nom servait à des organismes différents. Il peut donc différer de celui de la démarche. Un organisme qui a plusieurs SIRET peut figurer sous plusieurs noms, et ses gains être répartis entre plusieurs lignes. « Organisme déclaré » : le SIRET n'est pas renseigné, le nom est celui que le service a déclaré. « Organisme non précisé » : ni le SIRET ni le nom ne permettent de désigner l'organisme.",
    },
}


# Repérage automatique : une page qui cite le descriptif comme source, ou qui charge des données, doit porter le cadre,
# ou figurer ci-dessous avec sa raison. Une page ne peut donc plus échapper au contrôle en silence.
CITE = re.compile(r"descriptif-des-demarches-publiees|Descriptif des démarches publiées", re.I)
CHARGE = re.compile(r"fetch\(['\"][^'\"]*(donnees/|app_|champs_shards|\.json)|<script type=\"application/json\"")
EXCEPTIONS = {
    "index.html": "page d'accueil : cite le descriptif parmi les sources du site, sans en tirer de chiffre",
    "compteur-roi.html": "charge compteur-parametres.json, tiré du jeu « Utilisation du service », pas du descriptif",
    "trouver-sa-demarche.html": "page de recherche : son cadre d'entrée est sur trouver-sa-demarche-comment.html, reliée depuis l'en-tête et le pied de page",
    "ou-en-est-une-demarche.html": "vingt démarches choisies et relues une à une (donnees/ou_en_est.json) : aucun total tiré du descriptif, les dossiers sont donnés démarche par démarche avec leur date, et la page dit en tête que la liste n'est pas complète",
    "bilan-2026.html": "textes validés dans la maquette du 1er janvier 2027 : le périmètre est dit sous les trois chiffres, les absences du descriptif, avec les ordres de grandeur de CENTRE, dans « Sources, méthode et limites » (contrôle B5 de test_bilan_2026.py)",
    "explorer.html": "À TRAITER : l'explorateur est construit sur le descriptif ; son cadre reste à ajouter",
}
FICHES = {"fiches-ministeres/justice.html", "fiches-ministeres/education.html", "fiches-ministeres/interieur.html", "fiches-ministeres/index.html"}


def pages_reperees():
    import subprocess
    sortie = subprocess.run(["git", "ls-files", "*.html"], cwd=RACINE, capture_output=True, text=True).stdout.split()
    for rel in sortie:
        if rel.startswith(("_", "donnees/")): continue
        t = (RACINE / rel).read_text(encoding="utf-8", errors="ignore")
        if CITE.search(t) or CHARGE.search(t): yield rel


def bloc(cfg):
    return (f"{DEBUT}\n  {STYLE}\n  <div class=\"cadre\">\n    <p>{cfg['decrit']}{CENTRE}{cfg['fin']}</p>\n"
            f"    <p>{cfg['rattachement']}</p>\n  </div>\n  {FIN}")


def appliquer(texte, cfg, nom):
    nouveau = bloc(cfg)
    if DEBUT in texte:
        return re.sub(re.escape(DEBUT) + ".*?" + re.escape(FIN), lambda m: nouveau, texte, count=1, flags=re.S)
    m = re.search(r'<p class="sub">.*?</p>', texte, re.S)
    if not m:
        sys.exit(f"{nom} : pas de sous-titre <p class=\"sub\"> après lequel placer le cadre")
    return texte[:m.end()] + "\n  " + nouveau + texte[m.end():]


def main():
    verifier = "--check" in sys.argv
    ecarts = []
    for rel, cfg in PAGES.items():
        if cfg is None: cfg = PAGES[rel.replace("-imprimable", "")]
        p = RACINE / rel
        t = p.read_text(encoding="utf-8")
        n = appliquer(t, cfg, rel)
        if n != t:
            ecarts.append(rel)
            if not verifier:
                p.write_text(n, encoding="utf-8")
    phrase = CENTRE.split(" Ces ordres")[0]   # partie commune aux fiches, qui ont leur propre lien vers /stats
    for rel in sorted(FICHES):
        if phrase not in (RACINE / rel).read_text(encoding="utf-8"):
            ecarts.append(f"{rel} (phrase commune du cadre absente ou différente)")
    for rel in pages_reperees():
        if rel not in PAGES and rel not in FICHES and rel not in EXCEPTIONS:
            ecarts.append(f"{rel} (cite le descriptif ou charge des données : ajouter à PAGES, ou à EXCEPTIONS avec sa raison)")
    a_traiter = [r for r, why in EXCEPTIONS.items() if why.startswith("À TRAITER")]
    if a_traiter: print("Pages repérées, sans cadre encore : " + ", ".join(a_traiter))
    for e in ecarts:
        print(("à mettre à jour : " if verifier else "écrit : ") + e)
    if verifier and ecarts:
        return 1
    print(f"Cadre d'entrée : {len(PAGES)} page(s) produite(s), {len(FICHES)} fiches contrôlées, {'aucun écart' if not ecarts else str(len(ecarts)) + ' écart(s)'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
