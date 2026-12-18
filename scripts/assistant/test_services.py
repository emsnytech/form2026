#!/usr/bin/env python3
"""Contrôles du référentiel des services de Démarche Numérique (services_dn.json, champ `sv` de l'index).

    python3 scripts/assistant/test_services.py                  # données publiées du dépôt (CI)
    python3 scripts/assistant/test_services.py --dossier <d>    # copies faussées (test_mutations.py)
    python3 scripts/assistant/test_services.py --jeu [--script <services_dn.py>]
        # recalcule les services sur le jeu figé du Loiret (jeux_test/services_loiret.json, sans slim) avec le script donné
        # (copie faussée par test_mutations.py), puis applique les mêmes contrôles

Règles (consigne « carte des démarches par département », phase 2, et § 7 du rapport de phase 1) :
- SV1 chaque démarche du périmètre (locale `po = dep`, ouverte) a un `sv` qui désigne un service qui la liste ; aucune autre ;
- SV2 le service d'une démarche est dans le département du code postal de son adresse (D4) : jamais service.departement ;
- SV3 chaque lieu est dans le territoire de son département (boîtes métropole, DROM, COM) ; l'adresse d'un lieu est du même
  département que son service ;
- SV4 tailles : services_dn.json < 600 Ko, champ `sv` < 150 Ko dans index.json ;
- SV5 un SIRET de ministère ou de test n'est jamais le SIRET d'un service (00000000000000, 11000201100044, 11001401600015,
  11004601800013 de la Culture, qui n'est écarté que par le critère « premier département ≥ 80 % ») ;
- SV6 un nom de service tiré de l'Annuaire est celui d'une fiche du même SIRET et du même département ;
- SV7 Loiret contre l'attendu corrigé de la consigne (D2') : fusions et séparations ;
- SV8 les cinq cas de D2' (intitulé, nom du service et SIRET en conflit) ; SV8b (jeu figé) la règle seule, sans corrections ;
- SV9 aucune adresse électronique ni aucun numéro de téléphone dans services_dn.json ;
- SV11 intitulés de préfecture ou de DDT sous un SIRET de collectivité ou d'un autre service (relecture de la PR A) :
  rendus à la préfecture ou à la DDT ; les Archives départementales restent au Conseil départemental ;
- SV12 codes postaux dont les trois premiers chiffres ne sont pas le département (relecture de la PR B) : Saint-Martin
  (97150) dans le 978, Saint-Barthélemy (97133) dans le 977, codes CEDEX de La Réunion (977xx, 978xx) dans le 974 ;
- SV10 services_corrections.json : sous son plafond, chaque correction a sa remarque, sa décision et une identité complète ;
- SV14 champ `dl` (département du lieu, PR F) : seulement sur une démarche de portée « dep », quand il diffère de `dep` ; égal au département du service
  (services_dn.json) ; jamais sur un service régional, de plusieurs départements ou national, ni sur un opérateur national
  (operateurs_nationaux.json, s'il existe) ; jamais sur une démarche dont le titre nomme le département de `dep` sans
  nommer celui du lieu ;
- SV16 ministères (PR H) : ministeres.json ne met aucun libellé (normalisé : apostrophe, espaces, casse) dans deux familles,
  a des codes uniques, ses familles dans l'ordre du filtre (ministères, autres déclarations, « Non renseigné » unique, en
  dernier) ; services_dn.json en porte la copie ; chaque démarche du référentiel a le ou les rangs de ses familles, une fois
  chacune (rang seul, ou liste triée d'au moins deux rangs distincts), égaux au recalcul depuis le catalogue et le champ z
  de l'index (données publiées), ou depuis les libellés du jeu figé ; sur le descriptif du 8 décembre 2026, les comptes du
  rapport de la PR H (1 902 démarches de l'index sans ministère, 570 à plusieurs familles, 574 depuis la famille « transports »
  du 17 décembre 2026) sont retrouvés ;
- SV15 ENSM de Prémanon (PR C2) : les cinq démarches de formation sans SIRET (portée inconnue) sont dans le Jura, au service
  du SIRET 19740068200021, avec le « Service accueil » (DN-129003) ; l'établissement de Chamonix reste un autre service ;
- SV13 operateurs_nationaux.json (PR C) : non vide, sous son plafond, chaque entrée complète (clé SIRET ou SIREN, nom, remarque,
  décision) et désigne au moins un service ; « operateurs_nationaux » de services_dn.json est exactement l'ensemble des
  services dont le SIRET est dans la liste (données publiées seulement : le jeu du Loiret n'a pas d'opérateur national) ;
  chaque opérateur arbitré (OPERATEURS_ARBITRES : PR C et C2) a sa clé et un service marqué.

Sortie : « OK » ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. Lancé en CI (controle-fiches.yml) et par maj.py.
"""
import argparse, importlib.util, json, re, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI)); sys.path.insert(1, str(ICI.parent))
import services as S  # noqa: E402
from retirer_contacts import ADRESSE, TELEPHONE, AUTORISE, _fictif  # noqa: E402

