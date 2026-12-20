#!/usr/bin/env python3
"""Tests de la chaîne de mise à jour (scripts/maj.py, scripts/compare_maj.py, donnees/assistant/sources.json).

    python3 scripts/test_maj.py

1. Le manifeste est cohérent : chaque script cité existe, chaque date se lit, les seuils validés sont présents.
2. Comparée à elle-même (HEAD), la version actuelle ne donne aucun blocage sur l'index et les contacts. La fraîcheur des
   sources n'est pas testée ici : elle dépend du jour, et ne doit pas faire échouer une PR sans rapport.
3. maj.py --a-sec s'exécute sans rien écrire.
4. Le skill .claude/skills/maj-demarches-form2026/SKILL.md : front matter, commandes citées présentes (avec cas faux) ;
   sur le poste de l'éditeur, la copie de cartographie/.claude/skills/ lui est identique.
5. Bandeau « En chiffres » de l'accueil (A1, consigne « chiffres des pages statiques », décembre 2026) : le bloc descriptif
   de donnees/chiffres-accueil.json cite un slim daté (slim_AAAAMMJJ.jsonl, même date) ; les états (publiées, closes,
   dépubliées) somment au total, démarches et dossiers ; index.html affiche ces totaux et cette date ; sur le poste de
   l'éditeur (slim présent dans cartographie/assistant/), les totaux égalent ceux du slim. Cas faux vus : slim périmé
   (chiffres_accueil.py refuse), total qui bouge, état manquant, date absente. Ici plutôt que dans test_donnees.py : le slim
   est une sortie de la collecte de maj.py, et chiffres_accueil.py une étape de sa préparation ; test_donnees.py contrôle
   l'index du répertoire.
6. Pérennité de la codification (chantier du 11 décembre 2026) : M7 ordre de la préparation (lieux_departements.py GÉNÈRE,
   après regimes.py et avant les contrôles) et contrôles du manifeste ; M8 chaque étape de la préparation est vue par
   maj.py --a-sec, dans l'ordre ; M9 la source des points d'accueil numériques est figée, jamais collectée ; G1 à G6
   garde-fous de compare_maj.py (rg, dl, comptes, service désigné par son identité et non par sv, portées corrigées
   orphelines, préfecture sans département, libellé de ministère inconnu), chacun avec ses cas faux ; R1 et R2 preuve de
   reconstruction (maj.py --reconstruction) : comparaison qui voit un champ retiré, un fichier par département retiré, et
   ignore une date ; commandes rejouées.
"""
import copy, datetime as dt, json, os, re, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
from compare_maj import date_source  # noqa: E402

S = json.loads((RACINE / "donnees" / "assistant" / "sources.json").read_text(encoding="utf-8"))
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


scripts = [c[1] if c[0] in ("node", "python3") else c[0] for c in [s.get("commande") for s in S["collecte"] + S["preparation"]] if c] + [c[1] for c in S["controles"]]
absents = [x for x in scripts if not (RACINE / x).exists()]
verifie("M1 chaque script du manifeste existe", not absents, " ".join(absents))
sans_date = [s["id"] for s in S["collecte"] if not date_source(s["date"])]
verifie("M2 la date de chaque source se lit dans le fichier qu'elle produit (ou dans git)", not sans_date, " ".join(sans_date))
SE = S["seuils"]
verifie("M3 seuils validés le 29 novembre 2026 : retirées 1/5 %, ajoutées 3/10 %, dossiers en baisse 1 démarche/1 %, contacts perdus 2/10 %, source 1/2 fois sa fréquence ; total de l’index (1er décembre) : alerte 2 %, blocage 5 % en baisse, 10 % en hausse",
        SE["demarches_retirees_pct"] == {"alerte": 1, "blocage": 5} and SE["demarches_ajoutees_pct"] == {"alerte": 3, "blocage": 10}
        and SE["dossiers_en_baisse"] == {"alerte_demarches": 1, "blocage_pct": 1} and SE["contacts_perdus_pct"] == {"alerte": 2, "blocage": 10}
        and SE["source_non_rafraichie"] == {"alerte_fois_frequence": 1, "blocage_fois_frequence": 2}
        and SE["variation_totale_index_pct"] == {"alerte": 2, "blocage_baisse": 5, "blocage_hausse": 10})
