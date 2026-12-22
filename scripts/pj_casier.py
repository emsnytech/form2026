#!/usr/bin/env python3
"""Règle propre au casier judiciaire pour le rapprochement des pièces justificatives (ligne « Extrait casier
judiciaire » de l'explorateur, données data-pj). Décision de l'éditeur du 22 décembre 2026.

La règle générique du rapprochement (cartographie/classification/match_pj_champs.py) exigeait l'expression
accolée « extrait casier judiciaire » : « Extrait DE casier judiciaire », « Bulletin n°3 du casier
judiciaire » ou « Casier judiciaire B3 » échouaient, et la ligne ne comptait que 2 démarches. Ce module est
lu par ce script ; il vit dans le dépôt parce qu'il produit un chiffre publié.

    categorie(libelle) -> "retenu" | "b2_seul" | "etranger" | "honneur" | "formulaire_demande" | None

- candidat : le libellé contient « casier judiciaire » (fautes « judicaire », « judiciare » comprises), « extrait
  de casier » sans « judiciaire », « extrait judiciaire » avec « B3 », ou « bulletin n° 3 », « extrait n° 3 » ou
  « B3 » avec le mot « casier » (accents, casse, ponctuation et variantes de « n° » ignorés) ; jamais le casier
  viticole ;
- « honneur » : attestation ou déclaration sur l'honneur seule (listée à part, non comptée) ; un libellé qui
  demande aussi l'extrait (« extrait ou attestation », « extrait et attestation ») est retenu ;
- « formulaire_demande » : formulaire de demande d'extrait (listé à part, non compté) ;
- « b2_seul » : cite le bulletin n° 2 sans citer le n° 3 ; un numéro n'est lu comme celui du bulletin que s'il
  suit « bulletin », « extrait » ou « casier judiciaire », jamais comme rang de pièce (« pièce n°2 »). Listé à part comme anomalie : l'usager ne peut pas
  obtenir lui-même le bulletin n° 2 ;
- « etranger » : casier étranger seul (pays d'origine, de résidence, équivalent étranger, demande réservée aux
  personnes de nationalité étrangère), listé à part ; un libellé qui demande le casier français et prévoit un
  équivalent pour les étrangers est retenu ;
- « retenu » : compté dans la ligne « Extrait casier judiciaire ».

Limite de construction : la règle ne lit que le NOM de la pièce justificative, jamais sa description. Une pièce
dont le nom ne cite pas le casier (« Pièce attestant que le futur directeur n'est pas frappé d'une des
incapacités… ») mais dont la description demande le bulletin n° 3 n'est pas comptée. Mesure sur l'export open
data du 22 décembre 2026, démarches publiées : 27 des 148 démarches qui citent le casier dans le nom OU la
description d'une pièce ne le citent que dans la description, soit 18 %. Le chiffre de la ligne est donc un
minimum.

    python3 scripts/pj_casier.py "Bulletin n°3 du casier judiciaire"   # catégorie d'un libellé
    python3 scripts/pj_casier.py --maj-explorateur <pj_champs_match.jsonl> [explorer.html]
        # reporte la ligne recalculée par match_pj_champs.py dans le bloc data-pj (les autres lignes ne changent pas)
"""
import re
import sys
import unicodedata


