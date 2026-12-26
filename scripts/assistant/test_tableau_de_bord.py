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
TB5  #tdb prend les jetons de commun.css, que la page lie (lot 6 de la charte, 23 décembre 2026) : aucune copie #tdb{--…}, et le
     premier :root d'explorer.html ne redéfinit aucun jeton de la charte ; cas faux : une copie réintroduite, un jeton redéfini. Avant le lot 6 : en sombre, valeurs du :root sombre d'explorer.html (ses deux blocs) pour
     les tokens qu'il redéfinit ; cas faux : une valeur changée est vue.
TB6  plus de thème sombre (décision D1 du 23 décembre 2026, lot 6) : ni prefers-color-scheme: dark ni data-theme dans la page ;
     en sombre demandé par le système, #tdb garde le fond clair de la charte et tout reste lisible (4,5:1 ; filet 3:1) ; anneau de
     focus atteint au CLAVIER (Tab, :focus-visible) sur les deux blocs repliables, 3:1. Cas faux : un bloc sombre réintroduit est vu.
TB7  explorer.html servie sans charset dans l'en-tête : la page vit grâce à <meta charset="utf-8"> ; cas faux : sans la balise, elle meurt.
TB8  barres cliquables de la vue générale (.hbar-row.clickbar) : 24 px de haut au moins, en 1280 et en 390 px (décision du
     24 décembre 2026, sans exception) ; cas faux : la hauteur minimale retirée est vue.
TB9  étape d'identité dans la liste et la fiche : dans une page de 100 démarches et pour 29928, toute démarche pour personne morale
     dit « Entreprise, par le SIRET », une personne physique « Personne, si FranceConnect » ; totaux du pied de page calculés, sans
     « corpus complet » ni « 6 911 ». Cas faux : la règle inversée est vue ; sans identite_champs.json, la page vit.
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
        slim(a / "slim_20260115.jsonl", [[5, "publiee", "", 1, "5", "O", "autre", "1", "t", "s", "en trop"], [3, "publiee", "", 7, "333", "Org C", "association", "69", "z", "Service C"]])
        r = subprocess.run([sys.executable, str(ICI / "journal_publications.py"), "--carto", t, "--reconstruire", "--sortie", str(Path(t) / "j.json")], capture_output=True, text=True)
        J = json.loads((Path(t) / "j.json").read_text(encoding="utf-8")) if (Path(t) / "j.json").exists() else {"releves": []}
        R3 = next((x for x in J["releves"] if x["date"] == "2026-01-15"), {})
        b = [p for p in R3.get("points", []) if p["regle"] == "B"]
        ok = (r.returncode == 0 and "ALERTE" in r.stdout and R3.get("total") == 2 and R3.get("colonnes", [])[-1:] == ["colonne 11 (inconnue)"]
              and R3.get("organismes") == 2 and b and "colonne 11 (inconnue)" in b[0]["libelle"] and "en trop" not in json.dumps(J, ensure_ascii=False))
        verifie("TB2 cas faux : une ligne plus longue que les colonnes connues donne une ALERTE, jamais un arrêt ; relevé écrit avec les colonnes connues "
                "(champ en trop ignoré), la règle B nomme la colonne inconnue", bool(ok), f"code {r.returncode}, {r.stdout[-200:]} {R3.get('colonnes')} {b}")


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
            # Dates attendues lues dans le journal (dernier relevé et son précédent), au lieu de dates écrites en dur (décision de
            # l'éditeur du 24 décembre 2026) ; mise en forme recalculée ici, sans le code de la page.
            MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
            fr = lambda d: f"{'1er' if int(d[8:10]) == 1 else int(d[8:10])} {MOIS[int(d[5:7]) - 1]} {d[:4]}"
            der = J["releves"][-1]; d1, d0, nj = fr(der["date"]), fr(der["precedent"]), der["jours"]
            a_dates = lambda txt, x, y, n: x in txt and y in txt and f"{n} jour" in txt
            ok1 = a_dates(v["dates"], d1, d0, nj)
            verifie(f"TB4 zone 1 : la phrase d'introduction nomme les deux dates comparées, lues dans le journal ({d1}, {d0}, {nj} jours)", ok1, v["dates"])
            verifie("TB4 zone 1, cas faux : une phrase sans la date du dernier relevé, ou avec un autre intervalle, est refusée",
                    not a_dates(v["dates"].replace(d1, "XX"), d1, d0, nj) and not a_dates(v["dates"].replace(f"{nj} jour", f"{nj + 1} jour"), d1, d0, nj), v["dates"])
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
    charte = {k for k, _ in re.findall(r"(--[\w-]+):\s*([^;]+);", root)}
    html = (RACINE / "explorer.html").read_text(encoding="utf-8")
    def ecarts(h):
        e = []
        tete = h[:h.index("<style")]
        if '<link rel="stylesheet" href="commun.css">' not in tete: e.append("commun.css non liée avant le <style>")
        if re.search(r"#tdb\{--", h): e.append("copie #tdb{--…}")
        css = h[h.index("<style"):h.index("</style>")]
        m = re.search(r":root\{(.*?)\}", css, re.S)
        red = sorted(k for k in re.findall(r"(--[\w-]+)\s*:", re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)) if k in charte) if m else []
        if red: e.append(f"jetons de la charte redéfinis : {red[:5]}")
        return e
    e = ecarts(html)
    f1 = ecarts(html.replace("/* tableau de bord : début", "#tdb{--ink:#000000;}\n/* tableau de bord : début", 1))
    i = html.index(":root{", html.index("<style")) + 6
    f2 = ecarts(html[:i] + "--paper:#ffffff;" + html[i:])
    verifie(f"TB5 #tdb prend les {len(charte)} jetons de commun.css, que la page lie : aucune copie, aucun jeton de la charte redéfini ; "
            "cas faux (copie #tdb réintroduite, --paper redéfini) vus", not e and bool(f1) and bool(f2), f"{e} {f1} {f2}")