verifie("M4 chaque source a une fréquence connue (ou « à la demande ») et un mode", all((s["frequence"] is None or s["frequence"] in S["frequences_jours"]) and s["mode"] in ("local", "manuel", "actions") for s in S["collecte"]))

r = subprocess.run(["python3", "scripts/compare_maj.py", "--ref", "HEAD", "--sans-mesure", "--json"], cwd=RACINE, capture_output=True, text=True)
try:
    res = json.loads(r.stdout)["controles"]
    bloque = [c for c in res if c["etat"] == "blocage" and not c["controle"].startswith("source :")]
    verifie("M5 comparée à HEAD, aucune perte de démarche, de dossiers ni de contacts", not bloque, json.dumps(bloque, ensure_ascii=False)[:300])
except Exception as e:
    verifie("M5 compare_maj.py --json se lit", False, f"{e} {r.stderr[-300:]}")

avant = subprocess.run(["git", "status", "--porcelain"], cwd=RACINE, capture_output=True, text=True).stdout
r = subprocess.run(["python3", "scripts/maj.py", "--a-sec", "--etage", "collecte"], cwd=RACINE, capture_output=True, text=True)
apres = subprocess.run(["git", "status", "--porcelain"], cwd=RACINE, capture_output=True, text=True).stdout
verifie("M6 maj.py --a-sec n'écrit rien", r.returncode == 0 and avant == apres, r.stderr[-300:])

# Skill de mise à jour (versionné dans le dépôt ; consigne du 6 décembre 2026)
SKILL = RACINE / ".claude" / "skills" / "maj-demarches-form2026" / "SKILL.md"
COPIE_CARTO = Path.home() / "Documents" / "cartographie" / ".claude" / "skills" / "maj-demarches-form2026" / "SKILL.md"
OBLIGATOIRES = ["scripts/maj.py", "scripts/compare_maj.py", "donnees/assistant/sources.json"]


def defauts_skill(texte):
    """Défauts du skill : front matter, commandes obligatoires citées, chaque scripts/… cité présent dans le dépôt."""
    d = []
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    champs = dict(re.findall(r"^(name|description): (.+)$", m[1], re.M)) if m else {}
    if champs.get("name") != "maj-demarches-form2026": d.append("front matter : name absent ou différent")
    desc = champs.get("description", "")
    if not desc.startswith('"') or not desc.endswith('"') or len(desc) < 80: d.append("front matter : description absente ou mal formée")
    for mot in ("répertoire", "Où faire sa démarche", "référentiels", "hebdomadaire", "mensuelle", "catalogue"):
        if mot not in desc: d.append(f"description : « {mot} » absent")
    for c in OBLIGATOIRES:
        if c not in texte: d.append(f"{c} non cité")
    for s in sorted(set(re.findall(r"(?<![\w/.<])(scripts/[\w/.-]+\.(?:py|js))", texte))):
        if not (RACINE / s).exists(): d.append(f"{s} cité mais absent du dépôt")
    return d


texte = SKILL.read_text(encoding="utf-8") if SKILL.exists() else ""
verifie("S1 le skill existe dans le dépôt (.claude/skills/maj-demarches-form2026/SKILL.md)", bool(texte))
d = defauts_skill(texte)
verifie("S2 front matter valide, maj.py, compare_maj.py et sources.json cités, chaque scripts/… cité existe", not d, " ; ".join(d))
faux = [defauts_skill(texte.replace("scripts/maj.py", "scripts/maj_retire.py")),
        defauts_skill(texte.replace("scripts/compare_maj.py", "compare_maj")),
        defauts_skill(texte.replace("---\nname: maj-demarches-form2026", "---\nnom: maj", 1)),
        defauts_skill(texte + "\n`python3 scripts/assistant/inexistant.py`\n")]
verifie("S3 cas faux : commande retirée, commande inexistante, front matter cassé → le contrôle échoue", all(faux), str([len(f) for f in faux]))
if COPIE_CARTO.exists():   # poste de l'éditeur seulement : la copie de cartographie/ doit rester identique
    verifie("S4 la copie de cartographie/.claude/skills/ est identique (diff)", COPIE_CARTO.read_bytes() == SKILL.read_bytes(),
            f"diff {COPIE_CARTO} {SKILL}")


