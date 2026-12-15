#!/usr/bin/env python3
"""Tableau de bord des statistiques, étage 1 (consigne du 15 décembre 2026) : journal des publications et onglet Statistiques.

    python3 scripts/assistant/test_tableau_de_bord.py

TB1  valeurs attendues des cinq relevés (consigne) dans le journal du dépôt ; en local (slims présents), le journal reconstruit
     depuis les exports archivés redonne les mêmes valeurs et le même fichier.
TB2  relevé ajouté deux fois pour la même date : un seul relevé ; lignes slim courtes complétées (9 et 10 colonnes mêlées) ; ligne
     trop longue refusée (slims fabriqués).
TB3  règles A à F des points à retenir : chacune se déclenche sur un cas fabriqué et pas sur son cas faux ; sur le journal réel, le
     champ apparu le 8 décembre (B) et l'inversion du 1er décembre (F) ressortent.
TB4  page (Chrome sans interface) : la zone 1 nomme les deux dates comparées, la zone 2 donne le rythme hebdomadaire, l'intervalle
     réel et la règle de méthode, la zone 3 les points avec leur règle ; les quatre blocs existants suivent. Cas faux : un journal
     fabriqué servi à la page change les dates affichées (rien n'est écrit en dur).
TB5  tokens de #tdb = :root de commun.css (charte) ; cas faux : une valeur changée est vue.
"""
import copy, json, re, subprocess, sys, tempfile, threading, functools, http.server
from pathlib import Path

ICI = Path(__file__).resolve().parent; RACINE = ICI.parents[1]
sys.path.insert(0, str(ICI)); import journal_publications as JP

ECHECS = []
def verifie(nom, ok, detail=""):
    print(f"{'OK    ' if ok else 'ÉCHEC '}  {nom}" + (f" — {detail}" if detail and not ok else ""))
    if not ok: ECHECS.append(nom)

# Valeurs de la consigne : date → (total, publiées, dossiers, organismes, ajoutées, retirées)
ATTENDU = {"2026-11-03": (44537, 13526, 20046260, 1956, None, None), "2026-11-20": (44918, 13660, 20257051, 1973, 410, 29),
           "2026-11-22": (44947, 13672, 20279292, 1973, 34, 5), "2026-12-01": (45128, 13646, 20391423, 1979, 185, 4),
           "2026-12-08": (45310, 13741, 20485936, 1984, 188, 6)}
cle = lambda R: (R["total"], R["publiees"], R["dossiers"], R["organismes"], R.get("ajoutees"), R.get("retirees"))


def tb1():
    J = json.loads(JP.SORTIE.read_text(encoding="utf-8"))
    vu = {R["date"]: cle(R) for R in J["releves"]}
    faux = [d for d, v in ATTENDU.items() if vu.get(d) != v]
    verifie(f"TB1 journal du dépôt : les cinq relevés de la consigne ({', '.join(ATTENDU)}) aux valeurs attendues", not faux, f"différents : {[(d, vu.get(d)) for d in faux]}")
    s = JP.slims(JP.CARTO)
    if not all(d in s for d in ATTENDU):
        print("        (slims archivés absents : reconstruction vérifiée en local seulement)"); return
    rel = JP.reconstruire(JP.CARTO)
    re_ = {R["date"]: cle(R) for R in rel}
    faux = [d for d, v in ATTENDU.items() if re_.get(d) != v]
    with tempfile.TemporaryDirectory() as t:
        JP.ecrire(copy.deepcopy(rel), Path(t) / "j.json"); meme = (Path(t) / "j.json").read_text(encoding="utf-8") == JP.SORTIE.read_text(encoding="utf-8")
    verifie("TB1 journal reconstruit depuis les exports archivés : mêmes valeurs, et même fichier que celui du dépôt", not faux and meme, f"différents {faux}, même fichier {meme}")


