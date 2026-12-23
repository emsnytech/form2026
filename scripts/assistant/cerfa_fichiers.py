#!/usr/bin/env python3
"""Un fichier par CERFA : donnees/assistant/cerfa/<code>.json (consigne C2, point 4, décisions de Philippe du 23 décembre 2026).

    python3 scripts/assistant/cerfa_fichiers.py --check       contrôle (CI), n'écrit rien
    python3 scripts/assistant/cerfa_fichiers.py --selftest    cas faux : chacun doit faire échouer le contrôle
    python3 scripts/assistant/cerfa_fichiers.py --construire --strates <strates_C2.json> --journal <journal_C2/>
        --rapport-c1 <rapport_C1_20261223.md> --dila-formulaires <dila_formulaires.jsonl>
                                                              écrit les fichiers (poste de l'éditeur : lit le répertoire de travail)

Clé : le code (5 chiffres), jamais code*millésime ; le millésime lu est rangé à l'intérieur. Population : les codes du
registre CERFA de la DILA, plus ceux qui n'y sont pas mais que la DILA cite ou que le bloc data-cerfa analyse
(« hors_registre »). Les 68 analyses du bloc data-cerfa d'explorer.html sont migrées telles quelles dans « analyse.ligne »
(mêmes clés, même ordre, mêmes valeurs) avec leur rang dans le bloc.

Contrôles (--check) :
- CF1 le bloc data-cerfa réengendré depuis les fichiers (rangs, sérialisation compacte) est identique à l'octet au bloc
  de la page. La page n'est pas modifiée : un seul octet d'écart est un ÉCHEC, jamais un ajustement.
- CF2 la décision de classement est dans le fichier du code (« classement.decision », source depuis le 23 décembre 2026) ;
  « analyse.ligne.classement » en est la copie sans « titre_corrige » ; le bloc « statuts » de classement_cerfa_statuts.json
  en est l'export, dans l'ordre « classement.rang_statuts » (écrit par scripts/classement_cerfa.py).
- CF3 un fichier par code de la population, nommé par son code, avec les rubriques attendues ; aucun fichier en trop.
- CF4 volumétrie = telechargements_dila.csv (somme des versions) ; strate parmi les valeurs connues, avec ce qui l'a décidée.
"""
import csv, glob, json, re, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
DOSSIER = RACINE / "donnees" / "assistant" / "cerfa"
PAGE = RACINE / "explorer.html"
REGISTRE = RACINE / "donnees" / "assistant" / "cerfa_registre.json"
GISEMENT = RACINE / "donnees" / "assistant" / "gisement_dila.json"
MINISTERES = RACINE / "donnees" / "assistant" / "ministeres.json"
STATUTS = RACINE / "donnees" / "gains" / "classement_cerfa_statuts.json"
TELECH = RACINE / "donnees" / "gains" / "telechargements_dila.csv"
BLOC = re.compile(r'(<script type="application/json" id="data-cerfa">)(.*?)(</script>)', re.S)
RUBRIQUES = ("code", "identite", "rattachement", "dates", "strate", "volumetrie", "gisement", "definitions", "statut_analyse")
STRATES = {"A", "B", "C", "D", "E", "B (journal)", "E (journal)", "hors périmètre", "aucune ressource DILA"}
EXPORT_DILA = {"particuliers": "2026-12-08", "professionnels": "2026-12-08", "associations": "2026-05-20"}
REGLES = ("cinq règles de strates_service_en_ligne.py (consigne C2), lues dans l'export DILA brut ; A : ServiceEnLigneAlternatif "
          "sur la ressource ; B : la fiche parente porte un Téléservice ; C : un selNG seulement ; D : aucune fiche parente ; "
          "E : fiche parente sans service en ligne")
# Décisions de Philippe du 23 décembre 2026 sur des lignes du journal.
DECISIONS = {
    "16025": ("erreur", "opérateur privé agréé", "décision du 23 décembre 2026 : le service en ligne d'un organisme privé agréé compte comme un équivalent"),
    "16026": ("erreur", "opérateur privé agréé", "décision du 23 décembre 2026 : le service en ligne d'un organisme privé agréé compte comme un équivalent"),
}
CANDIDATS_DN = ("Numéro cité explicitement par une démarche DN publiée (export du 22 décembre 2026) : candidat à vérifier à la main, "
                "pas un critère (décision du 23 décembre 2026)")