# Bandeau « En chiffres » de l'accueil (A1)
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
def _d(x): j = int(x[8:10]); return f"{j}{'er' if j == 1 else ''} {MOIS[int(x[5:7]) - 1]} {x[:4]}"
def _n(x): return f"{round(x):,}".replace(",", "\u202f")
def totaux_slim(chemin):
    e, d = Counter(), Counter()
    for l in open(chemin, encoding="utf-8"):
        r = json.loads(l); e[r[1]] += 1; d[r[1]] += r[3] or 0
    return e, d
def defauts_chiffres(de, page, slim=None):
    """Défauts du bloc descriptif `de` (chiffres-accueil.json) affiché par `page` (index.html), comparé au slim s'il est donné."""
    out = []
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(de.get("date") or "")): return ["date absente"]
    if de.get("fichier") != f"slim_{de['date'].replace('-', '')}.jsonl": out.append(f"fichier {de.get('fichier')} ≠ date {de['date']}")
    pe = de.get("par_etat") or {}
    if set(pe) != {"publiee", "close", "depubliee"}: out.append(f"états {sorted(pe)}")
    for k in ("demarches", "dossiers"):
        if sum((v or {}).get(k, 0) for v in pe.values()) != de.get(k): out.append(f"{k} : états {sum((v or {}).get(k, 0) for v in pe.values())} ≠ total {de.get(k)}")
    attendus = [f"<b>{_n(de.get('demarches') or 0)} démarches</b>", f"dans le descriptif ouvert du {_d(de['date'])} : "] + \
               [f"{_n((pe.get(k) or {}).get('demarches', 0))} {l}" for k, l in (("publiee", "publiées"), ("close", "closes"), ("depubliee", "dépubliées"))]
    out += [f"index.html sans « {a} »" for a in attendus if a not in page]
    if slim is not None:
        e, d = totaux_slim(slim)
        if (sum(e.values()), sum(d.values())) != (de.get("demarches"), de.get("dossiers")): out.append(f"slim {sum(e.values())} / {sum(d.values())} ≠ bandeau {de.get('demarches')} / {de.get('dossiers')}")
        out += [f"{k} : slim {e[k]} / {d[k]} ≠ bandeau {pe.get(k)}" for k in ("publiee", "close", "depubliee") if pe.get(k) != {"demarches": e[k], "dossiers": d[k]}]
    return out
CH = json.loads((RACINE / "donnees" / "chiffres-accueil.json").read_text(encoding="utf-8"))
PAGE = (RACINE / "index.html").read_text(encoding="utf-8")
DE = CH["descriptif"]
CARTO = Path(os.environ.get("FORM2026_CARTOGRAPHIE", str(Path.home() / "Documents/cartographie")))
SLIM = CARTO / "assistant" / str(DE.get("fichier"))
d = defauts_chiffres(DE, PAGE, SLIM if SLIM.exists() else None)
verifie(f"A1 bandeau de l'accueil : {DE['demarches']} démarches et {DE['dossiers']} dossiers du descriptif du {DE['date']}, états sommés au total, "
        + ("égaux au slim " + SLIM.name if SLIM.exists() else "slim absent (CI) : cohérence seule"), not d, " ; ".join(d[:4]))
# cas faux : slim construit à l'image du bandeau (accepté), puis total qui bouge, état manquant, date absente ; slim périmé
faux = []
with tempfile.TemporaryDirectory() as tmp:
    construit = Path(tmp) / "assistant"; construit.mkdir()
    sl = construit / str(DE["fichier"])
    sl.write_text("".join(json.dumps([i * 10 + j, k, None, (v["dossiers"] if j == 0 else 0), None]) + "\n"
                          for i, (k, v) in enumerate(DE["par_etat"].items()) for j in range(v["demarches"])), encoding="utf-8")
    faux.append(not defauts_chiffres(DE, PAGE, sl))                      # accepté tel quel
    x = copy.deepcopy(DE); x["demarches"] += 1; x["par_etat"]["publiee"]["demarches"] += 1
    faux.append(bool(defauts_chiffres(x, PAGE, sl)))                     # total qui bouge (états cohérents entre eux)
    x = copy.deepcopy(DE); x["par_etat"].pop("depubliee")
    faux.append(bool(defauts_chiffres(x, PAGE)))                         # état manquant
    x = copy.deepcopy(DE); x.pop("date")
    faux.append(bool(defauts_chiffres(x, PAGE)))                         # date absente
    vieux = (dt.date.today() - dt.timedelta(days=15)).strftime("%Y%m%d")
    sl.rename(construit / f"slim_{vieux}.jsonl")
    r = subprocess.run([sys.executable, "scripts/chiffres_accueil.py", "--carto", tmp, "--check"], cwd=RACINE, capture_output=True, text=True)
    faux.append(r.returncode != 0 and "périmé" in (r.stderr + r.stdout))  # slim périmé : refusé, message explicite
    (construit / f"slim_{vieux}.jsonl").unlink()
    r = subprocess.run([sys.executable, "scripts/chiffres_accueil.py", "--carto", tmp, "--check"], cwd=RACINE, capture_output=True, text=True)
    faux.append(r.returncode != 0 and "aucun slim" in (r.stderr + r.stdout))   # slim absent : refusé
