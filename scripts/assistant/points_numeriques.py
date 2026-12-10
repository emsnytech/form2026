#!/usr/bin/env python3
"""Points d'accueil numériques des préfectures (PAN) : liste du ministère de l'Intérieur du 28 mars 2019.

Décision de l'éditeur (10 décembre 2026) : cette liste est la source des points d'accueil numériques des préfectures et
sous-préfectures, pour toutes les démarches de préfecture, étrangers compris. Le choix et sa date sont assumés ; la page
dira la date. Le fichier produit n'est pas encore lu par la page (données seulement).

Source : « points-numeriques-pref-28-03-2019 » (ministère de l'Intérieur, data.gouv.fr, licence ODbL), copie de travail
~/Documents/cartographie/assistant/sources/points-numeriques-pref-28-03-2019.ods (hors dépôt : sa colonne « Horaires »
contient un numéro de téléphone). Lu sans dépendance (zip et XML de la bibliothèque standard).

Sortie : donnees/assistant/points_numeriques_prefectures.json. Par lieu : département (code ; la liste écrit 201 et 204
pour la Corse : 2A et 2B), ville (telle que la liste l'écrit, sans la précision entre parenthèses), précision (« permis de
conduire uniquement »…), objet réservé (« permis_carte_grise » ou vide), type de lieu normalisé (prefecture, sous_prefecture, maison_etat, mairie, autre), libellé de la
liste, adresse (sans le préfixe « Adresse : »), lat, lon (arrondis à 6 décimales ; vides si la liste n'en donne pas),
ligne de la feuille. Ni horaires, ni colonne « Lien », aucun contact. Une ligne sans lieu (Savoie, ligne 234) n'est pas
un point : elle est listée dans « sans_lieu ».

    python3 scripts/assistant/points_numeriques.py [--source <liste.ods>]          # écrit le fichier
    python3 scripts/assistant/points_numeriques.py --check [--source <liste.ods>]  # code 1 si le fichier diffère de la source ;
                                                                                    # source absente : dit, code 0
"""
import json, re, sys, unicodedata, zipfile, xml.etree.ElementTree as ET
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "points_numeriques_prefectures.json"
SOURCE = Path.home() / "Documents" / "cartographie" / "assistant" / "sources" / "points-numeriques-pref-28-03-2019.ods"
NS = "urn:oasis:names:tc:opendocument:xmlns:"
T, X, O = "{%stable:1.0}" % NS, "{%stext:1.0}" % NS, "{%soffice:1.0}" % NS
COLONNES = ["Numéro", "Département", "Ville", "Lieu", "Adresse", "Latitude", "Longitude", "Horaires", "Lien"]
CORSE = {"201": "2A", "204": "2B"}
CHAMPS = ["dep", "ville", "precision", "objet", "type", "lieu", "adresse", "lat", "lon", "ligne"]
# Objet réservé d'un lieu (décision du 10 décembre 2026) : « permis_carte_grise » pour les sites que la liste réserve au
# permis de conduire ou à l'immatriculation des véhicules (précision de la ville) ; vide ailleurs. Un lieu réservé ne
# s'affiche jamais pour une démarche « étrangers ».
OBJETS = {"permis de conduire uniquement": "permis_carte_grise", "immatriculation des véhicules uniquement": "permis_carte_grise"}
# Corrections de la liste (audit du 10 décembre 2026), par ligne de la feuille : seulement une erreur de mise en forme
# démontrée par la ligne elle-même. Rien n'est supprimé ; chaque correction est écrite dans le fichier produit.
CORRECTIONS = {64: {"dep": "21", "raison": "l'en-tête « 22 Côtes d'Armor » est sur la ligne de Montbard (adresse 21500 Montbard, "
                    "Côte-d'Or), une ligne trop tôt : Montbard est rendu à la Côte-d'Or, les lignes suivantes restent aux Côtes-d'Armor"}}


def lignes_ods(chemin):
    """[(numéro de ligne de la feuille, [9 cellules])] de la première feuille, lignes vides comprises dans la numérotation."""
    racine = ET.fromstring(zipfile.ZipFile(chemin).read("content.xml"))
    feuille, n, out = next(racine.iter(T + "table")), 0, []
    for r in feuille.iter(T + "table-row"):
        cel = []
        for c in r:
            k = int(c.get(T + "number-columns-repeated", "1"))
            v = c.get(O + "value") if c.get(O + "value-type") == "float" else "\n".join("".join(p.itertext()) for p in c.findall(X + "p"))
            cel.extend([v] * min(k, 20))
        rep = int(r.get(T + "number-rows-repeated", "1"))
        for _ in range(rep if any((x or "").strip() for x in cel) else 1):
            n += 1; out.append((n, (cel + [""] * 9)[:9]))
        if rep > 1 and not any((x or "").strip() for x in cel): n += rep - 1
    return out