RENDU_SOMBRE = """() => { const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number); const f = (x) => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); };
    return .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]); };
  const ct = (a, b) => { const x = lum(a), y = lum(b); return +((Math.max(x, y) + .05) / (Math.min(x, y) + .05)).toFixed(2); };
  const st = (s) => getComputedStyle(document.querySelector(s));
  const zone = st('#tdb .tdb-zone').backgroundColor, meth = st('#tdb .tdb-methode');
  return { page: lum(getComputedStyle(document.body).backgroundColor), tdb: lum(st('#tdb').backgroundColor), zone: lum(zone),
    hausse: ct(st('#tdb .hausse').color, zone), baisse: (() => { const e = document.createElement('span'); e.className = 'baisse'; document.querySelector('#tdb .tdb-zone').appendChild(e);
      const c = getComputedStyle(e).color; e.remove(); return ct(c, zone); })(),
    texte: ct(st('#tdb .tdb-chiffre .v').color, zone), methode: ct(meth.color, meth.backgroundColor), filet: ct(st('#tdb .tdb-point').borderLeftColor, zone),
    regle: ct(st('#tdb .tdb-regle').color, st('#tdb .tdb-regle').backgroundColor) }; }"""


def lisible(v):
    return v["hausse"] >= 4.5 and v["baisse"] >= 4.5 and v["texte"] >= 4.5 and v["methode"] >= 4.5 and v["filet"] >= 3 and v["regle"] >= 4.5