verifie("A2 cas faux du bandeau : slim construit accepté ; total qui bouge, état manquant, date absente vus ; slim périmé (15 jours) et slim absent refusés par chiffres_accueil.py",
        all(faux), str(faux))

# 6. Pérennité de la codification
P = [x["id"] for x in S["preparation"]]
ordre = ["codification", "index", "services_dn", "regimes", "lieux_departements", "details", "page_comment", "assemblage"]
ld = next((x for x in S["preparation"] if x["id"] == "lieux_departements"), {})
verifie("M7 préparation dans l'ordre (index, services_dn, regimes, lieux_departements qui génère, details, pages) ; contrôles : regimes --check, lieux_departements --check, test_noindex, test_mutations, test_carte_departements",
        all(x in P for x in ordre) and [P.index(x) for x in ordre] == sorted(P.index(x) for x in ordre) and ld.get("commande") == ["scripts/assistant/lieux_departements.py"]
        and all(c in S["controles"] for c in (["python3", "scripts/assistant/regimes.py", "--check"], ["python3", "scripts/assistant/lieux_departements.py", "--check"],
                                              ["python3", "scripts/test_noindex.py"], ["python3", "scripts/assistant/test_mutations.py"], ["python3", "scripts/assistant/test_carte_departements.py"])),
        str(P))
r = subprocess.run(["python3", "scripts/maj.py", "--a-sec", "--etage", "preparation", "--observatoire", "observatoire.ods"], cwd=RACINE, capture_output=True, text=True)
dollars = [l.strip()[2:] for l in r.stdout.splitlines() if l.strip().startswith("$ ")]
vues = [len(dollars) == len(S["preparation"]) and all(a in l.split() for a in x["commande"] if not a.startswith("<")) for x, l in zip(S["preparation"], dollars)]
verifie(f"M8 maj.py --a-sec voit chacune des {len(P)} étapes de la préparation, dans l'ordre du manifeste", len(vues) == len(P) and all(vues),
        " ".join(f"{i}:{v}" for i, v in zip(P, vues)) + f" ({len(dollars)} commandes)")
pn = next((x for x in S["collecte"] if x["id"] == "points_numeriques"), {})
r = subprocess.run(["python3", "scripts/maj.py", "--a-sec", "--etage", "collecte", "--toutes"], cwd=RACINE, capture_output=True, text=True)
verifie("M9 points d'accueil numériques : source figée (28 mars 2019), mode manuel, sans fréquence, jamais collectée par maj.py (même --toutes), note « décision de Philippe » et « P1 à P5 »",
        pn.get("figee") is True and pn.get("mode") == "manuel" and pn.get("frequence") is None and date_source(pn["date"]) == "2019-03-28"
        and "décision de Philippe" in pn.get("note", "") and "P1 à P5" in pn.get("note", "")
        and "points_numeriques : source figée" in r.stdout and "points_numeriques.py" not in r.stdout, r.stdout[-300:])
SC = SE.get("codification", {})
verifie("M10 seuils de codification présents (rg perdus 1/10, dl perdus 1/10, comptes 1/5 %)",
        SC.get("rg_perdus") == {"alerte": 1, "blocage": 10} and SC.get("dl_perdus") == {"alerte": 1, "blocage": 10} and SC.get("comptes_pct") == {"alerte": 1, "blocage": 5})

import compare_maj as CM  # noqa: E402
IX = json.loads((RACINE / "donnees/assistant/index.json").read_text(encoding="utf-8"))
SV = json.loads((RACINE / "donnees/assistant/services_dn.json").read_text(encoding="utf-8"))
PC = json.loads((RACINE / "donnees/assistant/portees_corrigees.json").read_text(encoding="utf-8"))["corrections"]


