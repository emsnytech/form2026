#!/usr/bin/env python3
"""Mise à jour mensuelle légère du catalogue des démarches (FORM 2026).

Ne touche QUE les champs bruts des démarches déjà connues (état, nb_dossiers,
date_publication) et ajoute les démarches nouvellement publiées avec leurs seuls
champs bruts (classification, niveau de complexité et gains laissés à vide,
marqués `enrichissement_en_attente`, à traiter séparément et seulement pour elles).

Recalcule ensuite mix_dossiers et mix_demarches, codés en dur dans
compteur-roi.html, à partir du sous-ensemble des démarches déjà enrichies
(gain_admin_central_v7 non nul) : mix_dossiers = part des dossiers par
niveau_brut_v7 ; mix_demarches = nombre de démarches par niveau_brut_v7.

PLAT n'est PLUS recalculé ici depuis l'alignement sur la référence 2025 (commit
b650180, 2026-10-08) : c'est désormais une constante externe fixe (1 600 000 /
4 300 000 €, bilan 2025 de la plateforme), indépendante du corpus FORM et de son
nombre de dossiers. Elle ne doit être changée qu'à la main, le jour où
Démarche Numérique publie un nouveau bilan annuel — jamais par ce script.

`a_siret` et `a_rna` d'une démarche nouvelle : présence d'un champ de type `Siret` (resp. `RNA`) dans son
formulaire, champs des blocs répétables compris (`presence_siret_rna`), comme pour les démarches enrichies (table
`public_cible` de la base de septembre : règle vérifiée sur les 34 306 démarches enrichies, 100 % d'accord). Jamais le
SIRET de l'organisme qui publie (`service.siret`). `--corriger-siret-rna` recalcule ces deux champs pour les seules
démarches en attente, à partir de `champs_export.jsonl` (export du jour, `scripts/assistant/extraire_champs.py`).

Valeurs codifiées (scripts/assistant/codification_catalogue.py) : une démarche en attente peut porter des champs
codés et le marqueur `codification: {champ: source}`. Ce script ne les efface ni ne les recalcule : la fusion avec
l'export (`fusionner_export`) ne touche que état, dossiers et date d'une démarche connue, `--corriger-siret-rna` saute
un champ codifié, et l'écriture est abandonnée si une valeur codifiée d'une démarche gardée a changé
(`valeurs_codifiees`). Une démarche nouvelle n'a pas de marqueur : codification_catalogue.py le pose ensuite.

N'écrit rien si le téléchargement échoue. Ne recalcule JAMAIS la classification,
le niveau de complexité ou les gains des démarches déjà enrichies.
"""
import os
from pathlib import Path
import json, re, csv, io, gzip, subprocess, sys, base64, datetime, urllib.request, argparse
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parent))
from retirer_contacts import masquer_donnees
import gains_v10

CARTO = os.environ.get("FORM2026_CARTOGRAPHIE", str(Path.home() / "Documents/cartographie"))
SITE = str(Path(__file__).resolve().parents[1])
APP_FILE = f"{CARTO}/app/app_demarches.json"
LOG_FILE = f"{CARTO}/update_demarches_catalog.log"
RESOURCE_ID = "666211e9-6226-4fad-8d2f-5a4135f40e47"  # descriptif-des-demarches-publiees-sur-demarche-numerique-gouv-fr

DRY_RUN = False

NEW_FIELDS_NULL = [
    "categorie", "nb_champs", "nb_pj", "nb_infos_api_isable", "nb_pj_api_isable",
    "fiches_dila", "cerfa_numeros", "loc_siege_redondante", "cerfa_lien", "cerfa_notice",
    "dila_descriptions", "essentielle", "categories_detail", "niveau_brut", "niveau_net",
    "typologie", "gain_admin_bas", "gain_admin_central", "gain_admin_haut",
    "gain_usagers_bas", "gain_usagers_central", "gain_usagers_haut",
    "nb_champs_opportunite", "nb_pj_opportunite", "niveau_brut_v7",
    "duree_estimee_totale_s", "duree_realise_s_30", "duree_realise_s_60",
    "ratio_realise_30", "ratio_realise_60", "gain_admin_bas_v7", "gain_admin_central_v7",
    "gain_admin_haut_v7", "gain_usagers_realise_30", "gain_usagers_realise_60",
    "gain_usagers_potentiel_v7", "gain_usagers_demat_bas_v7", "gain_usagers_demat_haut_v7",
]