def tb6_tb7():
    from playwright.sync_api import sync_playwright
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    class Brut(http.server.SimpleHTTPRequestHandler):   # aucun charset dans l'en-tête, comme un serveur local quelconque
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".html": "text/html", ".json": "application/json"}
        def log_message(self, *a): pass
    brut = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Brut, directory=str(RACINE)))
    threading.Thread(target=brut.serve_forever, daemon=True).start()
    u = f"http://127.0.0.1:{srv.server_address[1]}/explorer.html#stats"; ub = f"http://127.0.0.1:{brut.server_address[1]}/explorer.html#stats"
    html = (RACINE / "explorer.html").read_text(encoding="utf-8")
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            def rendu(scheme, theme=None, corps=None, url=u):
                pg = b.new_page(viewport={"width": 1280, "height": 900}, color_scheme=scheme); err = []
                pg.on("pageerror", lambda e: err.append(str(e)))
                if corps is not None: pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps))
                pg.goto(url, wait_until="load", timeout=180000)
                if theme: pg.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
                try: pg.wait_for_selector("#tdb .tdb-point", timeout=120000); v = pg.evaluate(RENDU_SOMBRE)
                except Exception as e: v = {"erreur": str(e)[:120]}
                pg.close(); return v, err
            sombre = lambda h: re.findall(r"prefers-color-scheme:\s*dark|data-theme", h[h.index("<style"):h.index("</style>")])
            injecte = html.replace("</style>", "@media (prefers-color-scheme: dark){ :root{--paper:#18181b} }\n</style>", 1)
            verifie("TB6 plus de thème sombre (D1) : ni prefers-color-scheme: dark ni data-theme dans le <style> d'explorer.html ; cas faux (bloc sombre réintroduit) vu",
                    not sombre(html) and bool(sombre(injecte)), str(sombre(html)[:3]))
            v, err = rendu("dark")
            verifie(f"TB6 sombre demandé par le système : #tdb garde le fond clair de la charte, tout reste lisible (hausse {v.get('hausse')}:1, "
                    f"baisse {v.get('baisse')}:1, filet {v.get('filet')}:1)", "erreur" not in v and v["tdb"] > .5 and lisible(v) and not err, f"{v} {err[:1]}")
            # Focus au CLAVIER : une mise au point par programmation ne déclenche pas :focus-visible et lirait le contour par défaut
            # du navigateur. On clique sur le titre de #tdb (point de départ de la navigation séquentielle), puis Tab.
            def focus_clavier(scheme, theme=None, corps=None):
                pg = b.new_page(viewport={"width": 1280, "height": 900}, color_scheme=scheme)
                if corps is not None: pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps))
                pg.goto(u, wait_until="load", timeout=180000)
                if theme: pg.evaluate(f"document.documentElement.dataset.theme = '{theme}'")
                pg.wait_for_selector("#tdb .tdb-point", timeout=120000); pg.click("#tdb h2")
                vus = []
                for _ in range(12):
                    pg.keyboard.press("Tab")
                    r = pg.evaluate("""() => { const e = document.activeElement; if (!e || !e.closest('#tdb') || e.tagName !== 'SUMMARY') return null;
                      const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number); const f = (x) => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4); };
                        return .2126 * f(m[0]) + .7152 * f(m[1]) + .0722 * f(m[2]); };
                      let f = e.parentElement; while (f && getComputedStyle(f).backgroundColor.match(/rgba\\(.*, 0\\)$/)) f = f.parentElement;
                      const s = getComputedStyle(e), a = lum(s.outlineColor), z = lum(getComputedStyle(f).backgroundColor);
                      return { texte: e.textContent.trim(), visible: e.matches(':focus-visible'), style: s.outlineStyle, largeur: s.outlineWidth,
                               couleur: s.outlineColor, ct: +((Math.max(a, z) + .05) / (Math.min(a, z) + .05)).toFixed(2) }; }""")
                    if r and r["texte"] not in [x["texte"] for x in vus]: vus.append(r)
                    if len(vus) == 2: break
                pg.close(); return vus
            focus_ok = lambda vus: len(vus) == 2 and all(x["visible"] and x["style"] != "none" and x["ct"] >= 3 for x in vus)
            vus = focus_clavier("light")
            verifie(f"TB6 focus au clavier en clair : anneau de la charte à {' et '.join(str(x['ct']) for x in vus)}:1", focus_ok(vus), str(vus))
            v, _ = rendu("light")
            verifie(f"TB6 clair : #tdb garde le fond clair de la charte, tout reste lisible (hausse {v.get('hausse')}:1, baisse {v.get('baisse')}:1)", "erreur" not in v and v["tdb"] > .5 and lisible(v), str(v))
            # TB7 encodage : servie sans charset dans l'en-tête, la page vit (onglets, tableau de bord, aucune erreur JavaScript)
            v, err = rendu("light", url=ub)
            verifie("TB7 explorer.html servie sans charset dans l'en-tête : <meta charset=\"utf-8\"> en tête, la page vit (tableau de bord rendu, aucune erreur JavaScript)",
                    html.startswith('<meta charset="utf-8">') and "erreur" not in v and not err, f"{v} {err[:1]}")
            pg = b.new_page(); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
            pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html", body=html.replace('<meta charset="utf-8">\n', "", 1).encode("utf-8")))
            pg.goto(ub, wait_until="load", timeout=180000); pg.wait_for_timeout(4000)
            mort = pg.evaluate("!document.querySelector('#tdb')"); pg.close()
            verifie("TB7 cas faux : sans la balise, la même page servie sans charset meurt (erreur JavaScript, aucun onglet rendu)", bool(err) and mort, f"{err[:1]} {mort}")
            # TB8 barres cliquables de la vue générale : 24 px au moins (décision du 24 décembre 2026)
            def barres(largeur, corps=None):
                pg = b.new_page(viewport={"width": largeur, "height": 900})
                if corps is not None: pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps))
                pg.goto(u.replace("#stats", "#overview"), wait_until="load", timeout=180000)
                pg.wait_for_selector(".hbar-row.clickbar", timeout=120000)
                h = pg.evaluate("[...document.querySelectorAll('.hbar-row.clickbar')].map(e => e.getBoundingClientRect().height).filter(x => x > 0)")
                pg.close(); return h
            h1, h3 = barres(1280), barres(390)
            verifie(f"TB8 barres cliquables de la vue générale : {len(h1)} barres, au moins {min(h1 or [0]):.0f} px en 1280 et {min(h3 or [0]):.0f} px en 390 (24 px au moins)",
                    bool(h1) and bool(h3) and min(h1) >= 24 and min(h3) >= 24, f"{h1[:3]} {h3[:3]}")
            hf = barres(1280, html.replace("</style>", ".hbar-row.clickbar{min-height:0!important}\n</style>", 1))
            verifie(f"TB8 cas faux : sans la hauteur minimale, la barre retombe à {min(hf or [0]):.0f} px et est vue", bool(hf) and min(hf) < 24, str(hf[:3]))
            # TB9 étape d'identité
            cat = {d["demarche"]: d for i in range(4) for d in json.loads((RACINE / f"app_demarches_{i}.json").read_text(encoding="utf-8"))}
            relu = json.loads((RACINE / "donnees" / "assistant" / "identite_champs.json").read_text(encoding="utf-8"))["for_individual"]
            fi = lambda n, sans=False: cat[n]["for_individual"] if cat[n].get("for_individual") is not None else None if sans else relu.get(str(n))
            LIB = {None: "Non renseigné", False: "Entreprise, par le SIRET", True: "Personne, si FranceConnect"}
            def identite(corps=None, sans=False):
                pg = b.new_page(viewport={"width": 1280, "height": 900}); err = []; pg.on("pageerror", lambda e: err.append(str(e)[:160]))
                if corps is not None: pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps))
                if sans: pg.route("**/identite_champs.json", lambda r: r.fulfill(status=404, body=""))
                pg.goto(u.replace("#stats", "#demarches"), wait_until="load", timeout=180000); pg.wait_for_selector("#dem-tbody tr", timeout=120000)
                pg.click('[data-pagesize="100"]'); pg.wait_for_timeout(300)
                i = pg.evaluate("[...document.querySelectorAll('#content thead th')].findIndex(t => t.dataset.key === 'identite')")
                lire = "i => [...document.querySelectorAll('#dem-tbody tr')].map(t => [+t.dataset.demarche, t.cells[i].textContent])"
                L = pg.evaluate(lire, i); pg.fill("#dem-search", "consultation du domaine"); pg.wait_for_timeout(600); L += pg.evaluate(lire, i)
                pg.click('#dem-tbody tr[data-demarche="29928"]'); pg.wait_for_selector(".fiche-grid")
                try: pg.wait_for_function("() => document.querySelector('.fiche-grid').innerText.includes('pistes comprises')", timeout=30000)
                except Exception: pass
                fiche = pg.inner_text(".fiche-grid")
                r = {"lignes": L, "faux": [x for x in L if x[1] != LIB[fi(x[0], sans)]],
                     "fiche": "Entreprise, par le SIRET" in fiche and "le SIRET est demandé avant" in fiche,
                     "noms": "Champs récupérables, pistes comprises" in fiche and "Dont comptés dans la liste des démarches : 0 champ et 0 pièce" in fiche.replace("\u00a0", " "), "pied": pg.inner_text("footer"), "err": err}
                pg.close(); return r
            r = identite(); n = f"{len(cat):,}".replace(",", " "); plat = " ".join(r["pied"].replace("\u202f", " ").replace("\u00a0", " ").split())
            verifie(f"TB9 liste ({len(r['lignes'])} lignes) et fiche 29928 : étape d'identité de chaque démarche, aucune erreur", len(r["lignes"]) > 100 and not r["faux"] and r["fiche"] and not r["err"],
                    f"{r['faux'][:3]} fiche {r['fiche']} {r['err'][:1]}")
            verifie("TB9 fiche 29928 : « pistes comprises », et rappel du compte de la liste (deux nombres, deux noms)", r["noms"])
            verifie(f"TB9 pied de page : {n} démarches, calculé ; « corpus complet » et « 6 911 » retirés", n in plat and "corpus complet" not in plat and '<div class="v">6 911</div>' not in html, plat[-200:])
            r = identite(html.replace("fi===false ? 'entreprise'", "fi===true ? 'entreprise'", 1).replace("(fi===true ? 'personne' : null)", "(fi===false ? 'personne' : null)", 1))
            verifie("TB9 cas faux : la règle inversée est vue", len(r["faux"]) > 50, str(len(r["faux"])))
            r = identite(sans=True)
            verifie("TB9 sans identite_champs.json : la page vit et garde l'étape d'identité du catalogue", not r["err"] and not r["faux"] and r["fiche"], f"{r['err'][:1]} {r['faux'][:2]}")
            b.close()
    finally:
        srv.shutdown(); brut.shutdown()


if __name__ == "__main__":
    tb1(); tb2(); tb3(); tb5(); tb4(); tb6_tb7()
    print(f"\nTableau de bord : {'tous les tests passent' if not ECHECS else str(len(ECHECS)) + ' échec(s)'}.")
    sys.exit(1 if ECHECS else 0)
