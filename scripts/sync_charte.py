#!/usr/bin/env python3
"""Copie de la charte dans l'onglet Statistiques d'explorer.html (bloc #tdb), produite depuis charte/charte-form2026.css.

    python3 scripts/sync_charte.py            réécrit la ligne #tdb{--…} d'explorer.html
    python3 scripts/sync_charte.py --check    échoue si la ligne s'écarte de la charte (CI), sans rien écrire
    python3 scripts/sync_charte.py --selftest cas faux : une valeur changée, un jeton en moins, une ligne absente sont vus

La charte a une source, charte/charte-form2026.css (23 décembre 2026). commun.css en porte le :root (contrôle CH1a de
scripts/assistant/test_charte.py) ; explorer.html, hors charte jusqu'au lot 6, en porte une copie limitée à #tdb, écrite
par ce script et jamais à la main. Les blocs sombres de #tdb ne sont pas touchés (TB5 de test_tableau_de_bord.py).
"""
import re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CHARTE = RACINE / "charte" / "charte-form2026.css"
PAGE = RACINE / "explorer.html"
LIGNE = re.compile(r"^#tdb\{--[^}]*\}$", re.M)


def jetons(css):
    """Variables du premier :root{…}, dans l'ordre (nom, valeur), commentaires retirés."""
    m = re.search(r":root\{(.*?)\n\}", css, re.S)
    if not m: raise SystemExit(f"{CHARTE.relative_to(RACINE)} : aucun :root")
    corps = re.sub(r"/\*.*?\*/", "", m[1], flags=re.S)
    return [(k, v.strip()) for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", corps)]


def ligne(css):
    return "#tdb{" + " ".join(f"{k}:{v};" for k, v in jetons(css)) + "}"


def appliquer(css, html):
    """Page avec la ligne #tdb réécrite ; erreur si la ligne est absente ou en double."""
    n = len(LIGNE.findall(html))
    if n != 1: raise ValueError(f"explorer.html : {n} ligne(s) #tdb{{--…}} (une attendue)")
    return LIGNE.sub(lambda _: ligne(css), html)


def selftest():
    css = CHARTE.read_text(encoding="utf-8"); html = PAGE.read_text(encoding="utf-8")
    juste = appliquer(css, html)
    cas = {
        "valeur changée (--ink)": juste.replace("--ink:#1e2022;", "--ink:#000000;", 1),
        "jeton en moins (--serie-cout)": re.sub(r" --serie-cout:[^;]+;", "", juste, count=1),
        "charte changée sans resynchroniser": appliquer(css.replace("--accent:#0B5D52;", "--accent:#0B5D53;", 1), html),
    }
    ok = True
    for nom, page in cas.items():
        vu = page != juste
        print(("OK      " if vu else "ÉCHEC   ") + f"cas faux vu : {nom}"); ok &= vu
    try: appliquer(css, LIGNE.sub("", html)); print("ÉCHEC   cas faux vu : ligne #tdb absente"); ok = False
    except ValueError: print("OK      cas faux vu : ligne #tdb absente")
    return ok


def main():
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    css = CHARTE.read_text(encoding="utf-8"); html = PAGE.read_text(encoding="utf-8")
    try: neuf = appliquer(css, html)
    except ValueError as e: print(f"ÉCHEC   {e}"); sys.exit(1)
    n = len(jetons(css))
    if "--check" in sys.argv:
        if neuf != html:
            print(f"ÉCHEC   #tdb d'explorer.html s'écarte de charte/charte-form2026.css : relancer python3 scripts/sync_charte.py"); sys.exit(1)
        print(f"OK      #tdb d'explorer.html porte les {n} jetons de charte/charte-form2026.css, à l'identique"); return
    if neuf != html: PAGE.write_text(neuf, encoding="utf-8"); print(f"explorer.html : #tdb réécrit ({n} jetons)")
    else: print(f"explorer.html : #tdb déjà à jour ({n} jetons)")


if __name__ == "__main__":
    main()
