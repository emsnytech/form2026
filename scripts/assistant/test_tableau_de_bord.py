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
TB5  tokens de #tdb = :root de commun.css (charte) en clair (ligne écrite par scripts/sync_charte.py) ; en sombre, valeurs du :root sombre d'explorer.html (ses deux blocs) pour
     les tokens qu'il redéfinit ; cas faux : une valeur changée est vue.
TB6  rendu en sombre (automatique et manuel) : fond de #tdb sombre comme la page, chiffres en hausse et en baisse, méthode, règle
     lisibles, filet des points à 3:1 ; anneau de focus atteint au CLAVIER (Tab, :focus-visible) sur les deux blocs repliables, 3:1 ;
     en clair, rien ne change. Cas faux : sans --focus dans les blocs sombres, l'anneau tombe sous 3:1. Cas faux : sans les blocs sombres, fond clair dans une page sombre.
TB7  explorer.html servie sans charset dans l'en-tête : la page vit grâce à <meta charset="utf-8"> ; cas faux : sans la balise, elle meurt.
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


SOMBRE = {"--paper": "--paper", "--surface": "--surface", "--ink": "--ink", "--muted": "--muted", "--line": "--line", "--line2": "--line-strong",
          "--accent": "--accent", "--admin": "--admin", "--admin-doux": "--admin-soft", "--usager": "--usager", "--usager-doux": "--usager-soft",
          "--warn": "--warn", "--warn-doux": "--warn-soft", "--bad": "--bad", "--focus": "--accent"}


def tb5():
    commun = (RACINE / "commun.css").read_text(encoding="utf-8")
    root = re.sub(r"/\*.*?\*/", "", re.search(r":root\{(.*?)\n\}", commun, re.S).group(1), flags=re.S)
    attendu = {k: v.strip() for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", root)}
    html = (RACINE / "explorer.html").read_text(encoding="utf-8")
    vu = tokens(html)
    i = html.index("#tdb{--"); faux = tokens(html[:i] + html[i:].replace("--ink:#1e2022", "--ink:#000000", 1))
    verifie(f"TB5 #tdb porte les {len(attendu)} tokens du :root de commun.css (charte), à l'identique ; cas faux (ink changé) vu",
            vu == attendu and len(attendu) >= 40 and faux != attendu, f"écarts {[k for k in attendu if vu.get(k) != attendu[k]][:5]}")
    # Sombre : #tdb reprend les valeurs du :root sombre d'explorer.html (ses deux blocs : @media et data-theme), pour les tokens
    # qu'il redéfinit ; nom de la charte ← nom d'explorer.html.
    def sombre_page(h, motif):
        m = re.search(motif, h, re.S); return dict(re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))) if m else {}
    p_media = sombre_page(html, r'@media \(prefers-color-scheme: dark\)\{\s*:root:not\(\[data-theme="light"\]\)\{(.*?)\}')
    p_theme = sombre_page(html, r':root\[data-theme="dark"\]\{(.*?)\}')
    def sombre_tdb(h):
        a = re.search(r':root:not\(\[data-theme="light"\]\) #tdb\{(--[^}]*)\}', h); b = re.search(r':root\[data-theme="dark"\] #tdb\{(--[^}]*)\}', h)
        f = lambda m: {k: v.strip() for k, v in re.findall(r"(--[\w-]+):\s*([^;]+);", m.group(1))} if m else {}
        return f(a), f(b)
    att = {c: p_theme.get(e) for c, e in SOMBRE.items()}
    att_m = {c: p_media.get(e) for c, e in SOMBRE.items()}
    ma, th = sombre_tdb(html)
    i = html.index(':root[data-theme="dark"] #tdb{'); fa, fb = sombre_tdb(html[:i] + html[i:].replace("--usager:#4ade80", "--usager:#15803d", 1))
    verifie(f"TB5 sombre : les deux blocs sombres de #tdb (@media et data-theme) reprennent exactement les {len(att)} valeurs du :root sombre d'explorer.html "
            "(line2 ← line-strong, *-doux ← *-soft) ; cas faux (usager de la charte en sombre) vu",
            ma == att == att_m and th == att and None not in att.values() and fb != att, f"@media {ma} ; data-theme {th} ; attendu {att}")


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