def etats(apres=None, svc=None, avant=None, portees=PC):
    res, _ = CM.codification(avant or IX, apres or IX, SV, svc or SV, SC, portees)
    return {c.split(" : ", 1)[1]: n for c, n, _ in res}


def modifie(ids, f):
    """Copie de l'index où f modifie (sur une copie) chaque démarche de ids."""
    out = []
    for r in IX:
        if r["id"] in ids: r = dict(r); f(r)
        out.append(r)
    return out


base = etats()
verifie("G1 index comparé à lui-même : aucune perte, comptes stables, aucune portée orpheline (seule l'alerte S2 des cas connus)",
        all(n == "ok" for k, n in base.items() if not k.startswith("démarches de préfecture")), str(base))
RG = sorted(r["id"] for r in IX if r.get("rg") in ("etr", "asi")); DL = sorted(r["id"] for r in IX if r.get("dl")); SVI = sorted(r["id"] for r in IX if "sv" in r)
un_rg = etats(modifie({RG[0]}, lambda r: r.pop("rg")))["rg (etr, asi) perdu ou changé"]
dix_rg = etats(modifie(set(RG[:10]), lambda r: r.pop("rg")))["rg (etr, asi) perdu ou changé"]
excuse = etats(modifie({RG[0]}, lambda r: (r.pop("rg"), r.__setitem__("t", r["t"] + " (nouveau titre)"))))["rg (etr, asi) perdu ou changé"]
change = etats(modifie({RG[0]}, lambda r: r.__setitem__("rg", "asi" if r["rg"] == "etr" else "etr")))["rg (etr, asi) perdu ou changé"]
verifie("G2 rg : une perte alerte, dix bloquent, un changement etr↔asi alerte, une perte avec titre changé est excusée",
        (un_rg, dix_rg, change, excuse) == ("alerte", "blocage", "alerte", "ok"), str((un_rg, dix_rg, change, excuse)))