def log(msg):
    prefix = "[DRY-RUN] " if DRY_RUN else ""
    line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {prefix}{msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def decode_id(gid):
    try:
        return int(base64.b64decode(gid).decode("utf-8").split("-")[-1])
    except Exception:
        return None


EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE_RE = re.compile(r"(?<!\d)(?:\+33|0033|0)[1-9](?:[\s.\-]?\d{2}){4}(?!\d)")
# motifs « entourés » : les mêmes adresses/numéros, mais avec leurs délimiteurs
# d'origine ([...] ou (...)) absorbés dans le remplacement, pour éviter un
# doublement des crochets (ex. titres 59783/75199/97215, corrigé 2026-10-11).
EMAIL_DELIM_RE = re.compile(r"[\[(]\s*" + EMAIL_RE.pattern + r"\s*[\])]")
PHONE_DELIM_RE = re.compile(r"[\[(]\s*" + PHONE_RE.pattern + r"\s*[\])]")


def nettoyer_titre(t):
    """Retire toute adresse électronique ou numéro de téléphone français d'un titre
    de démarche, avant publication (règle de confidentialité du projet, voir
    LISEZMOI_gains.md). Absorbe les crochets ou parenthèses qui entourent l'adresse
    ou le numéro d'origine, pour éviter les doubles crochets."""
    if not t:
        return t
    t2 = EMAIL_DELIM_RE.sub("[adresse électronique retirée]", t)
    t2 = PHONE_DELIM_RE.sub("[numéro de téléphone retiré]", t2)
    t2 = EMAIL_RE.sub("[adresse électronique retirée]", t2)
    t2 = PHONE_RE.sub("[numéro de téléphone retiré]", t2)
    return t2


def _selftest():
    cas = [
        ("Fiche X [contact@exemple.invalid]", "Fiche X [adresse électronique retirée]"),
        ("Contact contact@exemple.invalid", "Contact [adresse électronique retirée]"),
        ("Tél (01 99 00 01 02)", "Tél [numéro de téléphone retiré]"),
        ("Tél 01 99 00 01 02", "Tél [numéro de téléphone retiré]"),
        ("Demande d'autorisation de voirie", "Demande d'autorisation de voirie"),
    ]
    for entree, attendu in cas:
        obtenu = nettoyer_titre(entree)
        assert obtenu == attendu, f"ECHEC : {entree!r} -> {obtenu!r} (attendu {attendu!r})"
        print(f"OK : {entree!r} -> {obtenu!r}")
    print("--selftest : 5/5 cas OK")


def types_champs(champs):
    """Types courts (« Siret », « RNA », « PieceJustificative »…) de champDescriptors de l'export, blocs répétables compris."""
    out = []
    for c in champs or []:
        out.append((c.get("__typename") or "").replace("ChampDescriptor", ""))
        out += types_champs(c.get("champDescriptors"))
    return out


# Extraction jq : les types des champs du formulaire (descripteurs imbriqués des blocs répétables compris).
JQ_TYPES = '[.revision.champDescriptors // [] | .. | objects | .__typename? | strings | select(endswith("ChampDescriptor")) | sub("ChampDescriptor$"; "")] | unique'


def presence_siret_rna(types):
    """Règle de référence de `a_siret` / `a_rna` (celle des démarches enrichies, table `public_cible`) : 1 si le formulaire
    a au moins un champ de type Siret (resp. RNA), blocs répétables compris, sinon 0. `types` : types courts des champs."""
    t = set(types or [])
    return (1 if "Siret" in t else 0), (1 if "RNA" in t else 0)


def nouvelle_demarche(did, f):
    """Enregistrement d'une démarche nouvelle (champs bruts seulement, enrichissement en attente) à partir de son entrée
    d'export `f` (id, state, dossiersCount, datePublication, title, demarcheURL, service, types)."""
    m = re.search(r"/commencer/([^/?#]+)", f.get("demarcheURL") or "")
    svc = f.get("service") or {}
    a_siret, a_rna = presence_siret_rna(f.get("types"))
    rec = {
        "demarche": did,
        "titre": nettoyer_titre(f.get("title")),
        "organisme": svc.get("organisme"),
        "type_organisme": svc.get("typeOrganisme"),
        "etat": f["state"],
        "a_siret": a_siret,
        "a_rna": a_rna,
        "nb_dossiers": f["dossiersCount"],
        "date_publication": (f.get("datePublication") or "")[:19].replace("T", " "),
        "departement": svc.get("departement"),
        "region": None,
        "ministere": None,
        "url": m.group(1) if m else None,
        "enrichissement_en_attente": True,
    }
    for k in NEW_FIELDS_NULL:
        rec[k] = None
    return rec


def valeurs_codifiees(cat):
    """{démarche: {champ: valeur, …, "codification": marqueur}} des démarches qui portent le marqueur `codification`."""
    return {x["demarche"]: {**{k: x.get(k) for k in x["codification"]}, "codification": x["codification"]}
            for x in cat if x.get("codification")}


def fusionner_export(catalog, fresh):
    """Démarches gardées (publiées ou closes dans l'export `fresh`), mises à jour en place : état, nb_dossiers et
    date_publication SEULEMENT ; aucun autre champ (classification, valeurs codifiées et leur marqueur, gains) n'est
    touché. Renvoie (gardées, nb mises à jour, nb retirées)."""
    kept, n_updated, n_removed = [], 0, 0
    for x in catalog:
        f = fresh.get(x["demarche"])
        if f is None or f["state"] not in ("publiee", "close"):
            n_removed += 1
            continue
        x["etat"] = f["state"]
        x["nb_dossiers"] = f["dossiersCount"]
        x["date_publication"] = (f["datePublication"] or "")[:19].replace("T", " ")
        n_updated += 1
        kept.append(x)
    return kept, n_updated, n_removed


def codifiees_intactes(avant, kept):
    """Démarches gardées dont une valeur codifiée (ou le marqueur) a changé : doit être vide."""
    apres = valeurs_codifiees(kept)
    return sorted(d for d, v in avant.items() if d in {x["demarche"] for x in kept} and apres.get(d) != v)


def gains_perimes(catalog):
    """Écarts entre les gains de la copie de travail et le CSV publié (gains_v10.py, GV8) : doit être vide, sinon la mise à
    jour ramènerait d'anciens montants dans le catalogue publié."""
    return gains_v10.ecarts_copie(gains_v10.lignes(gains_v10.CSV_GAINS.read_text(encoding="utf-8")), catalog)


def corriger_siret_rna(champs_path, dry_run=False):
    """Recalcule `a_siret` et `a_rna` des seules démarches en attente des quatre parts du catalogue publiées (et de la copie
    de travail <carto>/app/app_demarches.json), à partir de `champs_export.jsonl`. N'écrit rien si une démarche enrichie
    devait changer. Aucun autre champ n'est touché ; ordre et format des fichiers conservés."""
    types = {}
    with open(champs_path, encoding="utf-8") as fh:
        for l in fh:
            n, ch = json.loads(l)
            types[n] = [c[0] for c in ch]
    fichiers = [f"{SITE}/app_demarches_{i}.json" for i in range(4)] + ([APP_FILE] if os.path.exists(APP_FILE) else [])
    bilan = {}
    donnees = {}
    for path in fichiers:
        cat = json.load(open(path, encoding="utf-8"))
        c = Counter()
        avant = json.dumps([x for x in cat if not x.get("enrichissement_en_attente")], ensure_ascii=False)
        for x in cat:
            if x["demarche"] not in types:
                c["en_attente_absentes_de_l_export" if x.get("enrichissement_en_attente") else "enrichies_absentes_de_l_export"] += 1
                continue
            s, r = presence_siret_rna(types[x["demarche"]])
            if not x.get("enrichissement_en_attente"):
                # Une démarche enrichie n'est jamais recalculée : un écart ne dit que son formulaire a changé depuis septembre.
                c["enrichies_formulaire_change_non_touchees"] += (s, r) != (x.get("a_siret"), x.get("a_rna"))
                continue
            cod = x.get("codification") or {}
            if "a_siret" in cod or "a_rna" in cod:
                # Valeur codifiée (codification_catalogue.py) : jamais recalculée ici.
                c["codifiees_non_touchees"] += 1
                continue
            if (s, r) == (x.get("a_siret"), x.get("a_rna")):
                continue
            c["modifiees"] += 1
            c["a_siret_1_vers_0"] += x.get("a_siret") == 1 and s == 0
            c["a_siret_0_vers_1"] += x.get("a_siret") != 1 and s == 1
            c["a_rna_0_vers_1"] += x.get("a_rna") != 1 and r == 1
            c["a_rna_1_vers_0"] += x.get("a_rna") == 1 and r == 0
            x["a_siret"], x["a_rna"] = s, r
        if json.dumps([x for x in cat if not x.get("enrichissement_en_attente")], ensure_ascii=False) != avant:
            log(f"ABANDON : une démarche enrichie aurait changé ({path}) : hors du périmètre. Aucun fichier modifié.")
            return 1
        bilan[path] = dict(c); donnees[path] = cat
        log(f"{path} : {dict(c)}")
    if dry_run:
        log("Aucune écriture (dry-run).")
        return 0
    for path, cat in donnees.items():
        if bilan[path].get("modifiees"):
            json.dump(cat, open(path, "w", encoding="utf-8"), ensure_ascii=False)
            log(f"Écrit : {path}")
    return 0


def fetch_fresh_export(tmp_path):
    url = f"https://www.data.gouv.fr/api/1/datasets/r/{RESOURCE_ID}"
    req = urllib.request.Request(url, headers={"User-Agent": "FORM2026-catalog-update/1"})
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp_path, "wb") as out:
        out.write(r.read())


