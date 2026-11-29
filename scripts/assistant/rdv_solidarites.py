#!/usr/bin/env python3
"""Produit donnees/assistant/rdv_solidarites.json : ce que le parcours public de RDV Solidarités propose dans chaque département.

Source : la page publique « Prenez rendez-vous en ligne avec votre département » de RDV Solidarités
(www.rdv-solidarites.fr/prendre_rdv?departement=<code>), lue pour chaque département. Le fichier garde les intitulés des
services et des motifs réservables en ligne, rien d'autre : ni lieu, ni contact. Les lieux de la plateforme ne sont pas
affichés, faute de savoir quels motifs chacun reçoit.

« Où aller » s'en sert pour proposer le lien vers ce parcours, pour une démarche du département, quand un intitulé du
département répond à l'un des mots de la règle (types_guichets.json, champ « rdv »).

    python3 scripts/assistant/rdv_solidarites.py
"""
import datetime, html, json, re, sys, time, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "rdv_solidarites.json"
sys.path.insert(0, str(RACINE / "scripts"))
from retirer_contacts import masquer_donnees  # noqa: E402

PAGE = "https://www.rdv-solidarites.fr/prendre_rdv?departement="
UA = {"User-Agent": "form2026-repertoire"}
DEPARTEMENTS = sorted({f"{i:02d}" for i in range(1, 96) if i != 20} | {"2A", "2B", "971", "972", "973", "974", "976"})


def texte(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def libelles(page):
    """Intitulés des services (titres d'accordéon) et des motifs (liens « prendre_rdv … motif_name… »)."""
    services = [texte(m) for m in re.findall(r'class="fr-accordion__btn[^"]*"[^>]*>(.*?)</button>', page, re.S)]
    motifs = [texte(m) for m in re.findall(r'<a href="/prendre_rdv\?[^"]*motif_name[^"]*"[^>]*>(.*?)</a>', page, re.S)]
    vus, l = set(), []
    for x in services + motifs:
        if x and x.lower() not in vus:
            vus.add(x.lower()); l.append(x)
    return l


def main():
    deps = {}
    for d in DEPARTEMENTS:
        try:
            page = urllib.request.urlopen(urllib.request.Request(PAGE + d, headers=UA), timeout=60).read().decode("utf-8")
        except Exception as e:
            print(f"{d} : {e}", file=sys.stderr); continue
        l = libelles(page)
        if l:
            deps[d] = l
        time.sleep(0.5)
    sortie = {"objet": "Intitulés des services et motifs réservables en ligne sur le parcours public de RDV Solidarités, par département. Produit par scripts/assistant/rdv_solidarites.py.",
              "source": "RDV Solidarités, parcours public « Prenez rendez-vous en ligne avec votre département »", "url": PAGE + "{departement}",
              "date_extraction": datetime.date.today().isoformat(), "departements": masquer_donnees(deps)}
    SORTIE.write_text(json.dumps(sortie, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(deps)} départements avec au moins un motif réservable en ligne")


if __name__ == "__main__":
    main()
