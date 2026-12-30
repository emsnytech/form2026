#!/usr/bin/env python3
"""Vérification des champs de la page « Cadrer une dématérialisation », dans Chromium (Playwright).

    python3 scripts/test_cadrage.py

- CA1 la civilité n'est pas comptée parmi les champs qui redemandent une information déjà connue : une démarche créée depuis
  juillet 2025 ne la demande plus à l'étape d'identité ; le nom, lui, l'est ;
- CA2 cas faux : la règle de la civilité remise en « redondant » est vue.
"""
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
PAGE = "cadrage-dematerialisation.html"
AVANT, FAUX = 'sexe|genre)\\b/,who:"pp",k:"type"', 'sexe|genre)\\b/,who:"pp",k:"redondant"'
LIRE = """() => ({champs: [...document.querySelectorAll('#fres .frow')].map(f => [f.className.match(/k-(\\w+)/)[1], f.querySelector('.msg').textContent]),
  faire: [...document.querySelectorAll('#todo li')].map(l => l.textContent)})"""


def ecarts(pg, html):
    pg.set_content(html)
    pg.fill("#fields", "Civilité ; liste ; oui ; Madame / Monsieur\nNom ; texte ; oui")
    pg.click("#fAnalyse"); r = pg.evaluate(LIRE); e = []
    if [c[0] for c in r["champs"]] != ["type", "redondant"]: e.append(f"constats {[c[0] for c in r['champs']]}")
    if not r["champs"][0][1].startswith("Une démarche créée aujourd'hui ne demande plus la civilité à l'étape d'identité."): e.append("texte de la civilité")
    if not any(x.startswith("Supprimer 1 champ qui redemande une information déjà connue") for x in r["faire"]): e.append("nombre de champs qui redemandent")
    return e


def main():
    from playwright.sync_api import sync_playwright
    html = (RACINE / PAGE).read_text(encoding="utf-8"); echecs = 0
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        for nom, page, attendu in (("CA1 la civilité est à vérifier, pas « déjà connue » ; le nom l'est", html, False),
                                   ("CA2 cas faux : la civilité remise en « redondant » est vue", html.replace(AVANT, FAUX, 1), True)):
            e = ecarts(pg, page); ok = bool(e) == attendu and (not attendu or page != html); echecs += not ok
            print(("OK      " if ok else "ÉCHEC   ") + nom + ("" if ok else f" — {e}"), flush=True)
        b.close()
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
