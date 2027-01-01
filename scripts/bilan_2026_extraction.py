"""Bilan 2026 : lecture des sorties archivées et écriture de donnees/bilan-2026/bilan.json. Appelé par bilan_2026.py --extraire.

Les sources sont dans le répertoire de travail, hors du dépôt : ce module ne tourne donc que sur le poste de l'éditeur. Chaque jeu de
valeurs porte sa source, sa date et sa réserve. Les totaux annuels viennent du tableau validé, les mois des fichiers publiés : deux
lectures indépendantes, comparées ici puis dans test_bilan_2026.py. Un écart arrête l'extraction.
"""
import csv, json, re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
DOSSIER = RACINE / "donnees/bilan-2026"
U = {"nom": "Utilisation du service, data.gouv.fr", "url": "https://www.data.gouv.fr/datasets/utilisation-du-service-demarche-numerique-gouv-fr"}
D = {"nom": "Descriptif des démarches, data.gouv.fr", "url": "https://www.data.gouv.fr/datasets/descriptif-des-demarches-publiees-sur-demarche-numerique-gouv-fr"}
SPP = {"nom": "Expériences partagées par les usagers, data.gouv.fr", "url": "https://www.data.gouv.fr/datasets/64c062e02590f67d0f9f7201"}
FC = {"nom": "Statistiques d'usage de FranceConnect, data.gouv.fr", "url": "https://www.data.gouv.fr/datasets/statistiques-dusage-de-franceconnect"}
PC = {"nom": "Statistiques de ProConnect", "url": "https://www.proconnect.gouv.fr/stats"}
RDV = {"nom": "Statistiques de RDV Service Public", "url": "https://rdv.anct.gouv.fr/stats"}
INST = {"nom": "Pages de statistiques publiques des sept instances", "url": "https://demarche.numerique.gouv.fr/stats"}
JOUR = "2027-01-01"
ANS = ("2025", "2026")
ent = lambda s: int(re.sub(r"\D", "", s))
dec = lambda s: float(s.replace(",", "."))


def exige(vrai, message):
    if not vrai: raise SystemExit("Extraction arrêtée : " + message)