def sans_accent(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def type_lieu(lieu, ville):
    t = sans_accent(lieu)
    if "sous-prefecture" in t or "sous prefecture" in t: return "sous_prefecture"
    if "prefecture" in t: return "prefecture"
    if "maison de l'etat" in t or "maison de l’etat" in t: return "maison_etat"
    if "mairie" in t: return "mairie"
    if not t.strip() and sans_accent(ville).startswith("paris"): return "prefecture"   # Paris : sites de la préfecture de police
    return "autre"


def objet(precision):
    """Objet réservé : précision connue (OBJETS), ou toute précision qui dit « uniquement » sans être connue (arrêt)."""
    if precision in OBJETS: return OBJETS[precision]
    if "uniquement" in precision: sys.exit(f"précision « {precision} » : objet réservé inconnu, à ajouter à OBJETS ; rien n'est écrit")
    return ""


def nombre(v):
    v = (v or "").strip().replace(",", ".")
    try: return round(float(v), 6)
    except ValueError: return ""


def lire(chemin=SOURCE):
    L = lignes_ods(chemin)
    if [c.strip() for c in L[0][1]] != COLONNES: sys.exit(f"{chemin} : colonnes inattendues {L[0][1]} ; rien n'est écrit")
    lieux, sans_lieu, dep, nom_dep = [], [], "", ""
    for n, c in L[1:]:
        if not any((x or "").strip() for x in c): continue
        if c[0].strip(): dep, nom_dep = CORSE.get(c[0].strip(), c[0].strip()), c[1].strip()
        ville, lieu, adr = (c[2] or "").strip(), (c[3] or "").strip(), re.sub(r"\s+", " ", (c[4] or "").strip())
        if not (ville or lieu or adr):
            sans_lieu.append({"dep": dep, "departement": nom_dep, "ligne": n}); continue
        m = re.match(r"^(.*?)\s*\((.*)\)\s*$", ville)
        v, precision = (m[1], m[2]) if m else (ville, "")
        adr = re.sub(r"^adresse\s*:\s*", "", adr, flags=re.I).rstrip(" .") if adr else ""
        lieux.append([CORRECTIONS.get(n, {}).get("dep", dep), v, precision, objet(precision), type_lieu(lieu, ville), re.sub(r"\s+", " ", lieu), adr, nombre(c[5]), nombre(c[6]), n])
    return lieux, sans_lieu


def contenu(chemin=SOURCE):
    lieux, sans_lieu = lire(chemin)
    return {"source": "Points d'accueil numériques des préfectures et sous-préfectures, ministère de l'Intérieur (data.gouv.fr)",
            "licence": "ODbL", "date": "2019-03-28",
            "avertissement": "Liste du ministère de l'Intérieur du 28 mars 2019 : vérifiez les modalités d'accueil auprès de la préfecture.",
            "decision": "Source retenue par l'éditeur le 10 décembre 2026 pour toutes les démarches de préfecture, étrangers compris.",
            "champs": CHAMPS, "lieux": lieux, "sans_lieu": sans_lieu,
            "corrections": [{"ligne": n, **c} for n, c in sorted(CORRECTIONS.items())]}


def texte(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n"


def main():
    src = Path(sys.argv[sys.argv.index("--source") + 1]).expanduser() if "--source" in sys.argv else SOURCE
    if "--check" in sys.argv:
        if not src.exists():
            print(f"Points numériques : source {src} absente (hors dépôt) ; contrôle de cohérence dans test_donnees.py (P1 à P4)"); return 0
        ok = SORTIE.exists() and SORTIE.read_text(encoding="utf-8") == texte(contenu(src))
        print("Points numériques : à jour." if ok else f"{SORTIE.name} diffère de la source (lancer scripts/assistant/points_numeriques.py)")
        return 0 if ok else 1
    c = contenu(src)
    SORTIE.write_text(texte(c), encoding="utf-8")
    print(f"écrit : {SORTIE.relative_to(RACINE)} ({len(c['lieux'])} lieux, {len({l[0] for l in c['lieux']})} départements ; "
          f"sans lieu : {', '.join(str(s['dep']) + ' ligne ' + str(s['ligne']) for s in c['sans_lieu']) or 'aucun'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
