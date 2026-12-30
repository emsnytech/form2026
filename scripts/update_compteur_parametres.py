#!/usr/bin/env python3
"""Mise à jour mensuelle de compteur-parametres.json pour FORM 2026 (compteur-roi.html).

Télécharge les séries mensuelles publiées par data.gouv.fr sur le jeu « Utilisation du service
demarche.numerique.gouv.fr ». Le fichier du dépôt est la seule source. Ne touche jamais à git.

    python3 scripts/update_compteur_parametres.py --publier              # écrit compteur-parametres.json
    python3 scripts/update_compteur_parametres.py                        # calcule et journalise, n'écrit rien
    python3 scripts/update_compteur_parametres.py --publier --reprendre-crees   # dossiers créés : toute la série publiée, après une décision
    python3 scripts/update_compteur_parametres.py --verifier-fraicheur   # sort en erreur si le site est en retard

N'écrit rien si un téléchargement échoue, si une colonne attendue manque ou si une série requise est vide, et sort alors en erreur.
Les lignes « SIGNALÉ » du journal (valeur passée modifiée, définition changée) sont reprises dans le texte de la PR. Lancé par le
workflow maj-compteur.yml, qui propose le résultat et ouvre une issue en cas d'échec.
"""
import os
from pathlib import Path
import json, csv, io, re, statistics, sys, datetime, urllib.request, urllib.error

SITE = str(Path(__file__).resolve().parents[1])
PARAMS_FILE = f"{SITE}/compteur-parametres.json"

DATASET_SLUG = "utilisation-du-service-demarche-numerique-gouv-fr"
# Séries requises : colonne lue par son nom, jamais par sa position ; début du titre de la ressource, du plus précis au plus général ;
# identifiant connu, simple repère si la liste du jeu ne répond pas. Depuis le 11 décembre 2026, « nb-dossiers-par-mois » réunit les
# dossiers créés, déposés et traités ; avant, un fichier par série. Les deux formes sont acceptées.
SERIES = {
    "depo": ("nb_dossiers_deposes_par_mois", ("nb-dossiers-deposes-par-mois", "nb-dossiers-par-mois"), "fd0fd64e-bbda-428c-87da-50dffdacee78"),
    "crees": ("nb_dossiers_crees_par_mois", ("nb-dossiers-crees-par-mois", "nb-dossiers-par-mois"), "fd0fd64e-bbda-428c-87da-50dffdacee78"),
    "proc_creees": ("nb_procedures_creees_par_mois", ("nb-procedures-creees-par-mois",), "5a1a8489-367b-4242-8de1-811572da5147"),
}
COMMENTAIRE = ("Données d'activité publiées par la plateforme (data.gouv.fr, jeu « Utilisation du service demarche.numerique.gouv.fr »). "
               "Fichier régénéré chaque mois. proc_publiees : rempli seulement si la plateforme publie une série de démarches publiées par "
               "mois ; la page n'affiche cette ligne que dans ce cas, jamais une estimation.")
HEADERS = {"User-Agent": "FORM2026-compteur-update/1 (contact: cartographie FORM 2026)"}


def log(msg):
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
    print(line)


def fetch(url, timeout=30):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def parse_monthly_csv(raw_bytes, colonne):
    """{mois: valeur} de la colonne nommée (« mois » donne le mois). None si l'une des deux colonnes manque."""
    rows = list(csv.reader(io.StringIO(raw_bytes.decode("utf-8-sig"))))
    entete = [c.strip().lower() for c in rows[0]] if rows else []
    if "mois" not in entete or colonne not in entete:
        return None
    im, iv = entete.index("mois"), entete.index(colonne)
    out = {}
    for row in rows[1:]:
        if len(row) <= max(im, iv):
            continue
        mois, val = row[im].strip(), row[iv].strip()
        if not re.match(r"^\d{4}-\d{2}$", mois) or val == "":
            continue
        try:
            out[mois] = int(round(float(val)))
        except ValueError:
            continue
    return out