D = S.D
compte = {"OK": 0, "ÉCHEC": 0}


def dit(ok, phrase, detail=""):
    n = "OK" if ok else "ÉCHEC"; compte[n] += 1
    print(f"{n:8}{phrase}" + (f" — {detail}" if detail and not ok else ""))


INTERDITS = {"00000000000000": "SIRET de test", "11000201100044": "ministère (Transition écologique, DDT de 29 départements)",
             "11001401600015": "ministère de l'Intérieur", "11004601800013": "ministère de la Culture (DRAC de 19 départements)"}
# Attendu du Loiret (consigne de phase 2, D2', « attendu du Loiret corrigé ») : numéros DN au 8 décembre 2026.
ENSEMBLE = {
    "ARS Centre-Val de Loire, toutes ses écritures": [40319, 48673, 49368, 60978, 80055, 93132, 100972, 112607, 136119, 151903, 153060, 156882, 160602],
    "préfecture du Loiret (préfecture, Direction des Migrations, SCPPAT) et les 9 « Préfectures » des taxis": [25893, 25894, 25896, 25898, 25899, 25901, 27672, 152933, 153255, 28780, 59096, 65173, 86748, 110022],
    "DDT du Loiret (quatre écritures) et le Bureau de l'Éducation Routière": [36513, 42505, 43447, 147106, 10460, 14600, 51712, 139881],
    "DSDEN du Loiret": [104148, 136267],
    "DREETS Centre-Val de Loire (deux SIRET)": [110233, 53545, 111037, 162036],
    "DRAJES et les 7 « Rectorat » de la Cité Coligny": [95786, 100436, 127084, 131405, 48649, 48798, 48801, 48804, 48805],
    "rectorat d'Orléans-Tours, rue Saint-Étienne": [103464, 93613, 97585],
    "préfecture de région et le SGAR (« Préfecture de la région Centre-Val de Loire »)": [44173, 53949, 60541, 109274, 160312],
    "Conseil départemental et les « Préfecture du Loiret » des Archives départementales": [134291, 134320, 11328],
}
SEPARES = {
    "Collège Montesquieu, Commune de Châtenoy, Lycée Rémi Belleau, Université d'Orléans : quatre services": [122208, 21452, 163306, 156178],
    "services régionaux (ARS, DRAAF, DREAL, DREETS, DRAJES, préfecture de région) hors de la préfecture du Loiret": [25894, 100972, 122764, 9418, 110233, 95786, 109274],
    "rectorat (rue Saint-Étienne) et DRAJES (Cité Coligny) : deux services": [103464, 95786],
    "Lycée Rémi Belleau hors du rectorat, dont il emploie le SIRET (établissement nommé)": [163306, 103464],
}
AILLEURS = {136948: "DSDEN de Loir-et-Cher (Blois) : département 41, pas 45"}
D2 = {25894: ("17450001700010", "« Préfectures » (taxis, SIRET de la DDT) → préfecture du Loiret (correction éditoriale)"),
      44173: ("17450000900017", "« Préfecture de la région » (SGAR, SIRET du Conseil régional) → préfecture de région"),
      134291: ("22450001700013", "« Préfecture du Loiret » (Archives départementales) → Conseil départemental"),
      127084: ("17450430800076", "« Rectorat » (DRAJES, Cité Coligny) → DRAJES"),
      36513: ("13001100000010", "Bureau de l'Éducation Routière → DDT")}