def main():
    global DRY_RUN
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true",
                         help="Télécharge et calcule tout, journalise, n'écrit aucun fichier, "
                              "ne patche aucune page, ne commit rien.")
    parser.add_argument("--corriger-siret-rna", nargs="?", const=f"{CARTO}/assistant/champs_export.jsonl", metavar="CHAMPS",
                        help="Sans téléchargement : recalcule a_siret et a_rna des seules démarches en attente à partir de "
                             "champs_export.jsonl (défaut : <carto>/assistant/champs_export.jsonl).")
    args = parser.parse_args()
    DRY_RUN = args.dry_run
    if args.corriger_siret_rna:
        log(f"--- Correction de a_siret et a_rna des démarches en attente ({args.corriger_siret_rna}) ---")
        return corriger_siret_rna(args.corriger_siret_rna, DRY_RUN)

    log("--- Démarrage mise à jour mensuelle du catalogue des démarches ---")

    gz_path = "/tmp/_demarches_fresh.json.gz"
    try:
        fetch_fresh_export(gz_path)
    except Exception as e:
        log(f"ABANDON : téléchargement échoué ({e}). Aucun fichier modifié.")
        return 1

    try:
        with gzip.open(gz_path, "rb") as f:
            raw_bytes = f.read()
    except Exception as e:
        log(f"ABANDON : décompression échouée ({e}). Aucun fichier modifié.")
        return 1

    json_path = "/tmp/_demarches_fresh.json"
    with open(json_path, "wb") as f:
        f.write(raw_bytes)

    try:
        out = subprocess.run(
            ["jq", "-c", ".[] | {id, state, dossiersCount, datePublication, title, demarcheURL, service, types: (" + JQ_TYPES + ")}", json_path],
            capture_output=True, text=True, check=True,
        )
    except subprocess.CalledProcessError as e:
        log(f"ABANDON : extraction jq échouée ({e.stderr[:500]}). Aucun fichier modifié.")
        return 1

    fresh = {}
    for line in out.stdout.splitlines():
        d = json.loads(line)
        did = decode_id(d["id"])
        if did is None:
            continue
        fresh[did] = d

    if not fresh:
        log("ABANDON : export frais vide ou illisible. Aucun fichier modifié.")
        return 1
    log(f"Export frais chargé : {len(fresh)} démarches.")

    catalog = json.load(open(APP_FILE, encoding="utf-8"))
    perimes = gains_perimes(catalog)
    if perimes:
        log(f"ABANDON : la copie de travail porte {len(perimes)} gain(s) différents du CSV publié (ex. {perimes[:3]}). Aucun fichier "
            f"modifié. Correction : python3 scripts/gains_v10.py --propager --copie-de-travail {APP_FILE}")
        return 1
    by_id = {x["demarche"]: x for x in catalog}
    log(f"Catalogue actuel : {len(catalog)} démarches.")
    known_type_organisme = {x.get("type_organisme") for x in catalog}

    codifiees_avant = valeurs_codifiees(catalog)
    n_added = n_titres_nettoyes = 0
    kept, n_updated, n_removed = fusionner_export(catalog, fresh)

    existing_ids = set(by_id.keys())
    new_type_organisme = Counter()
    for did, f in fresh.items():
        if did in existing_ids or f["state"] not in ("publiee", "close"):
            continue
        # même règle d'inclusion que le corpus d'origine : exclut les démarches
        # publiées avant 2026 avec moins de 10 dossiers (laisse passer tout 2026
        # quel que soit le volume) — cf. note Méthodologie du projet.
        pub_date = (f.get("datePublication") or "")[:10]
        dossiers = f.get("dossiersCount") or 0
        if pub_date and pub_date < "2026-01-01" and dossiers < 10:
            continue
        rec = nouvelle_demarche(did, f)
        if rec["titre"] != f.get("title"):
            n_titres_nettoyes += 1
        kept.append(rec)
        n_added += 1
        new_type_organisme[rec["type_organisme"]] += 1

    log(f"Mises à jour (état/dossiers/date) : {n_updated}")
    log(f"Retirées (dépubliées ou disparues) : {n_removed}")
    log(f"Nouvelles démarches ajoutées (enrichissement en attente) : {n_added}")
    log(f"Répartition type_organisme des nouvelles démarches : {dict(new_type_organisme)}")
    log(f"Titres nettoyés (e-mail ou téléphone retiré) : {n_titres_nettoyes}")

    # contrôle de plausibilité : une valeur de type_organisme inconnue du corpus
    # existant mérite un avertissement (code non documenté, ou anomalie côté source)
    inconnues = set(new_type_organisme) - known_type_organisme
    if inconnues:
        log(f"AVERTISSEMENT : type_organisme inconnu(s) du corpus existant parmi les "
            f"nouvelles démarches : {sorted(str(v) for v in inconnues)}")

    # Aucune donnée de contact ne doit atteindre les données publiées, quel que soit le champ.
    kept = masquer_donnees(kept)
    abimees = codifiees_intactes(codifiees_avant, kept)
    if abimees:
        log(f"ABANDON : valeur codifiée effacée ou recalculée ({len(abimees)} démarche(s), ex. {abimees[:5]}). Aucun fichier modifié.")
        return 1

    if DRY_RUN:
        log(f"Aucune écriture (dry-run) : {len(kept)} démarches auraient été écrites dans "
            f"{APP_FILE} et redécoupées en 4 parts vers {SITE}.")
    else:
        json.dump(kept, open(APP_FILE, "w", encoding="utf-8"), ensure_ascii=False)
        log(f"Écrit : {APP_FILE} ({len(kept)} démarches)")

        # re-split en 4 parts (même découpage que l'existant : tranches contiguës égales)
        n = len(kept)
        n_parts = 4
        size = -(-n // n_parts)  # ceil
        for i in range(n_parts):
            part = kept[i * size:(i + 1) * size]
            path = f"{SITE}/app_demarches_{i}.json"
            json.dump(part, open(path, "w", encoding="utf-8"), ensure_ascii=False)
            log(f"Écrit : {path} ({len(part)} démarches)")

    # ---- recalcul des totaux codés en dur dans les 3 pages outils ----
    enrichis = [x for x in kept if x.get("gain_admin_central_v7") is not None]
    tot_dossiers_enrichis = sum(x["nb_dossiers"] for x in enrichis)
    n_enrichis = len(enrichis)
    by_niveau_n = {"simple": 0, "modere": 0, "complexe": 0}
    by_niveau_dos = {"simple": 0, "modere": 0, "complexe": 0}
    for x in enrichis:
        niv = x.get("niveau_brut_v7")
        if niv in by_niveau_n:
            by_niveau_n[niv] += 1
            by_niveau_dos[niv] += x["nb_dossiers"]

    log(f"Sous-ensemble enrichi (gain_admin_central_v7 connu) : {n_enrichis} démarches, "
        f"{tot_dossiers_enrichis} dossiers.")
    log(f"Répartition démarches : {by_niveau_n} | dossiers : {by_niveau_dos}")

    mix_dossiers = {k: round(v / tot_dossiers_enrichis, 4) for k, v in by_niveau_dos.items()}

    # --- patch de compteur-roi.html (source cartographie + copie déployée form2026-site) ---
    # PLAT n'est plus patché ici : c'est une constante externe fixe depuis l'alignement 2025
    # (voir le docstring en tête de fichier). Ne pas réintroduire un patch_plat() sans relire
    # la note .claude/skills/maj-demarches-form2026/SKILL.md du dépôt.
    log(f"mix_dossiers calculé : {mix_dossiers}")
    log(f"mix_demarches calculé : simple={by_niveau_n['simple']}/{n_enrichis}, "
        f"modere={by_niveau_n['modere']}/{n_enrichis}, complexe={by_niveau_n['complexe']}/{n_enrichis}")

    def patch_mix(path):
        s = open(path, encoding="utf-8").read()
        new_mix_dossiers = (
            "mix_dossiers:{simple:%s,modere:%s,complexe:%s}"
            % (mix_dossiers["simple"], mix_dossiers["modere"], mix_dossiers["complexe"])
        )
        new_mix_demarches = (
            "mix_demarches:{simple:%d/%d,modere:%d/%d,complexe:%d/%d}"
            % (by_niveau_n["simple"], n_enrichis, by_niveau_n["modere"], n_enrichis,
               by_niveau_n["complexe"], n_enrichis)
        )
        s2 = re.sub(r"mix_dossiers:\{[^}]*\}", new_mix_dossiers, s)
        s3 = re.sub(r"mix_demarches:\{[^}]*\}", new_mix_demarches, s2)
        if s3 != s:
            if DRY_RUN:
                log(f"mix_dossiers/mix_demarches auraient été mis à jour (dry-run) dans {path}")
            else:
                open(path, "w", encoding="utf-8").write(s3)
                log(f"mix_dossiers/mix_demarches mis à jour dans {path}")
        else:
            log(f"Avertissement : motifs mix_* non trouvés dans {path}")

    if DRY_RUN:
        for base in (CARTO, SITE):
            patch_mix(f"{base}/compteur-roi.html")
        log("Aucun commit (dry-run) : simulation terminée, aucun fichier modifié.")
    else:
        for base in (CARTO, SITE):
            patch_mix(f"{base}/compteur-roi.html")

        log("Fichiers écrits, aucun commit : à relire et à proposer par une PR depuis une branche.")

    log("--- Fin mise à jour mensuelle du catalogue : succès ---")
    return 0


if __name__ == "__main__" and "--selftest" in sys.argv:
    _selftest()
    sys.exit(0)

if __name__ == "__main__":
    sys.exit(main())