def dump(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":"))


def lire_bloc(page):
    m = BLOC.search(page)
    return m, json.loads(m.group(2))


def telechargements():
    t = {}
    with open(TELECH, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            t[r["numero"]] = t.get(r["numero"], 0) + int(r["telechargements"])
    return t


def classement_attendu(statuts):
    return {k: {x: y for x, y in v.items() if x != "titre_corrige"} for k, v in statuts.items()}


def statuts_depuis_fichiers(fichiers):
    """Décisions de classement, clé « code*millésime » de l'analyse, dans l'ordre de l'export."""
    d = sorted((f["classement"]["rang_statuts"], f["analyse"]["ligne"]["cerfa"], f["classement"]["decision"])
               for f in fichiers.values() if "classement" in f)
    return {k: v for _, k, v in d}


def ecrire(code, fichier):
    (DOSSIER / f"{code}.json").write_text(json.dumps(fichier, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- construction (poste de l'éditeur)

def verdicts_c1(texte):
    out = {}
    for lab, v in (("Erreur", "erreur"), ("Partiel", "partiel"), ("À revoir", "à revoir"), ("Aucun service", "aucun")):
        ligne = re.search(r"^\| \*?\*?" + lab + r".*$", texte, re.M).group(0)
        for c in re.findall(r"\b(1\d{4})\b", ligne.split("|")[-2]):
            out[c] = v
    assert len(out) == 60, len(out)
    return out


def construire(args):
    a = lambda k: args[args.index(k) + 1]
    strates = json.load(open(a("--strates"), encoding="utf-8"))
    journal = sorted(glob.glob(f"{a('--journal')}/*.json"))
    c1 = verdicts_c1(open(a("--rapport-c1"), encoding="utf-8").read())
    formulaires = [json.loads(l) for l in open(a("--dila-formulaires"), encoding="utf-8")]
    absents_ref = {str(x.get("numero_cerfa") or "").split("*")[0].strip() for x in formulaires}
    explicites = json.load(open(a("--explicites"), encoding="utf-8")) if "--explicites" in args else {}

    reg = json.load(open(REGISTRE, encoding="utf-8"))
    versions = {}
    for v in reg["versions"]:
        versions.setdefault(v["code"], []).append(v)
    gis = json.load(open(GISEMENT, encoding="utf-8"))
    par_code_gis = {}
    for r, g in gis["ressources"].items():
        for c in re.findall(r"\b(\d{5})\b", g.get("cerfa") or ""):
            par_code_gis.setdefault(c, []).append((r, g))
    mins = json.load(open(MINISTERES, encoding="utf-8"))
    famille = {code: f["code"] for f in mins["familles"] for code in (f.get("codes_registre_dila") or [])}
    config = json.load(open(STATUTS, encoding="utf-8"))
    statuts = config["statuts"]
    rang_statuts = {k: i for i, k in enumerate(statuts)}
    retires = {k.split("*")[0]: v["motif"] for k, v in statuts.items() if v["statut"] == "retire"}
    page = PAGE.read_text(encoding="utf-8")
    _, lignes = lire_bloc(page)
    analyses = {l["cerfa"].split("*")[0]: (i, l) for i, l in enumerate(lignes)}
    assert len(analyses) == len(lignes), "deux analyses pour un même code"
    t = telechargements()
    rang = {c: i for i, c in enumerate(sorted((c for c in t if t[c] > 0), key=lambda c: (-t[c], c)), 1)}

    verifs = {}
    for c, v in c1.items():
        verifs.setdefault(c, []).append({"tirage": "C1", "date": "2026-12-23", "verdict": v, "source": "rapport_C1_20261223.md"})
    for f in journal:
        e = json.load(open(f, encoding="utf-8"))
        if "repris de C1" in (e.get("note") or ""):
            continue
        verifs.setdefault(e["code"], []).append({"tirage": e.get("tirage", "C2"), "date": e["date"], "verdict": e["verdict"],
                                                 "service_trouve": e.get("service_trouve"), "url": e.get("url"), "note": e.get("note"),
                                                 "methode": e.get("methode")})

    population = set(versions) | set(strates) | set(analyses)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    for vieux in DOSSIER.glob("*.json"):
        if vieux.stem not in population:
            vieux.unlink()
    for code in sorted(population):
        vs = sorted(versions.get(code, []), key=lambda v: v["version"])
        racine = next((v for v in vs if v.get("racine")), None)
        i_l = analyses.get(code)
        st = strates.get(code)
        if i_l:
            lu, src_lu = (i_l[1]["cerfa"].split("*")[1], "bloc data-cerfa (analyse)") if "*" in i_l[1]["cerfa"] else (None, "bloc data-cerfa (analyse sans millésime)")
        else:
            lu, src_lu = ((racine or {}).get("version"), "registre (version racine)" if racine else None)
        identite = {"millesime_lu": lu, "millesime_lu_source": src_lu,
                    "millesimes_registre": [v["version"] for v in vs], "titre": (racine or {}).get("Titre") or (i_l[1]["titre"] if i_l else None),
                    "url_pdf": (racine or {}).get("url"), "type": (racine or {}).get("type") if racine else "hors registre",
                    "hors_registre": racine is None}
        if i_l and racine and lu not in identite["millesimes_registre"]:
            identite["ecart_millesime"] = f"millésime analysé {lu or 'absent'} ; registre {', '.join(identite['millesimes_registre'])}"
        attributions = sorted({x for v in vs for x in (v.get("AttributionMinisterielle") or [])})
        ratt = {"attribution_registre": attributions, "familles": sorted({famille[x] for x in attributions if x in famille}),
                "familles_source": "ministeres.json (codes_registre_dila), 21 familles",
                "emetteur": (racine or {}).get("Emetteur"), "ressources_dila": (st or {}).get("ressources", []),
                "fiches_dila": (st or {}).get("fiches", []),
                "demarches_dn": json.loads(json.dumps(i_l[1].get("demarche_numerique_ids", []))) if i_l else []}
        if code in explicites:
            ratt["candidats_dn"] = {"note": CANDIDATS_DN, "demarches": [d[0] for d in explicites[code]["demarches"]]}
        src_reg = f"registre CERFA de la DILA, extraction du {reg['date_extraction']}"
        dates = {k: {"valeur": racine.get(k), "source": src_reg} for k in ("DateCreation", "DateEffet", "DateHomologation")} if racine else {}

        # Strate : cinq règles, puis ce que le journal établit (le verdict dit si un équivalent en ligne existe).
        if st:
            s = {"valeur": st["strate"], "regle": REGLES, "decidee_par": "cinq règles", "export_dila": EXPORT_DILA,
                 "services": [list(x) for x in st.get("services", [])], "alt": [list(x) for x in st.get("alt", [])]}
        else:
            s = {"valeur": "aucune ressource DILA", "regle": "aucune ressource de l'export DILA ne porte ce numéro (NumeroCerfa)",
                 "decidee_par": "export DILA", "export_dila": EXPORT_DILA}
        vv = verifs.get(code, [])
        if vv:
            s["verifications"] = vv
        dernier = vv[-1]["verdict"] if vv else None
        if code in DECISIONS:
            dernier, mention, motif = DECISIONS[code]
            s["mention"] = mention; s["decision"] = motif
        if s["valeur"] == "E" and code in retires:
            s.update(valeur="hors périmètre", decidee_par=f"classement_cerfa_statuts.json : {retires[code]}")
        elif dernier == "erreur" and s["valeur"] in ("D", "E", "aucune ressource DILA"):
            s.update(valeur="B (journal)", decidee_par="journal : un équivalent en ligne existe (verdict « erreur »)")
        elif dernier == "aucun" and s["valeur"] in ("A", "B", "C"):
            s.update(valeur="E (journal)", decidee_par="journal : aucun équivalent en ligne (verdict « aucun »)")
        elif dernier in ("partiel", "à revoir"):
            s["marque"] = dernier

        vol = t.get(code, 0)
        fichier = {
            "code": code,
            "identite": identite,
            "rattachement": ratt,
            "dates": dates,
            "strate": s,
            "volumetrie": {"telechargements": vol, "periode": "un an à fin 2024 (téléchargements sur formulaires.service-public.fr, toutes versions)",
                           "rang": rang.get(code), "source": "donnees/gains/telechargements_dila.csv"},
            "gisement": {"pivot_local": sorted({p for _, g in par_code_gis.get(code, []) for p in g.get("pivot", [])}),
                         "nb_etapes": sorted({str(g["etapes"].get("n", g["etapes"].get("texte"))) for _, g in par_code_gis.get(code, []) if g.get("etapes")}),
                         "ressources": sorted(r for r, _ in par_code_gis.get(code, [])),
                         "source": f"gisement_dila.json (export DILA : {gis['dates_export']})"},
            "definitions": {"absent_dila_formulaires": code not in absents_ref,
                            "absent_dila_formulaires_definition": "code absent de dila_formulaires.jsonl (numero_cerfa, texte avant « * ») : 622 codes du registre",
                            "cite_par_aucune_fiche": not (st or {}).get("fiches"),
                            "cite_par_aucune_fiche_definition": "aucune fiche F de l'export DILA ne cite une ressource R portant ce numéro"},
            "statut_analyse": "analysée" if i_l else "non analysée",
        }
        if i_l and i_l[1]["cerfa"] in statuts:
            fichier["classement"] = {"decision": statuts[i_l[1]["cerfa"]], "rang_statuts": rang_statuts[i_l[1]["cerfa"]],
                                     "date_examen": config["date_examen"],
                                     "source": "décision de l'éditeur ; classement_cerfa_statuts.json (bloc statuts) en est l'export"}
        if i_l:
            fichier["analyse"] = {"rang_bloc": i_l[0], "source": "bloc data-cerfa d'explorer.html, migré le 23 décembre 2026", "ligne": i_l[1]}
        ecrire(code, fichier)
    print(f"{len(population)} fichiers écrits dans {DOSSIER.relative_to(RACINE)} ({len(analyses)} analysés)")


# ---------------------------------------------------------------- contrôle

def charger():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(DOSSIER.glob("*.json"))}, \
        {p.stem: p.name for p in DOSSIER.glob("*.json")}


def reengendrer(fichiers):
    a = sorted((f["analyse"]["rang_bloc"], f["analyse"]["ligne"]) for f in fichiers.values() if "analyse" in f)
    return dump([l for _, l in a])


def controler(fichiers, page, statuts, noms=None):
    ecarts = []
    m, lignes = lire_bloc(page)
    texte = reengendrer(fichiers)
    if texte != m.group(2):
        i = next((k for k, (x, y) in enumerate(zip(texte, m.group(2))) if x != y), min(len(texte), len(m.group(2))))
        ecarts.append(f"CF1 bloc data-cerfa réengendré différent de la page à l'octet {i} (longueurs {len(texte)} / {len(m.group(2))})")
    rangs = sorted(f["analyse"]["rang_bloc"] for f in fichiers.values() if "analyse" in f)
    if rangs != list(range(len(lignes))):
        ecarts.append(f"CF1 rangs du bloc incomplets ou en double ({len(rangs)} analyses pour {len(lignes)} lignes)")
    for code, f in fichiers.items():
        l = (f.get("analyse") or {}).get("ligne")
        dec = (f.get("classement") or {}).get("decision")
        if dec is not None and not l:
            ecarts.append(f"CF2 {code} : décision de classement sans analyse")
        elif l and dec is not None and l.get("classement") != classement_attendu({0: dec})[0]:
            ecarts.append(f"CF2 {code} : analyse.ligne.classement différent de classement.decision")
        elif l and dec is None and "classement" in l:
            ecarts.append(f"CF2 {code} : classement dans la ligne sans décision")
    exp = statuts_depuis_fichiers(fichiers)
    if list(statuts.items()) != list(exp.items()):
        ecarts.append("CF2 le bloc statuts de classement_cerfa_statuts.json n'est pas l'export des fichiers (relancer classement_cerfa.py)")
    reg = {v["code"] for v in json.load(open(REGISTRE, encoding="utf-8"))["versions"]}
    if reg - set(fichiers):
        ecarts.append(f"CF3 codes du registre sans fichier : {len(reg - set(fichiers))} (ex. {sorted(reg - set(fichiers))[:3]})")
    t = telechargements()
    for code, f in fichiers.items():
        if noms is not None and noms.get(code) != f"{code}.json":
            ecarts.append(f"CF3 {code} : nom de fichier")
        if f.get("code") != code or any(r not in f for r in RUBRIQUES):
            ecarts.append(f"CF3 {code} : code ou rubrique manquante")
            continue
        if f["identite"]["hors_registre"] == (code in reg):
            ecarts.append(f"CF3 {code} : hors_registre faux")
        if f["volumetrie"]["telechargements"] != t.get(code, 0):
            ecarts.append(f"CF4 {code} : volumétrie {f['volumetrie']['telechargements']} ≠ {t.get(code, 0)}")
        if f["strate"].get("valeur") not in STRATES or not f["strate"].get("decidee_par"):
            ecarts.append(f"CF4 {code} : strate inconnue ou sans décision")
    return ecarts


def main():
    args = sys.argv[1:]
    if "--construire" in args:
        return construire(args)
    page = PAGE.read_text(encoding="utf-8")
    statuts = json.load(open(STATUTS, encoding="utf-8"))["statuts"]
    fichiers, noms = charger()
    if "--selftest" in args:
        import copy
        base = controler(fichiers, page, statuts, noms)
        ok = not base
        print(("OK      " if ok else "ÉCHEC   ") + "fichiers réels : aucun écart" + ("" if ok else f" — {base[:3]}"))
        un = next(c for c, f in fichiers.items() if "analyse" in f and "classement" in f["analyse"]["ligne"])
        def cas(nom, f_mod=None, p_mod=None, s_mod=None):
            nonlocal ok
            e = controler(f_mod if f_mod is not None else fichiers, p_mod or page, s_mod or statuts)
            print(("OK      " if e else "ÉCHEC   ") + f"cas faux vu : {nom}" + (f" ({e[0][:90]})" if e else "")); ok &= bool(e)
        f1 = copy.deepcopy(fichiers); f1[un]["analyse"]["ligne"]["titre"] += " "
        cas("un octet ajouté au titre d'une analyse", f1)
        f2 = copy.deepcopy(fichiers); l = f2[un]["analyse"]["ligne"]; k = list(l); l2 = {k[1]: l[k[1]], k[0]: l[k[0]], **{x: l[x] for x in k[2:]}}
        f2[un]["analyse"]["ligne"] = l2
        cas("deux clés d'une analyse interverties", f2)
        f3 = copy.deepcopy(fichiers); del f3[un]
        cas("un fichier analysé retiré", f3)
        s4 = copy.deepcopy(statuts); s4[fichiers[un]["analyse"]["ligne"]["cerfa"]]["statut"] = "autre"
        cas("export des statuts changé à la main", s_mod=s4)
        f4 = copy.deepcopy(fichiers); f4[un]["classement"]["decision"]["statut"] = "autre"
        cas("décision changée sans relancer classement_cerfa.py", f4)
        f5 = copy.deepcopy(fichiers); c5 = next(c for c, f in fichiers.items() if f["volumetrie"]["telechargements"]); f5[c5]["volumetrie"]["telechargements"] += 1
        cas("volumétrie changée", f5)
        f6 = copy.deepcopy(fichiers); f6[c5]["strate"]["valeur"] = "N"
        cas("strate N (abandonnée)", f6)
        sys.exit(0 if ok else 1)
    ecarts = controler(fichiers, page, statuts, noms)
    for e in ecarts:
        print("ÉCHEC  ", e)
    n_a = sum("analyse" in f for f in fichiers.values())
    print(f"Fichiers CERFA : {len(fichiers)} fichiers, {n_a} analyses ; {len(ecarts)} écart(s)"
          + ("" if ecarts else " ; bloc data-cerfa réengendré identique à l'octet"))
    sys.exit(1 if ecarts else 0)


if __name__ == "__main__":
    main()