# Relecture de la PR A (#146) : intitulés de préfecture ou de DDT sous le SIRET d'une collectivité ou d'un autre service, dont
# le nom de service n'était pas reconnu. (famille attendue, SIRET attendu ou None, SIRET interdit)
PREF_DDT = {129287: ("préfecture", None, "22240001200019", "Dordogne, « Bureau des Migrations… » (règle)"),
            138517: ("préfecture", None, "22030001600080", "Allier, « Direction de la coordination des politiques publiques » (règle)"),
            157483: ("préfecture", None, "22410001600019", "Loir-et-Cher, « Direction de la légalité et de la citoyenneté » (règle)"),
            99467: ("préfecture", None, "22410001600019", "Loir-et-Cher, « Bureau des collectivités locales » (règle)"),
            87116: ("préfecture", "17410001600016", None, "Loir-et-Cher, « Bureau de la cohésion… » (correction)"),
            37478: ("préfecture", None, "13000893100011", "Hautes-Pyrénées, « Direction de la citoyenneté… » sous le SIRET de la DDT (règle)"),
            101278: ("direction départementale", "13001211500015", None, "DDT95 (louveterie) : DDT du Val-d'Oise (correction)"),
            158594: ("direction départementale", "13000997000158", None, "DDTM du Nord (correction)")}
# Relecture de la PR B (#147) : codes postaux dont les trois premiers chiffres ne sont pas le département. Saint-Martin
# (97150) → 978 ; codes CEDEX de La Réunion (97702, 97743, 97822) → 974. Attentes écrites ici, jamais tirées de services.py.
TERRITOIRES = {135041: "978", 45502: "978", 161007: "978", 148226: "974", 97636: "974", 55348: "974", 132130: "974"}
CP_ATTENDUS = {"97150": "978", "97133": "977", "97702": "974", "97743": "974", "97822": "974", "97110": "971", "97500": "975", "98713": "987"}
# Opérateurs nationaux arbitrés par l'éditeur : PR C (trois cas connus) et PR C2 (sept ajouts, FranceAgriMer en deux SIRET)
OPERATEURS_ARBITRES = {"90772288800019": "Health Data Hub", "18751275100020": "Agence du Numérique en Santé", "19753471200017": "Cnam-Intec",
                       "13000636400686": "FranceAgriMer", "13000636400181": "FranceAgriMer (Corse)", "18009004500014": "Caisse nationale militaire de sécurité sociale",
                       "18000701500019": "Office national des combattants et victimes de guerre", "18006103800014": "Institut national de sécurité routière",
                       "18000608200077": "Agence pour l'enseignement français à l'étranger", "13002512500027": "Centre national de ressources et de résilience",
                       "19753463900020": "Institut national du service public"}
ENSM = {"siret": "19740068200021", "dep": "39", "formation": (50316, 37905, 55693, 44733, 55718), "accueil": 129003, "chamonix": "19740068200013"}
ARCHIVES = {136109: "22340001100076", 139098: "22660001300016", 138856: "22950127500015", 136954: "22540001900785"}