def normaliser(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


# « judiciaire » et ses fautes de frappe vues dans les libellés (judicaire, judiciare).
_JUD = r"judici?ai?res?"
# Variantes de « n° » après normalisation : « n 3 », « no 3 », « numero 3 », « n3 », « 3 » seul.
_NUM = r"(?:n|no|num|numero)? ?"
# Un numéro ne désigne le bulletin que s'il suit immédiatement « bulletin », « extrait » ou « casier
# judiciaire » (« bulletin n° 2 », « extrait N° 2 », « casier judiciaire B2 ») ; jamais un rang de pièce
# (« pièce n°2 », « annexe n°2 », « document 2 », « point 2 »), qui ne suit aucun de ces mots.
_CTX = rf"(?:(?:bulletin|extrait)s?(?: (?:du|de) casier {_JUD})?|casiers? {_JUD}|extraits? {_JUD})"
N3 = re.compile(rf"\b{_CTX} {_NUM}b? ?3\b")
N2 = re.compile(rf"\b{_CTX} {_NUM}b? ?2\b")
# Candidat : « casier judiciaire » (fautes comprises), « extrait de casier » sans « judiciaire », « extrait
# judiciaire » avec B3, ou n° 3 / B3 avec « casier ». Le casier viticole (CVI) n'est jamais un casier judiciaire.
CASIER_JUDICIAIRE = re.compile(rf"\bcasiers? {_JUD}\b|\bextraits? (?:de |du )?casier\b")
EXTRAIT_JUDICIAIRE = re.compile(rf"\bextraits? {_JUD}\b")
CASIER_VITICOLE = re.compile(r"\bcasier viticole\b")
# L'extrait lui-même est demandé (et non seulement une attestation ou un casier étranger).
EXTRAIT_DEMANDE = re.compile(rf"\b(?:extrait|bulletin|copie|original)s?\b.*\bcasier\b|\bcasiers? {_JUD} (?:b ?3|n ?3|francais)\b|^(?:le |un |joindre |deposer )?casiers? {_JUD}\b")
HONNEUR = re.compile(r"\bsur l honneur\b")
FORMULAIRE = re.compile(r"\bformulaire (?:de )?demande d (?:un )?extrait\b|\bdemande d (?:un )?extrait (?:de |du )?casier\b")
# Casier étranger : pays d'origine ou de résidence, « équivalent du casier », demande réservée aux personnes de
# nationalité étrangère.
ETRANGER = re.compile(
    r"\betrangers?\b|\bpays d origine\b|\bpays de residence\b|\bpays dont\b|\bhors ue\b|\bhors de france\b"
    r"|\bequivalent (?:du|au) (?:bulletin|casier)\b|\bne possed\w* pas la nationalite\b|\bnationalite etrangere\b"
)
# Casier français demandé, avec un équivalent prévu pour les étrangers : retenu (décision du 22 décembre 2026).
FRANCAIS_ET_ETRANGER = re.compile(
    r"\bfrancais\w* (?:et|ou) etrangers?\b|\betrangers? (?:et|ou) francais\w*\b|\bnational (?:et|ou) etrangers?\b"
    r"|\bequivalent pour les (?:etrangers|ressortissants|personnes etrangeres)\b|\bpour les ressortissants etrangers\b"
)


def categorie(libelle):
    n = normaliser(libelle)
    if CASIER_VITICOLE.search(n):
        return None
    if not (CASIER_JUDICIAIRE.search(n) or (EXTRAIT_JUDICIAIRE.search(n) and re.search(r"\bb ?3\b", n))
            or (N3.search(n) and "casier" in n)):
        return None
    # Attestation sur l'honneur seule : à part. Dès que l'extrait est demandé, en alternative (« ou ») ou en plus
    # (« et ») de l'attestation, le libellé est retenu.
    if HONNEUR.search(n) and not EXTRAIT_DEMANDE.search(n):
        return "honneur"
    if FORMULAIRE.search(n):
        return "formulaire_demande"
    # Le n° 2 seul passe avant l'étranger : « bulletin n° 2, ou pour les étrangers un extrait étranger » demande
    # le n° 2 au Français, ce qui reste une anomalie.
    if N2.search(n) and not N3.search(n):
        return "b2_seul"
    if ETRANGER.search(n) and not FRANCAIS_ET_ETRANGER.search(n):
        return "etranger"
    return "retenu"


def retenu(libelle):
    return categorie(libelle) == "retenu"


LIGNE = "Extrait casier judiciaire"
CHAMPS_CALCULES = ["nb_demarches_matches", "nb_demarches_deja_detectees", "nb_demarches_opportunite", "nb_libelles_distincts",
                   "libelles_exemples", "demarches_matches", "demarches_deja_detectees", "demarches_opportunite"]


def maj_explorateur(sortie_rapprochement, page):
    """Reporte dans le bloc data-pj de l'explorateur les champs calculés de la ligne « Extrait casier judiciaire »,
    lus dans la sortie de match_pj_champs.py (pj_champs_match.jsonl). Les autres lignes ne changent pas."""
    import json
    from pathlib import Path
    ligne = next(r for r in (json.loads(l) for l in Path(sortie_rapprochement).read_text(encoding="utf-8").splitlines() if l.strip()) if r["pj"] == LIGNE)
    html = Path(page).read_text(encoding="utf-8")
    m = re.search(r'(<script type="application/json" id="data-pj"[^>]*>)(.*?)(</script>)', html, re.S)
    donnees = json.loads(m.group(2))
    cible = next(r for r in donnees if r["pj"] == LIGNE)
    avant = cible["nb_demarches_matches"]
    for k in CHAMPS_CALCULES:
        cible[k] = ligne[k]
    bloc = json.dumps(donnees, ensure_ascii=False, separators=(",", ":"))
    Path(page).write_text(html[:m.start(2)] + bloc + html[m.end(2):], encoding="utf-8")
    print(f"{page} : « {LIGNE} » {avant} → {cible['nb_demarches_matches']} démarches")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--maj-explorateur"]:
        maj_explorateur(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "explorer.html")
    else:
        for x in sys.argv[1:]:
            print(categorie(x), "·", x)