def slim(chemin, lignes):
    Path(chemin).write_text("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lignes), encoding="utf-8")


def tb2():
    with tempfile.TemporaryDirectory() as t:
        a = Path(t) / "assistant"; a.mkdir()
        base = [[1, "publiee", "", 10, "111", "Org A", "autre", "75", "x"], [2, "close", "", 5, "222", "Org B", None, "13", "y"]]
        slim(a / "slim_20260101.jsonl", base)
        slim(a / "slim_20260108.jsonl", base[:1] + [[3, "publiee", "", 7, "333", "Org C", "association", "69", "z", "Service C"], [4, "depubliee", "", 0, "111", "Org A", "autre", "75", "w"]])
        rel = JP.reconstruire(t)
        une = JP.ajouter(copy.deepcopy(rel), str(a / "slim_20260108.jsonl"), t)
        deux = JP.ajouter(copy.deepcopy(une), str(a / "slim_20260108.jsonl"), t)
        dates = [R["date"] for R in deux]
        verifie("TB2 relevé ajouté deux fois pour la même date : un seul relevé, identique", dates == ["2026-01-01", "2026-01-08"] and deux == une == rel, f"dates {dates}")
        R = rel[-1]
        ok = (R["colonnes"][-1] == "service" and rel[0]["colonnes"][-1] == "titre" and R["total"] == 3 and R["ajoutees"] == 2 and R["retirees"] == 1
              and R["dossiers"] == 17 and R["organismes"] == 2 and R["par_type"].get("association") == 1 and rel[0]["par_type"].get(JP.NON_RENSEIGNE) == 1)
        verifie("TB2 lignes de 9 et 10 colonnes mêlées : complétées (colonne « service » vue), comptes justes, type vide « non renseigné »", ok, json.dumps(R, ensure_ascii=False)[:300])
        slim(a / "slim_20260115.jsonl", [[5, "publiee", "", 1, "5", "O", "autre", "1", "t", "s", "en trop"]])
        r = subprocess.run([sys.executable, str(ICI / "journal_publications.py"), "--carto", t, "--reconstruire", "--sortie", str(Path(t) / "j.json")], capture_output=True, text=True)
        verifie("TB2 cas faux : une ligne plus longue que les colonnes connues arrête le script (jamais indexée en aveugle)", r.returncode != 0 and "colonnes" in (r.stderr + r.stdout))


def rel(date, **k):
    R = {"date": date, "colonnes": JP.COLONNES[:9], "total": 1000, "publiees": 500, "depubliees": 0, "closes": 500, "dossiers": 100000, "organismes": 100,
         "par_type": {"autre": 1000}}
    R.update(k); return R


def suivant(P, date="2026-01-08", jours=7, **k):
    R = rel(date, **{**dict(precedent=P["date"], jours=jours, ajoutees=0, retirees=0, dossiers_delta=0, ajouts_par_type={}, ajouts_top_organismes=[],
                          organismes_entrants=[], ajouts_plus_de_dossiers=[]), **k})
    return R


def tb3():
    S = JP.seuils_sources()
    P = rel("2026-01-01")
    cas = {  # règle : (relevé qui la déclenche, relevé qui ne la déclenche pas)
        "A": (suivant(P, publiees=510), suivant(P, publiees=501)),   # +2 % contre +0,2 % par semaine
        "B": (suivant(P, colonnes=JP.COLONNES), suivant(P)),
        "C": (suivant(P, par_type={"autre": 999, "type_nouveau": 1}), suivant(P, par_type={"autre": 1000})),
        "D": (suivant(P, organismes_entrants=[["Organisme entrant", S["organisme_entrant_demarches"] + 1]]),
              suivant(P, organismes_entrants=[["Organisme entrant", S["organisme_entrant_demarches"]]])),
        "E": (suivant(P, ajouts_plus_de_dossiers=[["DN-1", S["demarche_arrivee_dossiers"] + 1, "O"]]),
              suivant(P, ajouts_plus_de_dossiers=[["DN-1", S["demarche_arrivee_dossiers"], "O"]])),
        "F": (suivant(P, publiees=499, total=1001), suivant(P, publiees=499, total=1000)),
    }
    vus, faux = [], []
    for r, (oui, non) in cas.items():
        po = [p["regle"] for p in JP.points([P, oui], S)["2026-01-08"]]; pn = [p["regle"] for p in JP.points([P, non], S)["2026-01-08"]]
        ok = r in po and r not in pn and all("chiffres" in p and p["libelle"] for p in JP.points([P, oui], S)["2026-01-08"])
        (vus if ok else faux).append(f"{r} ({po} / {pn})")
    verifie(f"TB3 règles A à F : chacune déclenchée sur son cas fabriqué, pas sur son cas faux ({len(vus)}/6)", not faux, "; ".join(faux))
    # Règle A sur un intervalle long : 2 % en 14 jours = 1 % par semaine (ramené à la semaine, pas l'écart brut)
    po = [p["regle"] for p in JP.points([P, suivant(P, jours=28, publiees=510)], S)["2026-01-08"]]
    verifie("TB3 règle A ramenée à la semaine : +2 % en 28 jours (0,5 % par semaine) ne dépasse pas le seuil de 0,5 %", "A" not in po, str(po))
    J = json.loads(JP.SORTIE.read_text(encoding="utf-8")); par = {R["date"]: [p["regle"] for p in R["points"]] for R in J["releves"]}
    b = next((p for p in next(R for R in J["releves"] if R["date"] == "2026-12-08")["points"] if p["regle"] == "B"), {})
    verifie("TB3 journal réel : champ apparu le 8 décembre (B, « service ») et inversion du 1er décembre (F) ressortent ; chaque point porte règle, libellé et chiffres",
            "B" in par.get("2026-12-08", []) and b.get("chiffres", {}).get("apparus") == ["service"] and "F" in par.get("2026-12-01", [])
            and all(p.get("regle") in JP.REGLES and p.get("libelle") and p.get("chiffres") for R in J["releves"] for p in R["points"]), str(par))
    recalc = JP.points([{k: v for k, v in R.items() if k != "points"} for R in J["releves"]], S)
    verifie("TB3 points du journal = points recalculés avec les seuils de sources.json (aucun point écrit à la main)",
            all(recalc.get(R["date"], []) == R["points"] for R in J["releves"]))


class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".html": "text/html; charset=utf-8", ".json": "application/json; charset=utf-8"}
    def log_message(self, *a): pass