def controles(pub, sv, perim, adresses, ann, corr, taille=None, taille_sv=None, brut=""):
    """pub : services_dn.json ; sv : {DN-id: rang} ; perim : ids du périmètre ; adresses : {DN-id: adresse publiée}."""
    sx = pub["services"]; ou = {}
    for i, x in enumerate(sx):
        for d in x[7]: ou["DN-%d" % d[0]] = i
    mauvais = [i for i in perim if sv.get(i) is None or ou.get(i) != sv.get(i)] + [i for i in sv if i not in perim]
    dit(not mauvais, f"SV1 chaque démarche du périmètre ({len(perim)}) a un sv qui désigne son service, aucune autre n'en a", ", ".join(mauvais[:8]))
    hors = []
    for i in perim:
        a = adresses.get(i) or ""
        dcp = S.dep_cp(S.cp(a)) if a else None
        if dcp and i in ou and not S.adresse_de_gestion(a, sx[ou[i]][0]) and dcp != sx[ou[i]][0]: hors.append(f"{i} (adresse {dcp}, service {sx[ou[i]][0]})")
    dit(not hors, "SV2 le service de chaque démarche est dans le département du code postal de son adresse (D4, jamais service.departement)",
        f"{len(hors)} : " + ", ".join(hors[:6]))
    pts = [f"{x[0]} {x[1][:30]}" for x in sx for l in x[6] if not S.dans_boite(x[0], l[0], l[1])]
    pts += [f"{x[0]} {x[1][:30]} ({l[2][-25:]})" for x in sx for l in x[6] if l[2] and S.dep_cp(S.cp(l[2])) not in (None, x[0]) and not S.adresse_de_gestion(l[2], x[0])]
    dit(not pts, "SV3 chaque lieu est dans le territoire de son département, et son adresse aussi", f"{len(pts)} : " + " ; ".join(pts[:5]))
    if taille is not None:
        dit(taille < 600 * 1024 and taille_sv < 150 * 1024, f"SV4 tailles : services_dn.json {taille // 1024} Ko (< 600), champ sv {taille_sv // 1024} Ko (< 150)")
    pris = [f"{x[5]} ({INTERDITS[x[5]]})" for x in sx if x[5] in INTERDITS]
    dit(not pris, "SV5 aucun SIRET de ministère ni de test n'est le SIRET d'un service", ", ".join(sorted(set(pris))))
    noms = [f"{x[0]} {x[1][:40]}" for x in sx if x[2] and x[1] not in {a[0] for a in ann["siret"].get(x[5], []) if a[2] == x[0]}]
    dit(not noms, "SV6 un nom tiré de l'Annuaire est celui d'une fiche du même SIRET et du même département", f"{len(noms)} : " + " ; ".join(noms[:5]))
    # SV7 : Loiret
    def svc(n): return ou.get("DN-%d" % n)
    err = []
    for quoi, ids in ENSEMBLE.items():
        l = {svc(n) for n in ids if "DN-%d" % n in perim}
        if len(l) != 1 or None in l: err.append(f"{quoi} : {len(l)} services")
    for quoi, ids in SEPARES.items():
        l = [svc(n) for n in ids if "DN-%d" % n in perim]
        if len(set(l)) != len(l): err.append(f"{quoi} : réunis")
    for n, quoi in AILLEURS.items():
        if "DN-%d" % n in perim and svc(n) is not None and sx[svc(n)][0] == "45": err.append(quoi)
    present = sum("DN-%d" % n in perim for ids in list(ENSEMBLE.values()) + list(SEPARES.values()) for n in ids)
    dit(not err and present >= 40, f"SV7 Loiret contre l'attendu corrigé ({len(ENSEMBLE)} fusions, {len(SEPARES) + len(AILLEURS)} séparations, {present} démarches présentes)", " ; ".join(err))
    err = [quoi for n, (siret, quoi) in D2.items() if "DN-%d" % n in perim and (svc(n) is None or sx[svc(n)][5] != siret)]
    dit(not err, "SV8 les cinq cas de D2' (intitulé, nom du service et SIRET en conflit)", " ; ".join(err))
    err = []
    for n, (fam, siret, pas, quoi) in PREF_DDT.items():
        i = svc(n)
        if "DN-%d" % n not in perim: continue
        x = sx[i] if i is not None else None
        if x is None or pub["familles"][x[3]] != fam or (siret and x[5] != siret) or (pas and x[5] == pas): err.append(quoi)
    err += [f"Archives DN-{n} hors du Conseil départemental" for n, s in ARCHIVES.items() if "DN-%d" % n in perim and (svc(n) is None or sx[svc(n)][5] != s)]
    vus = sum("DN-%d" % n in perim for n in list(PREF_DDT) + list(ARCHIVES))
    dit(not err and vus >= 10, f"SV11 intitulés de préfecture ou de DDT sous un SIRET de collectivité ou d'un autre service ({vus} démarches) ; Archives départementales au Conseil départemental",
        " ; ".join(err))
    err = [f"code postal {c} → {S.dep_cp(c)} (attendu {d})" for c, d in CP_ATTENDUS.items() if S.dep_cp(c) != d]
    err += [f"DN-{n} dans le {sx[svc(n)][0]} (attendu {d})" for n, d in TERRITOIRES.items() if "DN-%d" % n in perim and (svc(n) is None or sx[svc(n)][0] != d)]
    err += [f"{x[1][:40]} : lieu au nord de 17° N ({l[2][-30:]})" for x in sx if x[0] == "971" for l in x[6] if l[0] > 17]
    vus = sum("DN-%d" % n in perim for n in TERRITOIRES)
    dit(not err and vus >= 5, f"SV12 Saint-Martin (97150) et Saint-Barthélemy (97133) hors du 971, codes CEDEX de La Réunion (977xx, 978xx) dans le 974 ({vus} démarches) ; aucun lieu du 971 à Saint-Martin",
        " ; ".join(err[:6]))
    contact = [m.group(0) for m in ADRESSE.finditer(brut) if not AUTORISE.search(m.group(0))] + [m.group(0) for m in TELEPHONE.finditer(brut) if not _fictif(m.group(0))]
    dit(not contact, "SV9 aucune adresse électronique ni aucun numéro de téléphone dans services_dn.json", f"{len(contact)} donnée(s) de contact")
    l = corr["corrections"]
    bad = [c.get("intitule", "?") for c in l if not (c.get("remarque") and c.get("decide") and (c.get("siret") or (c.get("siret") == "" and c.get("portee_inconnue"))) and c.get("intitule")
                                                     and (c["identite"].get("siret") or c["identite"].get("intitule")) and c["identite"].get("famille"))]
    nm = corr.get("noms", [])
    bad += [c.get("nom", "?") for c in nm if not (c.get("remarque") and c.get("decide") and c.get("siret") and c.get("departement") and c.get("nom"))]
    dit(len(l) + len(nm) <= corr["plafond"] and not bad, f"SV10 services_corrections.json : {len(l)} corrections et {len(nm)} nom(s) (plafond {corr['plafond']}), chacun complet ; "
        f"SIRET vide seulement avec « portee_inconnue » ({sum(1 for c in l if c.get('siret') == '')})", ", ".join(bad))
    # SV15 : ENSM de Prémanon
    err = []
    vus = [n for n in ENSM["formation"] if "DN-%d" % n in perim]
    k = {svc(n) for n in vus + [ENSM["accueil"]] if "DN-%d" % n in perim}
    if len(vus) != len(ENSM["formation"]): err.append(f"{len(vus)} démarches de formation sur {len(ENSM['formation'])} dans le référentiel")
    if len(k) != 1 or None in k: err.append(f"{len(k)} services pour la formation et l'accueil")
    elif sx[next(iter(k))][5] != ENSM["siret"] or sx[next(iter(k))][0] != ENSM["dep"]: err.append(f"service {sx[next(iter(k))][5]} ({sx[next(iter(k))][0]})")
    elif any(x[5] == ENSM["chamonix"] for x in [sx[next(iter(k))]]): err.append("réuni avec Chamonix")
    if "DN-%d" % ENSM["accueil"] in perim:
        dit(not err, f"SV15 ENSM de Prémanon : {len(vus)} démarches de formation sans SIRET et le « Service accueil » au service {ENSM['siret']} du Jura", " ; ".join(err))


