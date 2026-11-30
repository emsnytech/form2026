#!/usr/bin/env python3
"""Test de la version avec assistant (artefact claude.ai) : aucun lien vers le site FORM sans target="_blank".

    python3 scripts/assistant/test_version_ia.py

Dans le bac à sable de claude.ai, un lien vers emsnytech.github.io ouvert dans le cadre de l'artefact est bloqué (constat du
30 novembre 2026) : assembler_page.py (liens_nouvel_onglet) ajoute target="_blank" à ces liens dans la version avec
assistant. Le test applique la fonction à la page FORM (mêmes liens, écrits par le même gabarit) et, si elle est sur ce
poste, vérifie version_ia.html elle-même (le fichier est hors du dépôt : absent en CI).
"""
import re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembler_page as A  # noqa: E402

LIEN = re.compile(r'<a\b[^>]*\bhref="https://emsnytech\.github\.io[^"]*"[^>]*>')
echecs = []


def sans_cible(t):
    return [m for m in LIEN.findall(t) if 'target="_blank"' not in m]


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


form = A.PAGE.read_text(encoding="utf-8")
n = len(LIEN.findall(form))
verifie(f"VI1 les {n} liens vers emsnytech.github.io écrits par le gabarit reçoivent target=\"_blank\" dans la version avec assistant",
        n >= 7 and not sans_cible(A.liens_nouvel_onglet(form)), " ".join(sans_cible(A.liens_nouvel_onglet(form)))[:300])
verifie("VI2 la page FORM du site garde ses liens tels quels (même onglet)", form == A.PAGE.read_text(encoding="utf-8") and all('target=' not in m for m in LIEN.findall(form)))
verifie("VI3 liens construits par le script (« Sources », « Légende ») : nouvel onglet dans la version avec assistant seulement",
        "const CIBLE_SITE = window.FORM_SANS_API ? ' target=\"_blank\" rel=\"noopener\"' : \"\";" in form and form.count("${CIBLE_SITE}") >= 2)
if A.VERSION_IA.exists():
    ia = A.VERSION_IA.read_text(encoding="utf-8")
    verifie("VI4 version_ia.html (sur ce poste) : aucun lien vers emsnytech.github.io sans target=\"_blank\"", LIEN.search(ia) and not sans_cible(ia), " ".join(sans_cible(ia))[:300])
else:
    print("        VI4 version_ia.html absente (CI) : vérifiée sur le poste de l'éditeur")
print("Version avec assistant : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