def tb4():
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/explorer.html#stats"
    J = json.loads(JP.SORTIE.read_text(encoding="utf-8"))
    def lire(pg):
        pg.goto(url, wait_until="load", timeout=180000)
        pg.wait_for_selector("#tdb #tdb-dates", timeout=180000)
        return pg.evaluate("""() => ({dates: document.querySelector('#tdb-dates').textContent, methode: document.querySelector('#tdb-methode').textContent,
            rythme: document.querySelector('#tdb-rythme').textContent, points: [...document.querySelectorAll('#tdb-points .tdb-point')].map(e => e.dataset.regle + ' ' + e.textContent),
            titres: [...document.querySelectorAll('#content h2, #content h3')].map(e => e.textContent.trim()), erreurs: window.__err || []})""")
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)))
            v = lire(pg)
            ok1 = "8 décembre 2026" in v["dates"] and "1er décembre 2026" in v["dates"] and "7 jours" in v["dates"]
            verifie("TB4 zone 1 : la phrase d'introduction nomme les deux dates comparées (8 décembre 2026, 1er décembre 2026, 7 jours)", ok1, v["dates"])
            ok2 = ("par semaine" in v["rythme"] and "17 jours" in v["rythme"] and "2 jours" in v["rythme"] and "188,0" in v["rythme"]
                   and "ne sont pas régulières" in v["methode"] and "ramené à la semaine" in v["methode"] and "17 jours entre les deux premiers" in v["methode"])
            verifie("TB4 zone 2 : rythme ramené à la semaine, intervalle réel de chaque relevé, règle de méthode écrite (17 jours, puis 2)", ok2, v["methode"][:200])
            ok3 = any(x.startswith("B ") and "Règle B" in x and "service" in x for x in v["points"]) and any(x.startswith("F ") and "Règle F" in x for x in v["points"])
            verifie(f"TB4 zone 3 : {len(v['points'])} points affichés avec leur règle et leurs chiffres (B du 8 décembre, F du 1er décembre)", ok3, str(v["points"])[:300])
            t = v["titres"]; attendus = ["Tableau de bord des publications", "Depuis la dernière publication", "Tendances", "Points à retenir"]
            anciens = ["Volumétrie du périmètre connu", "Répartition par public cible", "Potentiel de préremplissage", "Gains économiques estimés"]
            pos = lambda x: next((i for i, y in enumerate(t) if y.startswith(x)), -1)
            ok4 = [pos(x) for x in attendus] == sorted(pos(x) for x in attendus) and min(pos(x) for x in attendus) >= 0 \
                and all(pos(x) > pos("Points à retenir") for x in anciens) and not err
            verifie("TB4 ordre : les trois zones en tête, les quatre blocs existants dessous ; aucune erreur JavaScript", ok4, f"{t} {err[:2]}")
            # Cas faux : journal fabriqué (deux relevés au 3 et au 5 mars) servi à la page
            F = copy.deepcopy(J); a, z = copy.deepcopy(F["releves"][-2]), copy.deepcopy(F["releves"][-1])
            a["date"] = "2027-03-03"; z.update(date="2027-03-05", precedent="2027-03-03", jours=2); F["releves"] = [a, z]
            pg2 = b.new_page(viewport={"width": 390, "height": 900})
            pg2.route("**/journal_publications.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(F)))
            v2 = lire(pg2)
            verifie("TB4 cas faux : un journal fabriqué (3 et 5 mars 2027) change les dates de la zone 1 et l'intervalle (rien en dur) ; vu en 390 px",
                    "5 mars 2027" in v2["dates"] and "3 mars 2027" in v2["dates"] and "8 décembre" not in v2["dates"] and "2 jours" in v2["rythme"], v2["dates"])
            b.close()
    finally:
        srv.shutdown()


def tokens(html):
    m = re.search(r"#tdb\{(--[^}]*)\}", html); return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))) if m else {}


def tb5():
    commun = (RACINE / "commun.css").read_text(encoding="utf-8")
    root = re.sub(r"/\*.*?\*/", "", re.search(r":root\{(.*?)\n\}", commun, re.S).group(1), flags=re.S)
    attendu = {k: v.strip() for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", root)}
    html = (RACINE / "explorer.html").read_text(encoding="utf-8")
    vu = tokens(html)
    i = html.index("#tdb{--"); faux = tokens(html[:i] + html[i:].replace("--ink:#1e2022", "--ink:#000000", 1))
    verifie(f"TB5 #tdb porte les {len(attendu)} tokens du :root de commun.css (charte), à l'identique ; cas faux (ink changé) vu",
            vu == attendu and len(attendu) >= 40 and faux != attendu, f"écarts {[k for k in attendu if vu.get(k) != attendu[k]][:5]}")


if __name__ == "__main__":
    tb1(); tb2(); tb3(); tb5(); tb4()
    print(f"\nTableau de bord : {'tous les tests passent' if not ECHECS else str(len(ECHECS)) + ' échec(s)'}.")
    sys.exit(1 if ECHECS else 0)