def controle_dl(pub, lignes, ops):
    """lignes : (id, dep, titre, dl, rang du service, portée) des démarches du périmètre."""
    sx = pub["services"]; F = pub["familles"]; err = {"portée autre que dep": [], "égal à dep": [], "autre que le lieu": [], "service régional ou national": [], "opérateur": [], "titre": []}
    regionales = {"service régional de l'État", "rectorat ou académie", "préfecture (région)", "collectivité : Région / collectivité unique"}
    for i, dep, titre, dl, k, po in lignes:
        if not dl: continue
        if po != "dep": err["portée autre que dep"].append(i)
        x = sx[k] if k is not None else None
        if dl == dep: err["égal à dep"].append(i)
        if x is None or dl != x[0]: err["autre que le lieu"].append(i)
        if x is not None and (x[4] in ("reg", "multi", "nat") or F[x[3]] in regionales): err["service régional ou national"].append(i)
        if x is not None and x[5] and (x[5] in ops or x[5][:9] in ops): err["opérateur"].append(i)
        t = " " + S.nrm(titre) + " "
        nomme = lambda d: S.DEPMOD._dans(titre, titre=True)[0] == d or (d in S.DEPMOD.DEPARTEMENTS and " " + S.nrm(S.DEPMOD.DEPARTEMENTS[d]) + " " in t)
        if dep and nomme(dep) and not nomme(dl): err["titre"].append(i)
    n = sum(1 for l in lignes if l[3])
    dit(not any(err.values()), f"SV14 champ dl ({n} démarches) : seulement sur une démarche de portée dep, s'il diffère de dep, égal au département du lieu, jamais sur un service régional ou national, "
        "un opérateur national, ni un titre qui nomme le département de dep", " ; ".join(f"{k} : {', '.join(v[:4])}" for k, v in err.items() if v))