def ressources():
    """[(identifiant, titre)] du jeu de données ; liste vide si elle ne répond pas (les identifiants connus servent alors)."""
    try:
        data = json.loads(fetch(f"https://www.data.gouv.fr/api/1/datasets/{DATASET_SLUG}/"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
        log(f"Liste des ressources du jeu illisible ({e}) : identifiants connus employés")
        return []
    return [(r.get("id"), (r.get("title") or "").strip().lower()) for r in data.get("resources", [])]


def download_series(cle, liste):
    """Série de la clé, ou None (le motif est journalisé). Si plusieurs ressources portent la colonne, celle qui va le plus loin."""
    colonne, titres, connu = SERIES[cle]
    ids = [rid for t in titres for rid, titre in liste if titre.startswith(t)]
    ids = list(dict.fromkeys(ids + [connu]))
    trouvees, lues = [], 0
    for rid in ids:
        try:
            raw = fetch(f"https://www.data.gouv.fr/api/1/datasets/r/{rid}")
        except (urllib.error.URLError, TimeoutError) as e:
            log(f"Ressource {rid} non lue pour « {cle} » : {e}")
            continue
        lues += 1
        serie = parse_monthly_csv(raw, colonne)
        if serie:
            trouvees.append((max(serie), rid, serie))
    if not trouvees:
        log(f"ÉCHEC « {cle} » : " + (f"colonne « {colonne} » absente ou vide dans les {lues} ressource(s) lue(s)" if lues else "aucune ressource téléchargée"))
        return None
    dernier = max(t[0] for t in trouvees)
    _, rid, serie = next(t for t in trouvees if t[0] == dernier)
    log(f"« {cle} » : colonne {colonne}, ressource {rid}, jusqu'à {dernier}")
    return serie


def find_proc_publiees_series(liste):
    """Série « démarches publiées par mois », si une ressource du jeu la porte un jour ; sinon None."""
    for rid, titre in liste:
        if "procedure" in titre and "publi" in titre and "mois" in titre:
            try:
                raw = fetch(f"https://www.data.gouv.fr/api/1/datasets/r/{rid}")
            except (urllib.error.URLError, TimeoutError) as e:
                log(f"Démarches publiées non lues ({e})")
                return None
            entete = raw.decode("utf-8-sig").split("\n", 1)[0].lower().split(",")
            col = next((c.strip() for c in entete if "publi" in c), None)
            log(f"Série « démarches publiées par mois » trouvée : {titre} ({rid}), colonne {col}")
            return (parse_monthly_csv(raw, col) or None) if col else None
    return None


def ecarts(serie, avant, champ):
    """Mois déjà dans le dépôt dont la valeur publiée a changé : [(mois, dépôt, publié)]."""
    return [(m, v[champ], serie[m]) for m, v in sorted(avant.items()) if v.get(champ) is not None and m in serie and serie[m] != v[champ]]


def meme_definition(serie, avant):
    """Les dossiers créés ont changé de définition le 11 décembre 2026 sans changer de nom de colonne : seules les valeurs le
    montrent. Même définition si l'écart médian avec les mois du dépôt est inférieur à 5 % (seuil fixé par Philippe le 30 décembre 2026)."""
    r = [abs(serie[m] - v["crees"]) / v["crees"] for m, v in avant.items() if v.get("crees") and m in serie]
    return not r or statistics.median(r) < 0.05


def main():
    log("--- Démarrage mise à jour mensuelle compteur-parametres.json ---")

    series = {}
    liste = ressources()
    for key in SERIES:
        s = download_series(key, liste)
        if s is None:
            log(f"ABANDON : série requise « {key} » indisponible ou vide. Aucun fichier modifié.")
            return 1
        series[key] = s

    proc_publiees_series = find_proc_publiees_series(liste)

    # mois communs aux 3 séries requises, derniers 24 mois conservés seulement
    # (compteur-roi.html ne lit que l'année en cours, mais garder une fenêtre glissante
    # de 24 mois plutôt que le seul "YYYY courant" évite un trou de données le temps que
    # janvier soit publié chaque début d'année — base_month reste toujours inclus).
    common_months_all = sorted(set(series["depo"]) & set(series["crees"]) & set(series["proc_creees"]))
    if not common_months_all:
        log("ABANDON : aucun mois commun aux 3 séries. Aucun fichier modifié.")
        return 1
    common_months = common_months_all[-24:]

    if not (set(series["depo"]) == set(series["crees"]) == set(series["proc_creees"])):
        log("Avertissement : les 3 séries n'ont pas exactement les mêmes mois ; "
            f"intersection retenue = {common_months[0]}..{common_months[-1]} ({len(common_months)} mois).")

    try:
        existing = json.load(open(PARAMS_FILE, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as e:
        log(f"ABANDON : impossible de lire le fichier existant {PARAMS_FILE} ({e}).")
        return 1

    avant = existing.get("months", {})
    if common_months[-1] < existing.get("base_month", ""):
        log(f"ABANDON : les séries s'arrêtent à {common_months[-1]}, le dépôt va jusqu'à {existing['base_month']}. Aucun fichier modifié.")
        return 1
    for champ in ("depo", "proc_creees"):
        for m, a, b in ecarts(series[champ], avant, champ):
            log(f"SIGNALÉ : {champ} {m}, {a} dans le dépôt, {b} publié")
    crees = series["crees"]
    if "--reprendre-crees" in sys.argv:
        manquants = [m for m in common_months if m not in crees]
        if manquants:
            log(f"ABANDON : dossiers créés non publiés pour {', '.join(manquants)}. Aucun fichier modifié.")
            return 1
        log(f"Dossiers créés : série publiée reprise en entier, {len(common_months)} mois")
    elif not meme_definition(crees, avant):
        # Les deux définitions ne se mélangent pas : les mois connus gardent leur valeur, les nouveaux restent vides (la page affiche « – »).
        log("SIGNALÉ : dossiers créés, la série publiée ne suit pas la définition du dépôt ; anciennes valeurs gardées, mois nouveaux laissés vides")
        crees = {m: avant.get(m, {}).get("crees") for m in common_months}
    elif ecarts(crees, avant, "crees"):
        log(f"SIGNALÉ : dossiers créés, {len(ecarts(crees, avant, 'crees'))} mois révisés de moins de 5 % (écart médian) ; série publiée reprise en entier")

    months_out = {}
    for m in common_months:
        months_out[m] = {
            "depo": series["depo"][m],
            "crees": crees[m],
            "proc_creees": series["proc_creees"][m],
            "proc_publiees": (proc_publiees_series.get(m) if proc_publiees_series else None),
        }

    base_month = common_months[-1]  # dernier mois complet (le plus récent disponible dans les 3 séries)
    today = datetime.date.today().isoformat()

    new_params = {
        "_commentaire": COMMENTAIRE,
        "base_month": base_month,
        "data_updated": today,
        "plateforme_annuel": existing["plateforme_annuel"],
        "months": months_out,
        "plateforme_annuel_libelle": existing["plateforme_annuel_libelle"],
    }

    for path in ((PARAMS_FILE,) if "--publier" in sys.argv else ()):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(new_params, f, ensure_ascii=False, indent=1)
            f.write("\n")
        log(f"Écrit : {path}")

    log(f"base_month={base_month} data_updated={today} mois_couverts={len(common_months)} "
        f"proc_publiees_source={'oui' if proc_publiees_series else 'non'}")

    log("--- Fin mise à jour mensuelle : succès ---")
    return 0


def verifier_fraicheur():
    """En retard si, après le 5 du mois, le dernier mois couvert n'est pas le mois précédent."""
    base = json.load(open(PARAMS_FILE, encoding="utf-8"))["base_month"]
    a, m = map(int, base.split("-"))
    auj = datetime.date.today()
    ecart = auj.year * 12 + auj.month - a * 12 - m
    if ecart > 2 or (ecart == 2 and auj.day > 5):
        print(f"RETARD : le compteur s'arrête à {base}, nous sommes le {auj.isoformat()}.")
        return 1
    print(f"À jour : données jusqu'à {base}.")
    return 0


if __name__ == "__main__":
    sys.exit(verifier_fraicheur() if "--verifier-fraicheur" in sys.argv else main())
