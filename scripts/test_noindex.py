#!/usr/bin/env python3
"""Non-référencement (demande d'un ministère, décembre 2026) : chaque page HTML suivie par git porte, dans son <head>, la
balise <meta name="robots" content="noindex, nofollow, noarchive">. Échoue avec la liste des fichiers en cause.

Vérifie aussi qu'aucun robots.txt n'interdit l'exploration (Disallow) : un robot qui ne lit pas la page ne voit pas le
noindex, et sur un site GitHub Pages « projet » un robots.txt hors de la racine du domaine est ignoré.
Cas faux intégré : une page sans la balise, et une balise hors du <head>, sont vues.

    python3 scripts/test_noindex.py
"""
import re, subprocess, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
BALISE = re.compile(r'<meta\s+name="robots"\s+content="noindex, nofollow, noarchive"\s*/?>', re.I)


def en_tete(html):
    """Ce qui précède </head> ; sans </head> (page sans <head> explicite), ce qui précède <body ou le premier contenu."""
    for fin in ("</head>", "<body"):
        i = html.lower().find(fin)
        if i >= 0: return html[:i]
    return html[:2000]


def manque(html): return not BALISE.search(en_tete(html))


def main():
    pages = subprocess.run(["git", "ls-files", "*.html"], cwd=RACINE, capture_output=True, text=True, check=True).stdout.split()
    fautes = [p for p in pages if manque((RACINE / p).read_text(encoding="utf-8"))]
    robots = [p for p in subprocess.run(["git", "ls-files", "robots.txt", "*/robots.txt"], cwd=RACINE, capture_output=True, text=True).stdout.split()
              if re.search(r"^\s*disallow\s*:\s*\S", (RACINE / p).read_text(encoding="utf-8"), re.I | re.M)]
    cas = manque("<html><head><title>x</title></head><body></body></html>") and \
        manque('<html><head></head><body><meta name="robots" content="noindex, nofollow, noarchive"></body></html>') and \
        not manque('<html><head><meta charset="utf-8">\n<meta name="robots" content="noindex, nofollow, noarchive">\n</head></html>')
    print(("OK      " if not fautes else "ÉCHEC   ") + f"N1 {len(pages)} pages HTML suivies : balise robots noindex dans le <head> de chacune"
          + (" — manque dans : " + ", ".join(fautes) if fautes else ""))
    print(("OK      " if not robots else "ÉCHEC   ") + "N2 aucun robots.txt avec Disallow" + (" — " + ", ".join(robots) if robots else ""))
    print(("OK      " if cas else "ÉCHEC   ") + "N3 cas faux : page sans balise et balise hors du <head> vues, page conforme acceptée")
    sys.exit(1 if fautes or robots or not cas else 0)


if __name__ == "__main__":
    main()