def ops_cles(dos):
    f = dos / "operateurs_nationaux.json" if (dos / "operateurs_nationaux.json").exists() else D / "operateurs_nationaux.json"
    return {o["cle"] for o in json.loads(f.read_text(encoding="utf-8"))["operateurs"]} if f.exists() else set() ;
COMPTES_PR_H = {"date": "2026-12-08", "sans": 1902, "multi": 574}   # rapport_phase2_pr_h_etape1.md (descriptif du 8 décembre 2026) : 570 à
# plusieurs familles ; 574 depuis la famille « transports » (décision de l'éditeur du 17 décembre 2026) : DN-1491, DN-46795, DN-144242 et
# DN-153352 déclarent les Transports ou la Mer avec l'écologie, et comptent désormais pour deux familles ; aucune n'en perd


def controle_ministeres(pub, table, labels, comptes=None):
    """labels : {numéro de démarche: libellés déclarés} des démarches du référentiel ; comptes : (sans, multi, date) sur l'index."""
    import services_dn as X
    err = []
    fam = table["familles"]; vu = {}
    for i, f in enumerate(fam):
        for l in f["libelles"]:
            k = X.cle_ministere(l)
            if k in vu and vu[k] != i: err.append(f"« {l} » dans {fam[vu[k]]['code']} et {f['code']}")
            vu[k] = i
    codes = [f["code"] for f in fam]
    if len(set(codes)) != len(codes): err.append("codes en double")
    ordre = [{"ministere": 0, "autre": 1, "non_renseigne": 2}.get(f["groupe"], 9) for f in fam]
    if ordre != sorted(ordre) or 9 in ordre or ordre.count(2) != 1: err.append("ordre ou groupes des familles")
    if pub.get("ministeres") != [[f["code"], f["libelle"], f["groupe"]] for f in fam]: err.append("services_dn.json n'a pas la table de ministeres.json")
    nr = ordre.index(2) if 2 in ordre else None; mauvais = []
    for x in pub["services"]:
        for d in x[7]:
            m = d[3] if len(d) > 3 else None
            k = m if isinstance(m, list) else [m]
            if m is None or any(not isinstance(c, int) or not 0 <= c < len(fam) for c in k) or (isinstance(m, list) and (len(m) < 2 or m != sorted(set(m)))):
                mauvais.append(f"{d[0]} {m}"); continue
            l = labels.get(d[0], [])
            attendu = [nr] if not l else sorted({vu.get(X.cle_ministere(t)) for t in l})
            if None in attendu or attendu != sorted(k): mauvais.append(f"{d[0]} {m} au lieu de {attendu}")
    if mauvais: err.append(f"{len(mauvais)} démarches aux codes faux : {', '.join(mauvais[:4])}")
    detail = ""
    if comptes:
        sans, multi, date = comptes; detail = f" ; index : {sans} sans ministère, {multi} à plusieurs familles"
        if date == COMPTES_PR_H["date"] and (sans, multi) != (COMPTES_PR_H["sans"], COMPTES_PR_H["multi"]):
            err.append(f"comptes de l'index {sans} et {multi} au lieu de {COMPTES_PR_H['sans']} et {COMPTES_PR_H['multi']} (rapport de la PR H)")
    n = sum(len(x[7]) for x in pub["services"])
    dit(not err, f"SV16 ministères : {len(fam)} familles (ministeres.json), aucun libellé dans deux familles ; {n} démarches avec leurs familles, une fois chacune{detail}",
        " ; ".join(err))