un_dl = etats(modifie({DL[0]}, lambda r: r.pop("dl")))["dl perdu ou changé"]
autre_dl = etats(modifie({DL[0]}, lambda r: r.__setitem__("dl", "2A")))["dl perdu ou changé"]
org = etats(modifie({DL[0]}, lambda r: (r.pop("dl"), r.__setitem__("o", "Autre organisme"))))["dl perdu ou changé"]
verifie("G3 dl : une perte ou un autre département alerte ; organisme changé excusé", (un_dl, autre_dl, org) == ("alerte", "alerte", "ok"), str((un_dl, autre_dl, org)))
c_sv = etats(modifie(set(SVI[: len(SVI) * 6 // 100]), lambda r: r.pop("sv")))
c_rg = etats(modifie(set(RG[: len(RG) // 50 + 1]), lambda r: r.__setitem__("t", r["t"] + " bis") or r.pop("rg")))
verifie("G4 comptes : 6 % des sv retirés bloquent ; 2 % des rg retirés (titres changés, donc excusés en G2) alertent par le compte",
        c_sv["démarches avec sv (service désigné)"] == "blocage" and c_rg["démarches avec rg"] in ("alerte", "blocage") and c_rg["rg (etr, asi) perdu ou changé"] == "ok", str((c_sv, c_rg)))
# Service désigné : un service ajouté en tête renumérote tous les sv sans rien changer (identité) ; un SIRET changé se voit
decale = dict(SV, services=[["99", "Service ajouté", 0, 0, "loc", "", [], []]] + SV["services"])
ix_decale = [dict(r, sv=r["sv"] + 1) if "sv" in r else r for r in IX]
renum = etats(ix_decale, decale)
autre = dict(SV, services=[list(x) for x in SV["services"]]); autre["services"][0][5] = "00000000000001"
siret = etats(svc=autre)
verifie("G5 service désigné comparé par son identité : tous les sv renumérotés (service ajouté en tête) → aucun changement ; un SIRET changé → alerte",
        renum["service désigné (département, nom, SIRET)"] == "ok" and renum["démarches avec sv (service désigné)"] == "ok"
        and siret["service désigné (département, nom, SIRET)"] == "alerte", str((renum, siret)))
orph = etats([r for r in IX if r["id"] != PC[0]["id"]])["portées corrigées sans démarche dans l'index"]
_, l_orph = None, CM.codification(IX, [r for r in IX if r["id"] != PC[0]["id"]], SV, SV, SC, PC)[0]
nomme = any(PC[0]["id"] in d for c, n, d in l_orph if c.endswith("sans démarche dans l'index"))
pref = next(r for r in IX if r.get("k") == "dn" and r.get("po") == "dep" and "Préfecture" in (r.get("o") or "") and not r.get("dl"))
s2 = CM.codification(IX, modifie({pref["id"]}, lambda r: r.__setitem__("dep", "")), SV, SV, SC, PC)[0]
s2_vu = any(pref["id"] in d and "nouvelles" in d for c, n, d in s2 if "sans département" in c)
sys.path.insert(0, str(RACINE / "scripts" / "assistant"))
import services_dn as SDN  # noqa: E402
MIN = json.loads((RACINE / "donnees/assistant/ministeres.json").read_text(encoding="utf-8"))
faux_svc = lambda m: [{"lieux": {}, "rows": [{"id": "DN-1", "lieu": None, "gestion": False, "pm": SDN.PM_CODES[0], "min": m}], "dep": "45", "nom": "Service", "src_nom": "",
                       "fam": "autre", "ech": "loc", "siret": ""}]
inc = SDN.publier(faux_svc(["Ministère des Licornes"]), [], "2026-12-11", None, set(), MIN)[2]
conn = SDN.publier(faux_svc([MIN["familles"][0]["libelles"][0]]), [], "2026-12-11", None, set(), MIN)[2]
verifie("G6 portée corrigée dont la démarche disparaît : nommée ; démarche de préfecture rendue sans département : nommée comme nouvelle (S2) ; libellé de ministère inconnu : relevé par services_dn.publier (qui arrête services_dn.py), libellé connu accepté",
        orph == "alerte" and nomme and s2_vu and bool(inc) and not conn, str((orph, nomme, s2_vu, dict(inc), dict(conn))))

# Preuve de reconstruction
import maj as MAJ  # noqa: E402
with tempfile.TemporaryDirectory() as t:
    t = Path(t); ref, neuf = t / "ref", t / "neuf"
    for racine in (ref, neuf):
        (racine / "donnees/assistant/france_services").mkdir(parents=True); (racine / "donnees/assistant/mediation_numerique").mkdir(parents=True)
        (racine / "donnees/assistant/index.json").write_text(json.dumps([{"id": "DN-1", "t": "x", "rg": "etr"}]))
        (racine / "donnees/assistant/index_meta.json").write_text(json.dumps({"date_export": "2026-12-08"}))
        (racine / "donnees/assistant/services_dn.json").write_text(json.dumps({"date": "2026-12-08", "services": []}))
        (racine / "donnees/assistant/voisins_departements.json").write_text(json.dumps({"voisins": {"45": ["18"]}}))
        (racine / "donnees/assistant/france_services/45.json").write_text("{}")
    identique = MAJ.comparer_arbres(ref, neuf)
    (neuf / "donnees/assistant/services_dn.json").write_text(json.dumps({"date": "2026-12-09", "services": []}))
    date = MAJ.comparer_arbres(ref, neuf)
    (neuf / "donnees/assistant/index.json").write_text(json.dumps([{"id": "DN-1", "t": "x"}]))
    (neuf / "donnees/assistant/france_services/45.json").unlink()
    faux = MAJ.comparer_arbres(ref, neuf)
verifie("R1 comparaison de la reconstruction : arbres égaux → rien ; date seule → « dates seulement » ; rg retiré et fichier par département retiré → vus et nommés",
        identique == [] and date == [("donnees/assistant/services_dn.json", "dates seulement")]
        and any(f.endswith("index.json") and "DN-1" in d and "rg" in d for f, d in faux) and any(f.endswith("france_services/45.json") for f, d in faux), str((identique, date, faux)))
r = subprocess.run(["python3", "scripts/maj.py", "--reconstruction", "--a-sec"], cwd=RACINE, capture_output=True, text=True)
verifie("R2 maj.py --reconstruction rejoue build_index, services_dn, regimes, lieux_departements et gisement_dila sur le slim de date_export (ou s'arrête si le slim manque)",
        (r.returncode == 0 and all(x in r.stdout for x in ("build_index.py", "services_dn.py", "regimes.py", "lieux_departements.py", "gisement_dila.py", "slim_")))
        or (r.returncode == 1 and "introuvable" in r.stdout), r.stdout[-300:])

print("Chaîne de mise à jour : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
sys.exit(1 if echecs else 0)