def extraire(carto):
    b = carto / "bilan_2026"; sorties = b / "sorties_20270101"; stats = carto / "exports/statistiques_20270101"
    lire = lambda n: (sorties / n).read_text(encoding="utf-8")
    tableau = (b / "TABLEAU_chiffres_20270101.md").read_text(encoding="utf-8")
    J = {}
    def jeu(cle, source, valeurs, reserve="", date=JOUR): J[cle] = {"source": source["nom"], "url": source["url"], "date": date, "reserve": reserve, "valeurs": valeurs}
    def ligne(nom):
        m = re.search(r"^\| " + re.escape(nom) + r" \|(.*)$", tableau, re.M); exige(m, f"« {nom} » absent du tableau validé")
        return [c.strip() for c in m[1].split("|")]
    def chercher(motif, texte, quoi):
        m = re.search(motif, texte, re.M); exige(m, f"{quoi} introuvable"); return m

    # Activité : une colonne de chaque fichier publié
    def colonne(prefixe, nom):
        f = [x for x in stats.glob("*.csv") if x.name.startswith(prefixe)]; exige(len(f) == 1, f"{prefixe} : {len(f)} fichier(s)")
        return {r["mois"]: int(r[nom] or 0) for r in csv.DictReader(f[0].open(encoding="utf-8-sig"))}
    mois = lambda c, a: [c[f"{a}-{m:02d}"] for m in range(1, 13)]
    R_SUP = "Dossiers terminés dont la suppression a eu lieu dans la période, quelle que soit l'année de leur traitement : ne pas les soustraire des dossiers déposés ni les ajouter aux dossiers traités."
    for cle, prefixe, nom, libelle, reserve in (
            ("deposes", "nb-dossiers-par-mois", "nb_dossiers_deposes_par_mois", "Dossiers déposés", ""),
            ("supprimes", "nb-dossiers-par-mois", "nb_dossiers_traites_supprimes_par_mois", "Dossiers traités supprimés", R_SUP),
            ("creees", "nb-procedures-creees", "nb_procedures_creees_par_mois", "Démarches créées", "Une démarche créée n'est pas toujours publiée."),
            ("closes", "nb-procedures-closes", "nb_procedures_closes_par_mois", "Démarches closes", "Ne vient pas du même fichier que les démarches publiées : ne pas soustraire l'une de l'autre.")):
        c = colonne(prefixe, nom); jeu(f"mois_{cle}", U, {a: mois(c, a) for a in ANS}, reserve)
        if cle == "supprimes":
            l = [ent(x) for x in chercher(r"^## Encart « Protéger.*?^\| Dossiers traités supprimés \|(.*?)$".replace(".*?^", r"[\s\S]*?^"), tableau, "suppressions")[1].split("|")[:3]]
            an = dict(zip(("2024", "2025", "2026"), l)); exige(sum(mois(c, "2024")) == an["2024"], "suppressions de 2024")
        else: an = dict(zip(ANS, map(ent, ligne(libelle)[:2])))
        for a in ANS: exige(sum(mois(c, a)) == an[a], f"{cle} {a} : mois {sum(mois(c, a))}, tableau {an[a]}")
        jeu(f"annee_{cle}", U, an, reserve)
    c = colonne("nb-dossiers-par-mois", "nb_dossiers_traites_par_mois"); t = ent(ligne("Dossiers traités")[1]); exige(sum(mois(c, "2026")) == t, "dossiers traités")
    jeu("annee_traites", U, {"2026": t}, "Série publiée depuis janvier 2026 seulement ; un minimum : les dossiers supprimés avant le relevé n'y sont pas.")
    c = colonne("nb-instructeurs-connectes", "nb_instructeurs_connectes_par_mois")
    jeu("instructeurs", U, {"novembre": {a: c[a + "-11"] for a in ANS}, "moyenne": {a: round(sum(mois(c, a)) / 12) for a in ANS}}, "Le début de la série de 2025 semble incomplet.")
    exige([ent(x) for x in ligne("Instructeurs connectés, novembre")[:2]] == [c[a + "-11"] for a in ANS], "instructeurs de novembre")

    # Publications, SIRET, champs : descriptif, date de publication corrigée
    R_PUB = "Tests écartés. Le fichier ne contient pas toutes les démarches publiées : des minimums. Une démarche republiée prend une nouvelle date ; l'ancienne est rétablie quand les données la donnent."
    P = {l.split(" ; ")[0]: l.split(" ; ") for l in lire("publications_par_mois_01.txt").splitlines() if re.match(r"20\d\d-\d\d ;", l)}
    jeu("mois_publiees", D, {a: [int(P[f"{a}-{m:02d}"][1]) for m in range(1, 13)] for a in ANS}, R_PUB)
    jeu("mois_siret", D, {a: [int(P[f"{a}-{m:02d}"][2]) for m in range(1, 13)] for a in ANS}, R_PUB + " Un SIRET qui publie sur plusieurs mois compte dans chacun : les mois ne s'additionnent pas.")
    S = {m[1]: m for m in re.finditer(r"^(20\d\d) ; (\d+) ; [\d.]+ % ; (\d+) ; (\d+)$", lire("siret_par_annee_01.txt"), re.M)}
    jeu("annee_siret", D, {"publiant": {a: int(S[a][4]) for a in ANS}, "nouveaux": {a: int(S[a][3]) for a in ANS}}, "Un SIRET désigne un établissement, pas un organisme.")
    for nom, k in (("SIRET nouveaux", "nouveaux"), ("SIRET ayant publié dans l'année", "publiant")):
        exige([ent(x) for x in ligne(nom)[1:3]] == [J["annee_siret"]["valeurs"][k][a] for a in ANS], nom)
    F = {m[1]: m for m in re.finditer(r"^(20\d\d) ; (\d+) ; (\d+) ; (\d+) ; (\d+) ; (\d+) ; ([\d.]+) %", lire("champs_par_annee_01.txt"), re.M)}
    jeu("champs", D, {a: {"demarches": int(F[a][2]), "total": int(F[a][3]), "a_tous": int(F[a][4]), "pieces": int(F[a][5]), "adaptent": dec(F[a][7])} for a in ANS},
        "Médianes par démarche, titres et explications non comptés. L'adaptation est lue dans l'état actuel des formulaires.")
    for a in ANS: exige(sum(J["mois_publiees"]["valeurs"][a]) == int(F[a][2]), f"publications {a}")
    comp = lire("comp_01.txt")
    m = chercher(r"champs reliés : (\d+) démarches sur (\d+), ([\d.]+) % ; (\{.*\})", comp, "champs reliés")
    jeu("champs_relies", D, {"demarches": int(m[1]), "actives": int(m[2]), "part": dec(m[3]), "sources": json.loads(m[4].replace("'", '"'))}, "Ce que le formulaire permet, pas ce que les usagers ont réellement évité de saisir.")
    m = chercher(r"(\d+) démarches actives ; de 31 à 50 champs et pièces : (\d+) ; affichent tout à tous : (\d+)", lire("formulaires_longs_01.txt"), "formulaires longs")
    jeu("formulaires_longs", D, {"demarches": int(m[2]), "affichent_tout": int(m[3])}, "Démarches actives de 31 à 50 champs et pièces, sans aucun champ conditionnel.")

    # Démarches : actives par année, listes de dix
    dem = lire("demarches_01.txt"); m = chercher(r"^(\d+) démarches ; (\d+) actives ; (\d+) datées de 2026", dem, "totaux des démarches")
    actives, corrigees = int(m[2]), int(m[3])
    jeu("actives", D, {"demarches": actives, "dates_corrigees": corrigees, "par_annee": {a: {"demarches": int(n), "dossiers": int(d)} for a, n, d in re.findall(r"^(20\d\d) ; (\d+) ; (\d+)$", dem, re.M)}},
        "Selon l'année de première publication connue. Dossiers reçus depuis la publication : pas les dossiers de l'année.")
    exige(int(m[2]) == J["champs_relies"]["valeurs"]["actives"], "deux populations de démarches actives")
    noms = json.loads((DOSSIER / "libelles.json").read_text(encoding="utf-8"))["demarches"]
    listes = {}
    for cle, titre in (("2026", "PUBLIÉES EN 2026"), ("actives", "ACTIVES"), ("debuts", "DEPUIS LES DÉBUTS")):
        bloc = dem[re.search("^" + titre, dem, re.M).start():].split("\n\n")[0].splitlines(); e = re.search(r"([\d.]+) % de (\d+)", bloc[0]); L = []
        for l in bloc[1:11]:
            n, num, etat, pub, cre = l.split(" ; ")[:5]; et = etat.split(); num = num.strip(); exige(num in noms, f"démarche {num} sans libellé")
            L.append({"numero": int(num), **noms[num], "dossiers": int(n), "etat": et[0], "etat_le": et[1] if len(et) > 1 else None, "publiee": pub.split()[1], "creee": cre.split()[1]})
        listes[cle] = {"part": dec(e[1]), "total": int(e[2]), "demarches": L}
    jeu("listes", D, listes, "Tests écartés, intitulés parfois abrégés.")

    # Ministère, nature, département : table des ministères du dépôt, jamais refaite
    X = json.loads(lire("croisement_01.json")); fam = [f["code"] for f in json.loads((RACINE / "donnees/assistant/ministeres.json").read_text(encoding="utf-8"))["familles"]]
    exige(set(X["T"]) - {"*", "non_renseigne"} <= set(fam), "ministère inconnu de ministeres.json")
    exige(X["T"]["*"]["*"][0] == actives, "croisement : population")
    jeu("croisement", D, {"totaux": X["T"], "departements": X["C"]}, "Totaux : démarches, dossiers, SIRET, démarches non situées, dossiers non situés, démarches sans SIRET. Départements : démarches, dossiers, SIRET. "
        "Ministère déclaré : une démarche qui en déclare plusieurs compte pour chacun. Dossiers reçus depuis l'ouverture de chaque démarche encore publiée.")

    # Politiques publiques
    pol = lire("politiques_01.txt"); Q = {m[1]: (int(m[2]), int(m[3]), int(m[4])) for m in re.finditer(r"^(\S.*?) ; (\d+) démarches ; (\d+) dossiers ; (\d+) départements", pol, re.M)}
    V = {}
    for cle, nom in (("casi", "Fonds de réarmement agricole (plan CASI)"), ("dermatose", "Fonds d'urgence dermatose et céréales"), ("msa", "Cotisations MSA"), ("naissance", "n° 140542"),
                     ("detr", "DETR et DSIL, démarche nationale (cumul)"), ("fonds_vert", "Fonds vert, démarches nationales ouvertes depuis mars 2025 (cumul)"), ("climat", "Dotation de solidarité, événements climatiques"),
                     ("sejour", "Étrangers, démarches de préfecture ouvertes en 2026"), ("appels", "Appels à projets et à manifestation d'intérêt, services de l'État"), ("education_routiere", "n° 146262"),
                     ("education_routiere_locales", "Versions locales, professions de l'éducation routière"), ("gazole", "Aide au gazole non routier du bâtiment"), ("elections", "Élections, démarches de préfecture"),
                     ("elections_pro", "Élections professionnelles de la fonction publique territoriale"), ("france_sante", "n° 147282")):
        exige(nom in Q, f"politique « {nom} » absente"); V[cle] = dict(zip(("demarches", "dossiers", "departements"), Q[nom]))
    m = chercher(r"départements couverts, guichets régionaux compris : (\d+) ; première publication (\S+)", pol, "départements du plan CASI")
    V["casi"].update(departements=int(m[1]), premiere=m[2])
    for cle, num in (("naissance", 140542), ("detr", 128030), ("education_routiere", 146262)): V[cle]["premiere"] = chercher(rf"^ +\d+ {num} (\S+)", pol, f"date de {num}")[1]
    jeu("politiques", D, V, "Repérage par les mots du titre. Démarches ouvertes en 2026, sauf DETR, DSIL et Fonds vert, comptés depuis 2025. Aucun total : portées différentes.")

    # Retours Services Publics +
    W = {}
    for a, bloc in zip(ANS, lire("retours_spp_01.txt").split("janvier à novembre :")[1:]):
        r = json.loads(re.search(r"\{.*?\}", bloc)[0].replace("'", '"')); ty = dict(re.findall(r"\('([^']+)', (\d+)\)", bloc))
        W[a] = {"total": int(bloc.split()[0]), "ressenti": r, "negatifs": {k: int(v) for k, v in re.findall(r"négatif, (.+?) : (\d+)", bloc)}, "avec_reponse": int(re.search(r"avec réponse : (\d+)", bloc)[1]),
                "prefecture_ou_sejour": sum(int(ty.get(k, 0)) for k in ("Préfecture", "Sous-préfecture", "ANEF"))}
    jeu("retours", SPP, W, "Janvier à novembre. Témoignages spontanés, non représentatifs ; effectifs seulement.", "2026-12-31")

    # Connexions
    def rang(l, nom): return 1 + sum(v > l[nom] for v in l.values())
    L = list(csv.reader((b / "pieces/franceconnect_top50_par_mois_20261120.csv").open(encoding="utf-8-sig")))[1:]; fc = {}
    for a, mm in (("2023", "10-2023"), ("2026", "10-2026")):
        nommes, total = {}, 0
        for r in (r for r in L if r[0] == mm):
            v = [x.replace(",", "") for x in r[1:] if re.fullmatch(r"\d+(,\d{3})*", x.strip())]; exige(v, f"FranceConnect : ligne sans nombre {r}"); total += int(v[-1])
            if not re.fullmatch(r"[\d,]*", r[1].strip()): nommes[r[1]] = int(v[-1])
        dn = [k for k in nommes if re.search(r"d[ée]marches?[ .-]*(simplifi|num[ée]rique)", k, re.I)]; exige(len(dn) == 1, f"FranceConnect {mm} : {dn}")
        fc[a] = {"connexions": nommes[dn[0]], "rang": rang(nommes, dn[0]), "total": total}
    jeu("franceconnect", FC, fc, "Octobre de chaque année ; 50 premiers services. Rang parmi les services nommés ; une ligne sans nom est placée devant. Rien de mars 2024 à octobre 2025.", "2026-12-31")
    import warnings, openpyxl
    warnings.simplefilter("ignore"); T = {a: {} for a in ANS}
    for s in openpyxl.load_workbook(b / "pieces/connexions_proconnect_mensuelles_20261231.xlsx", read_only=True):
        for n, d, v in list(s.iter_rows(values_only=True))[1:]:
            if d and str(d)[5:7] == "11" and str(d)[:4] in T:
                n = "DN" if n in ("demarches-simplifiees.fr", "Démarche Numérique") else n; T[str(d)[:4]][n] = T[str(d)[:4]].get(n, 0) + int(v)
    com = set(T["2025"]) & set(T["2026"])
    jeu("proconnect", PC, {**{a: {"connexions": T[a]["DN"], "rang": rang(T[a], "DN"), "total": sum(T[a].values()), "communs": sum(T[a][k] for k in com),
                                 "rdv": T[a]["RDV Service Public"] + T[a]["RDV Solidarites"]} for a in ANS}, "services_communs": len(com)},
        "Novembre de chaque année ; services d'au moins 2 500 connexions par mois.", "2026-12-31")
    for cle, n in (("franceconnect", "FranceConnect, octobre 2026"), ("proconnect", "ProConnect, novembre")):
        exige(f"{J[cle]['valeurs']['2026']['connexions']:,}".replace(",", " ") in " ".join(ligne(n)), n)

    # Relevés à l'œil, sans fichier de données : saisis ici, et ici seulement
    jeu("rdv", RDV, {"planifies_millions": {"2025": 2.12, "2026": 2.68}, "hausse_environ": 27, "service_public_seul_millions": {"2025": 0.36, "2026": 0.77}},
        "Ordres de grandeur lus sur le graphique public, captures du 31 décembre : toujours « environ ».", "2026-12-31")
    jeu("rdv_lieux", {"nom": "Carte publique des lieux de RDV Service Public et RDV Solidarités", "url": RDV["url"]}, {"lieux": 3360}, "Relevé de fin novembre 2026.", "2026-11-29")
    jeu("rappel_2025", {"nom": "Bilan 2025 de la plateforme", "url": INST["url"]}, {"deposes_millions": 4.3}, "Valeur arrondie, annoncée par la plateforme ; la page emploie la série de data.gouv.fr.")

    R = list(csv.DictReader((b / "releve_instances_20261231.csv").open(encoding="utf-8"), delimiter=";"))
    noms_i = {"Démarche Numérique (nationale)": "Instance nationale", "ADULLACT": "Collectivités adhérentes de l'ADULLACT", "Armées, internet": "Ministère des Armées, internet", "Hauts-de-France": "Collectivités des Hauts-de-France, à mai 2025"}
    jeu("instances", INST, [{"nom": noms_i.get(r["instance"], r["instance"]), "url": r["url"], "dossiers": int(r["dossiers_total"]), "demarches": int(r["demarches_total"])} for r in R],
        "Totaux depuis l'ouverture de chaque instance. Hauts-de-France : compteur de dossiers arrêté depuis mai 2025. Un minimum.", "2026-12-31")
    exige(f"{sum(int(r['dossiers_total']) for r in R):,}".replace(",", " ") in tableau, "total des instances")
    return {"objet": "Chiffres de la page bilan-2026.html, une seule source. Écrit par « python3 scripts/bilan_2026.py --extraire » depuis les sorties archivées, jamais à la main. Figé : hors de la mise à jour hebdomadaire.",
            "arrete_au": JOUR, "jeux": J}