def operateurs(pub, ops):
    l = ops.get("operateurs", [])
    bad = [o.get("cle") or "?" for o in l if not (re.fullmatch(r"\d{9}|\d{14}", o.get("cle") or "") and o.get("nom") and o.get("remarque") and o.get("decide"))]
    sx = pub["services"]; de = lambda c: {i for i, x in enumerate(sx) if x[5] and (x[5] == c or x[5][:9] == c)}
    bad += [f"{o['cle']} ne désigne aucun service" for o in l if o.get("cle") and not de(o["cle"])]
    attendu = set().union(*[de(o.get("cle") or "") for o in l]) if l else set()
    cles = {o.get("cle") for o in l}; marques = set(pub.get("operateurs_nationaux", []))
    bad += [f"{n} ({c}) : {'clé absente' if c not in cles else 'aucun service marqué'}" for c, n in OPERATEURS_ARBITRES.items() if c not in cles or not de(c) & marques]
    if set(pub.get("operateurs_nationaux", [])) != attendu: bad.append(f"operateurs_nationaux de services_dn.json : {sorted(pub.get('operateurs_nationaux', []))} au lieu de {sorted(attendu)}")
    dit(l and len(l) <= ops.get("plafond", 0) and not bad,
        f"SV13 operateurs_nationaux.json : {len(l)} opérateur(s) (plafond {ops.get('plafond')}), chacun complet et rattaché à un service, dont les {len(OPERATEURS_ARBITRES)} arbitrés ; {len(attendu)} service(s) marqué(s) dans services_dn.json",
        " ; ".join(bad) if l else "liste vide")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dossier", default=str(D)); ap.add_argument("--jeu", action="store_true")
    ap.add_argument("--script", default=str(ICI / "services_dn.py"))
    a = ap.parse_args(); dos = Path(a.dossier)
    ann = json.loads((D / "annuaire_siret.json").read_text(encoding="utf-8"))
    corr = json.loads((dos / "services_corrections.json").read_text(encoding="utf-8")) if (dos / "services_corrections.json").exists() else \
        json.loads((D / "services_corrections.json").read_text(encoding="utf-8"))
    if a.jeu:
        spec = importlib.util.spec_from_file_location("services_dn_teste", a.script); X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)
        jeu = json.loads((ICI / "jeux_test" / "services_loiret.json").read_text(encoding="utf-8"))
        rows = [dict(zip(jeu["champs"], v)) for v in jeu["demarches"]]
        sir = json.loads((D / "organismes_sirene.json").read_text(encoding="utf-8")).get("services", {})
        services, _ = X.construire(rows, X.Annuaire(ann), sir, X.corrections(corr))
        P = [r for r in rows if r["perim"]]
        mins = json.loads((dos / "ministeres.json").read_text(encoding="utf-8")) if (dos / "ministeres.json").exists() else \
            json.loads((D / "ministeres.json").read_text(encoding="utf-8"))
        pub, sv, _ = X.publier(services, P, jeu["date"], sir, None, mins)
        print(f"Jeu figé du Loiret ({len(rows)} démarches, {len(P)} du périmètre) recalculé avec {a.script} : {len(pub['services'])} services")
        controles(pub, sv, {r["id"] for r in P}, {r["id"]: r["adr"] for r in P}, ann, corr, brut=json.dumps(pub, ensure_ascii=False))
        # SV8b : la règle seule, sans corrections éditoriales, tranche déjà quatre des cinq cas de D2' (le cinquième,
        # « Préfectures » des taxis, n'a qu'un signal contre le SIRET : c'est la correction qui le rattache)
        sans, _ = X.construire([dict(zip(jeu["champs"], v)) for v in jeu["demarches"]], X.Annuaire(ann), sir, {})
        ou = {r["id"]: x for x in sans for r in x["rows"]}
        attendu = {"DN-44173": None, "DN-134291": "22450001700013", "DN-127084": "17450430800076", "DN-36513": "13001100000010", "DN-25894": "13001100000010"}
        err = [f"{i} : {ou[i]['siret']} au lieu de {s}" for i, s in attendu.items() if i in ou and ou[i]["siret"] != s]
        dl, _ = X.champ_dl(services, sir, ops_cles(dos))
        rang = {r["id"]: k for k, x in enumerate(services) for r in x["rows"]}
        controle_dl(pub, [(r["id"], r["dep"] or "", r["titre"], dl.get(r["id"]), rang.get(r["id"]), r["po"]) for r in P], ops_cles(dos))
        controle_ministeres(pub, mins, {int(r["id"][3:]): r.get("min") or [] for r in P})
        dit(not err, "SV8b sans correction, la règle seule (deux signaux sur trois contre le SIRET) rend l'intitulé au SGAR et garde le SIRET des trois autres",
            " ; ".join(err))
    else:
        brut = (dos / "services_dn.json").read_text(encoding="utf-8"); pub = json.loads(brut)
        ix_brut = (dos / "index.json").read_text(encoding="utf-8"); ix = json.loads(ix_brut)
        perim = {r["id"] for r in ix if r.get("k") == "dn" and r.get("po") == "dep" and (not r.get("fe") or r["fe"] > pub["date"])}
        # démarches de portée inconnue entrées par une correction « portee_inconnue » : celles dont le service a le SIRET de
        # l'identité d'une telle correction
        inc = {c["identite"].get("siret") for c in corr["corrections"] if c.get("portee_inconnue")} - {None}
        perim |= {r["id"] for r in ix if r.get("k") == "dn" and r.get("po") == "inc" and r.get("sv") is not None and r["sv"] < len(pub["services"])
                  and pub["services"][r["sv"]][5] in inc and (not r.get("fe") or r["fe"] > pub["date"])}
        sv = {r["id"]: r["sv"] for r in ix if "sv" in r}
        adresses = {}
        for f in sorted((D / "contacts_dn").glob("*.json")):
            c = json.loads(f.read_text(encoding="utf-8")); k = c["champs"].index("adresse")
            adresses.update({i: v[k] for i, v in c["demarches"].items()})
        taille_sv = sum(len(m.group(0)) for m in re.finditer(r',"sv":\d+', ix_brut))
        print(f"services_dn.json du {pub['date']} : {len(pub['services'])} services, {sum(len(x[6]) for x in pub['services'])} lieux")
        controles(pub, sv, perim, adresses, ann, corr, len(brut.encode("utf-8")), taille_sv, brut)
        ops = json.loads((dos / "operateurs_nationaux.json").read_text(encoding="utf-8")) if (dos / "operateurs_nationaux.json").exists() else \
            json.loads((D / "operateurs_nationaux.json").read_text(encoding="utf-8"))
        operateurs(pub, ops)
        controle_dl(pub, [(r["id"], r.get("dep") or "", r.get("t") or "", r.get("dl"), r.get("sv"), r.get("po")) for r in ix if r.get("k") == "dn"], ops_cles(dos))
        import services_dn as X
        mins = json.loads((dos / "ministeres.json").read_text(encoding="utf-8")) if (dos / "ministeres.json").exists() else \
            json.loads((D / "ministeres.json").read_text(encoding="utf-8"))
        cat = X.lire_ministeres_catalogue(); rang = {X.cle_ministere(l): i for i, f in enumerate(mins["familles"]) for l in f["libelles"]}
        lab = {r["id"]: sorted(set(r.get("z") or []) | ({cat[r["id"]]} if r["id"] in cat else set())) for r in ix if r.get("k") == "dn"}
        sans = sum(1 for l in lab.values() if not l); multi = sum(1 for l in lab.values() if len({rang.get(X.cle_ministere(t)) for t in l}) > 1)
        meta = json.loads((D / "index_meta.json").read_text(encoding="utf-8"))
        controle_ministeres(pub, mins, {int(i[3:]): l for i, l in lab.items()}, (sans, multi, meta.get("date_export")))
    print(f"\nServices : {compte['OK']} règle(s) passée(s), {compte['ÉCHEC']} échec(s).")
    sys.exit(1 if compte["ÉCHEC"] else 0)


if __name__ == "__main__":
    main()