def sombre_ok(v):
    return (v["page"] < .2) == (v["tdb"] < .2) and v["zone"] < .2 if v["page"] < .2 else v["tdb"] > .5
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
    sans_sombre = re.sub(r"@media \(prefers-color-scheme: dark\)\{ :root:not\(\[data-theme=\"light\"\]\) #tdb\{.*?\n:root\[data-theme=\"dark\"\] #tdb\{[^\n]*\n", "", html, flags=re.S)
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
            for nom, (sch, th) in {"automatique (prefers-color-scheme)": ("dark", None), "manuel (data-theme=\"dark\")": ("light", "dark")}.items():
                v, err = rendu(sch, th)
                verifie(f"TB6 sombre {nom} : fond de #tdb sombre comme la page ; chiffres en hausse ({v.get('hausse')}:1) et en baisse ({v.get('baisse')}:1), texte, méthode, "
                        f"étiquette de règle lisibles (4,5:1), filet des points ({v.get('filet')}:1, 3:1)", "erreur" not in v and sombre_ok(v) and lisible(v) and not err, f"{v} {err[:1]}")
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
            for nom, (sch, th) in {"automatique": ("dark", None), "manuel": ("light", "dark")}.items():
                vus = focus_clavier(sch, th)
                verifie(f"TB6 focus au clavier en sombre {nom} : Tab atteint les deux blocs repliables de #tdb, :focus-visible s'applique, anneau à "
                        f"{' et '.join(str(x['ct']) for x in vus)}:1 (3:1 exigé)", focus_ok(vus), str(vus))
            vus = focus_clavier("light")
            verifie(f"TB6 focus au clavier en clair : anneau de la charte à {' et '.join(str(x['ct']) for x in vus)}:1", focus_ok(vus), str(vus))
            sans_focus = re.sub(r"(#tdb\{--paper:#18181b;[^}]*?) --focus:#60a5fa;", r"\1", html)
            vus = focus_clavier("dark", corps=sans_focus)
            verifie("TB6 cas faux : sans --focus dans les blocs sombres de #tdb, l'anneau au clavier tombe sous 3:1 : refusé",
                    sans_focus != html and sans_focus.count("--focus:#60a5fa") == 0 and len(vus) == 2 and not focus_ok(vus), str(vus))
            v, _ = rendu("light")
            verifie(f"TB6 clair : #tdb garde le fond clair de la charte, tout reste lisible (hausse {v.get('hausse')}:1, baisse {v.get('baisse')}:1)", "erreur" not in v and v["tdb"] > .5 and lisible(v), str(v))
            v, _ = rendu("dark", corps=sans_sombre)
            verifie("TB6 cas faux : sans les blocs sombres de #tdb, en sombre, le fond de #tdb est clair dans une page sombre : refusé",
                    "erreur" not in v and sans_sombre != html and not sombre_ok(v), str(v))
            # TB7 encodage : servie sans charset dans l'en-tête, la page vit (onglets, tableau de bord, aucune erreur JavaScript)
            v, err = rendu("light", url=ub)
            verifie("TB7 explorer.html servie sans charset dans l'en-tête : <meta charset=\"utf-8\"> en tête, la page vit (tableau de bord rendu, aucune erreur JavaScript)",
                    html.startswith('<meta charset="utf-8">') and "erreur" not in v and not err, f"{v} {err[:1]}")
            pg = b.new_page(); err = []; pg.on("pageerror", lambda e: err.append(str(e)))
            pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html", body=html.replace('<meta charset="utf-8">\n', "", 1).encode("utf-8")))
            pg.goto(ub, wait_until="load", timeout=180000); pg.wait_for_timeout(4000)
            mort = pg.evaluate("!document.querySelector('#tdb')"); pg.close()
            verifie("TB7 cas faux : sans la balise, la même page servie sans charset meurt (erreur JavaScript, aucun onglet rendu)", bool(err) and mort, f"{err[:1]} {mort}")
            b.close()
    finally:
        srv.shutdown(); brut.shutdown()


if __name__ == "__main__":
    tb1(); tb2(); tb3(); tb5(); tb4(); tb6_tb7()
    print(f"\nTableau de bord : {'tous les tests passent' if not ECHECS else str(len(ECHECS)) + ' échec(s)'}.")
    sys.exit(1 if ECHECS else 0)
