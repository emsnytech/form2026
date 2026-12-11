#!/usr/bin/env python3
"""Retire les données de contact de tout ce que le dépôt publie : adresses électroniques et numéros de téléphone.

Ce site analyse ce que les démarches demandent. Il n'est pas un annuaire de contacts.

    python3 scripts/retirer_contacts.py --check   # n'écrit rien, sort en erreur si une donnée de contact subsiste
    python3 scripts/retirer_contacts.py           # les remplace dans les fichiers concernés

N'imprime jamais une adresse ni un numéro : seulement des fichiers et des comptes. Le remplacement se fait dans le texte brut,
pour ne rien changer d'autre au fichier. Tout générateur qui écrit des données publiées appelle masquer_donnees().

Exception : les fichiers d'EXCEPTIONS portent les points de contact publics officiels de services, publiés en données
ouvertes (Annuaire de l'administration de la DILA, liste France services de l'ANCT, structures du ministère de la Justice,
« Où s'adresser » des fiches service-public, contact du service de chaque démarche de Démarche Numérique),
affichés comme tels par « Où aller ». Ils ne sont ni contrôlés ni modifiés ;
la liste est explicite, chemin par chemin, et tout le reste du dépôt reste contrôlé.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
LIBELLE = "[adresse électronique retirée]"
# (?<!\\) : dans du JSON brut, le « n » de \n ne doit pas être pris pour le début d'une adresse.
ADRESSE = re.compile(r"(?<!\\)[\w.%+'-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
ENTOUREE = re.compile(r"[\[(]\s*" + ADRESSE.pattern + r"\s*[\])]")
# Domaine réservé par la RFC 2606 : les jeux de test des scripts peuvent l'employer, il ne désigne personne.
AUTORISE = re.compile(r"@exemple\.invalid\b", re.I)
LIBELLE_TEL = "[numéro de téléphone retiré]"
_SEP = r"[ \u00a0\u202f.\-]"
# Le contexte écarte identifiants, chemins, dates et listes de codes. Après un \\n de JSON brut, le numéro reste repéré.
_AVANT = r"(?:(?<=\\[nrt])|(?<![\w./\-]))(?<!\d" + _SEP + ")"
TELEPHONE = re.compile(
    _AVANT + r"(?:(?:\+|00)\s?33\s?(?:\(0\)\s?)?[1-9]|0\s?[1-9])(?:" + _SEP + r"?\d{2}){4}(?![\w/\-])(?!" + _SEP + r"?\d)"
    + "|" + _AVANT + r"0\s?[89]\s?\d{2}" + _SEP + r"\d{3}" + _SEP + r"\d{3}(?![\w/\-])"
)
# Tranche réservée par l'Arcep aux numéros fictifs : admise pour les jeux de test.
def _fictif(s):
    return re.sub(r"\D", "", s).startswith("019900")
# Chemin → raison. Ajouter un chemin ici est une décision de l'auteur, documentée dans le README (« Données de contact »).
EXCEPTIONS = {
    "donnees/assistant/france_services.json": "liste des structures labellisées France services (ANCT, licence ouverte) : contacts publics des structures",
    "donnees/assistant/justice.json": "lieux de justice (Annuaire de l'administration, ministère de la Justice, licence ouverte) : téléphones publics des juridictions et CDAD",
    "donnees/assistant/mediation_numerique.json": "lieux de médiation numérique (Cartographie nationale, data.gouv.fr, licence ouverte) : téléphones publics des lieux",
    "donnees/assistant/contacts_sp.json": "« Où s'adresser » des fiches service-public.gouv.fr (DILA, licence ouverte) : centres de contact publics",
    **{f"donnees/assistant/details_dn/{k:02d}.json": "contact du DPO déclaré par chaque démarche de Démarche Numérique (dpoURL du descriptif ouvert, licence ouverte)" for k in range(100)},
    **{f"donnees/assistant/contacts_dn/{k:02d}.json": "contact du service publié sur la page publique de chaque démarche de Démarche Numérique (licence Etalab 2.0)" for k in range(20)},
    # PR E2 : france_services.json et mediation_numerique.json découpés par département (mêmes enregistrements ;
    # lieux_departements.py --check vérifie qu'ils ne sont que ce découpage).
    **{f"donnees/assistant/{j}/{p.name}": f"{j}.json découpé par département (scripts/assistant/lieux_departements.py)"
       for j in ("france_services", "mediation_numerique") for p in sorted((Path(__file__).resolve().parents[1] / "donnees" / "assistant" / j).glob("*.json"))},
}
SUFFIXES_BINAIRES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".webp", ".woff", ".woff2", ".pdf", ".xlsx", ".docx", ".gz", ".zip", ".pptx"}


def masquer(texte):
    if not isinstance(texte, str) or "@" not in texte:
        return texte

    def remplace(m):
        return m.group(0) if AUTORISE.search(m.group(0)) else LIBELLE

    return ADRESSE.sub(remplace, ENTOUREE.sub(remplace, texte))


def masquer_tel(texte):
    if not isinstance(texte, str):
        return texte
    return TELEPHONE.sub(lambda m: m.group(0) if _fictif(m.group(0)) else LIBELLE_TEL, texte)


def masquer_donnees(x):
    """Applique masquer() à toutes les chaînes d'une structure JSON."""
    if isinstance(x, dict):
        return {k: masquer_donnees(v) for k, v in x.items()}
    if isinstance(x, list):
        return [masquer_donnees(v) for v in x]
    return masquer_tel(masquer(x))


def fichiers_suivis():
    sortie = subprocess.run(["git", "ls-files", "-z"], cwd=RACINE, capture_output=True, text=True, check=True).stdout
    for rel in sortie.split("\0"):
        p = RACINE / rel
        if rel and rel not in EXCEPTIONS and p.is_file() and p.suffix.lower() not in SUFFIXES_BINAIRES:
            yield p


def compter(texte):
    return sum(not AUTORISE.search(m.group(0)) for m in ADRESSE.finditer(texte)) + sum(not _fictif(m.group(0)) for m in TELEPHONE.finditer(texte))


def main():
    verifier = "--check" in sys.argv
    trouve = {}
    for p in fichiers_suivis():
        t = p.read_text(encoding="utf-8", errors="surrogateescape")
        n = compter(t)
        if not n:
            continue
        trouve[p.relative_to(RACINE).as_posix()] = n
        if not verifier:
            nouveau = masquer_tel(masquer(t))
            if p.suffix == ".json":
                json.loads(nouveau)  # le fichier doit rester du JSON valide
            p.write_text(nouveau, encoding="utf-8", errors="surrogateescape")
    total = sum(trouve.values())
    for rel, n in sorted(trouve.items()):
        print(f"{n:4d}  {rel}")
    print(f"{total} donnée(s) de contact dans {len(trouve)} fichier(s)" + ("." if verifier else ", retirée(s)."))
    return 1 if verifier and total else 0


if __name__ == "__main__":
    sys.exit(main())
