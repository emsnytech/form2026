#!/usr/bin/env python3
"""« Parcourir » et carte des démarches par département (PR B de la consigne du 9 décembre 2026), dans Chromium (Playwright),
sur la page du dépôt servie en local. Les attentes sont lues dans services_dn.json et index.json, jamais écrites à la main.

    python3 scripts/assistant/test_carte_departements.py                 # contrôles
    python3 scripts/assistant/test_carte_departements.py --captures DIR  # et captures d'écran dans DIR

Vérifie :
  K1 Loiret (#parcourir-45) : un groupe par service (nombre de services et de démarches de services_dn.json), la préfecture du
     Loiret et ses 42 démarches, pastille « Service régional », intitulé d'origine sous chaque démarche ;
  K2 carte du Loiret : un marqueur par lieu (lieux à moins de 80 m réunis), chacun focalisable (Tab) avec un nom ; Entrée sur un
     marqueur affiche ses services dans le panneau ; « Voir les contacts publiés » les lit dans contacts_dn ; légende en formes
     et libellés ;
  K3 Paris (#parcourir-75) : bloc replié « Organismes nationaux dont le siège est dans ce département (N) », N de services_dn.json ;
  K4 département sans point : depuis la relecture de la PR B, aucun département de la liste n'est entièrement sans point
     (Saint-Martin a les siens, à Marigot) ; le test retire donc les lieux du 978 dans la réponse servie (services_dn.json) :
     liste, bloc « Adresse non localisée (N) », pas de bouton de carte. K4b : la vraie carte du 978 montre Marigot ;
  K5 DROM (#carte-971) : carte ouverte par l'adresse, marqueurs dans la Guadeloupe, aucun à Saint-Martin (97150, Marigot) ;
  K6 carte de France (#carte) : un lien focalisable par département, DROM et collectivités d'outre-mer compris ; le lien du
     Loiret mène à #parcourir-45 ;
  K7 filtre « Zone » : « Régionales » ne garde que les services régionaux ;
  K8 version avec assistant (FORM_SANS_API) : liste regroupée, aucune carte, « Voir la carte » vers la page FORM (#carte-45) ;
  K9 aucune exception JavaScript.
Les tuiles (Plan IGN) et Leaflet viennent d'Internet : sans réseau, K2 et K5 ne sont pas vérifiés (dit, sans échec).
"""
import functools, http.server, json, math, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
echecs = 0


def verifie(nom, ok, detail=""):
    global echecs
    print(("OK      " if ok else "ÉCHEC   ") + nom + ("" if ok or not detail else " — " + str(detail)[:400]))
    echecs += not ok


def attendus():
    sv = json.load(open(D / "services_dn.json"))
    ix = {r["id"]: r for r in json.load(open(D / "index.json")) if r["k"] == "dn"}
    lim = json.load(open(D / "limites_dn.json"))
    retirees = set(lim.get("introuvables", [])) | set(lim.get("closes", {}))
    jour = __import__("datetime").date.today().isoformat()
    A = {}
    for x in sv["services"]:
        dem = [e for e in x[7] if f"DN-{e[0]}" in ix and f"DN-{e[0]}" not in retirees and not (ix[f"DN-{e[0]}"].get("fe") and ix[f"DN-{e[0]}"]["fe"] < jour)]
        if not dem: continue
        a = A.setdefault(x[0], {"services": 0, "nat": 0, "sans": 0, "noms": {}, "lieux": []})
        a["noms"][x[1]] = len(dem)
        if x[4] == "nat": a["nat"] += len(dem); continue
        a["services"] += any(e[1] >= 0 for e in dem)   # services de la liste principale (au moins une démarche placée)
        a["sans"] += sum(e[1] < 0 for e in dem)
        for k, l in enumerate(x[6]):
            if any(e[1] == k for e in dem): a["lieux"].append((l[0], l[1]))
    for a in A.values():   # lieux à moins de 80 m réunis (même règle que la page, ordre des services de la page indifférent ici)
        g = []
        for p in a["lieux"]:
            if not any(6371000 * math.hypot((p[1] - q[1]) * math.pi / 180 * math.cos((p[0] + q[0]) * math.pi / 360), (p[0] - q[0]) * math.pi / 180) < 80 for q in g): g.append(p)
        a["grappes"] = len(g)
    return A


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent (pip install playwright && python3 -m playwright install chromium) : non testé."); return 1
    captures = Path(sys.argv[sys.argv.index("--captures") + 1]) if "--captures" in sys.argv else None
    if captures: captures.mkdir(parents=True, exist_ok=True)
    A = attendus()
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(RACINE))
    h.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/trouver-sa-demarche.html"
    exceptions = []
    with sync_playwright() as p:
        nav = p.chromium.launch()

        def page(hash_, sans_api=False, largeur=1280, sans_lieux=None):
            pg = nav.new_page(viewport={"width": largeur, "height": 900})
            if sans_lieux:   # lieux du département retirés de services_dn.json, dans la réponse servie à la page
                def retirer(route):
                    d = json.loads(route.fetch().text())
                    for x in d["services"]:
                        if x[0] == sans_lieux: x[6] = []; x[7] = [[e[0], -1, e[2]] for e in x[7]]
                    route.fulfill(status=200, content_type="application/json", body=json.dumps(d))
                pg.route("**/services_dn.json", retirer)
            pg.on("pageerror", lambda e: exceptions.append(str(e).split("\n")[0]))
            if sans_api: pg.add_init_script("window.FORM_SANS_API = true;")
            pg.goto(url + hash_)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=60000)
            return pg

        def liste_prete(pg):
            pg.wait_for_function("() => document.querySelector('#p-groupes .p-groupe, #p-groupes .p-bloc, #p-groupes .vide')", timeout=30000)

        def capture(pg, nom, sel=None):
            if captures: (pg.locator(sel) if sel else pg).screenshot(path=str(captures / nom), **({} if sel else {"full_page": False}))

        # K1 Loiret
        pg = page("#parcourir-45"); liste_prete(pg)
        r = pg.evaluate("""() => { const g = [...document.querySelectorAll('#p-groupes > .p-groupe')];
          return { n: g.length, noms: g.map((d) => [d.querySelector('summary').childNodes[0].textContent.trim(), d.querySelectorAll('li').length]),
            pastilles: [...document.querySelectorAll('#p-groupes > .p-groupe .p-pastille')].map((x) => x.textContent),
            org: [...document.querySelectorAll('#p-groupes li')].every((li) => li.querySelector('.p-org')), total: document.getElementById('p-total').innerText }; }""")
        a = A["45"]; noms = dict(r["noms"])
        verifie(f"K1 Loiret : {a['services']} services regroupés (services_dn.json, hors adresse non localisée), préfecture du Loiret et ses 42 démarches, pastille « Service régional », intitulé d'origine sous chaque démarche",
                r["n"] == a["services"] and noms.get("Préfecture - Loiret") == a["noms"].get("Préfecture - Loiret") == 42 and "Service régional" in r["pastilles"] and r["org"],
                json.dumps(r, ensure_ascii=False))
        capture(pg, "loiret_liste.png")
        # K2 carte du Loiret
        pg.click("#p-voir-carte")
        try:
            pg.wait_for_selector("#p-map .mq", timeout=20000); reseau = True
        except Exception:
            reseau = False; print("        K2 Leaflet injoignable : carte non vérifiée")
        if reseau:
            pg.wait_for_timeout(1500)
            m = pg.evaluate("""() => [...document.querySelectorAll('#p-map .mq')].map((e) => [e.tabIndex, e.getAttribute('aria-label') || '', e.getAttribute('role')])""")
            leg = pg.evaluate("""() => [...document.querySelectorAll('#p-carte-pied .legende li')].map((li) => [!!li.querySelector('svg'), li.innerText.trim()])""")
            verifie(f"K2a carte du Loiret : {a['grappes']} marqueurs (un par lieu, à 80 m près), tous focalisables et nommés ; légende en formes et libellés",
                    len(m) == a["grappes"] and all(t == 0 and l and ro == "button" for t, l, ro in m) and leg and all(s and t for s, t in leg), json.dumps([len(m), m[:3], leg], ensure_ascii=False))
            pg.focus("#p-map .mq"); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
            pan = pg.evaluate("""() => ({ h2: (document.querySelector('#p-panneau h2')||{}).textContent || '', h3: document.querySelectorAll('#p-panneau h3').length,
              li: document.querySelectorAll('#p-panneau li').length, focus: document.activeElement && document.activeElement.id })""")
            verifie("K2b Entrée sur un marqueur : le panneau affiche le lieu, ses services et leurs démarches, et prend le focus",
                    pan["h2"] and pan["h3"] >= 1 and pan["li"] >= 1 and pan["focus"] == "p-panneau-t", json.dumps(pan, ensure_ascii=False))
            # Préfecture : contacts publiés, à la demande
            pg.evaluate("""() => { const k = [...document.querySelectorAll('#p-map .mq')].find((e) => /Préfecture - Loiret/.test(e.getAttribute('aria-label'))) || [...document.querySelectorAll('#p-map .mq')].find((e) => /Préfecture/.test(e.getAttribute('aria-label'))); if (k) k.click(); }""")
            pg.wait_for_timeout(300)
            pg.click("#p-panneau .p-contacts")
            pg.wait_for_function("() => document.querySelector('#p-panneau .p-ct[data-ok]')", timeout=15000)
            ct = pg.evaluate("() => document.querySelector('#p-panneau .p-ct').innerText")
            verifie("K2c « Voir les contacts publiés » : contacts lus à la demande dans contacts_dn (source citée)", "Démarche Numérique" in ct or "Aucun contact" in ct, ct[:200])
            pg.wait_for_timeout(1500)
            capture(pg, "loiret_carte.png", "#p-carte")
        # K7 zone
        pg.select_option("#p-zone", "reg"); pg.wait_for_timeout(500)
        z = pg.evaluate("""() => [...document.querySelectorAll('#p-groupes > .p-groupe')].map((d) => !!d.querySelector('summary .p-pastille'))""")
        verifie("K7 filtre « Zone » : « Régionales » ne garde que des services régionaux", z and all(z), z)
        pg.close()
        # K3 Paris
        pg = page("#parcourir-75"); liste_prete(pg)
        r = pg.evaluate("""() => { const b = document.getElementById('p-nat'); return b ? { s: b.querySelector('summary').textContent, open: b.open } : null; }""")
        verifie(f"K3 Paris : bloc replié « Organismes nationaux dont le siège est dans ce département ({A['75']['nat']}) »",
                r and not r["open"] and r["s"].replace("\u202f", " ").replace("\xa0", " ") == f"Organismes nationaux dont le siège est dans ce département ({A['75']['nat']})", r)
        capture(pg, "paris_liste.png")
        pg.close()
        # K4 département sans point (lieux du 978 retirés dans la réponse servie)
        pg = page("#parcourir-978", sans_lieux="978"); liste_prete(pg)
        r = pg.evaluate("""() => ({ sans: (document.querySelector('#p-sans summary')||{}).textContent || '', bouton: !!document.getElementById('p-voir-carte') && !document.getElementById('p-voir-carte').hidden,
          carte: !document.getElementById('p-carte').hidden })""")
        n978 = sum(A["978"]["noms"].values()) - A["978"]["nat"]
        verifie(f"K4 département sans point (978, lieux retirés) : « Adresse non localisée ({n978}) », pas de carte",
                r["sans"] == f"Adresse non localisée ({n978})" and not r["bouton"] and not r["carte"], r)
        capture(pg, "sans_point_978.png")
        pg.close()
        # K4b vraie carte de Saint-Martin : Marigot
        pg = page("#carte-978"); liste_prete(pg)
        try:
            pg.wait_for_selector("#p-map .mq", timeout=20000); pg.wait_for_timeout(1500)
            noms = pg.evaluate("() => [...document.querySelectorAll('#p-map .mq')].map((e) => e.getAttribute('aria-label'))")
            verifie("K4b Saint-Martin (#carte-978) : ses lieux de Marigot (97150) sont sur sa carte", noms and all("97150" in n for n in noms), noms)
        except Exception:
            print("        K4b Leaflet injoignable : carte non vérifiée")
        capture(pg, "saint_martin.png")
        pg.close()
        # K5 Guadeloupe, carte ouverte par l'adresse
        pg = page("#carte-971"); liste_prete(pg)
        try:
            pg.wait_for_selector("#p-map .mq", timeout=20000)
            pg.wait_for_timeout(1500)
            pts = pg.evaluate("() => P_GR.map((g) => [g.lat, g.lon])")
            marigot = pg.evaluate("() => [...document.querySelectorAll('#p-map .mq')].map((e) => e.getAttribute('aria-label')).filter((n) => /97150|marigot|saint[- ]martin/i.test(n))")
            # Territoire du 971 tel que services.py le définit (BOITES) : la Guadeloupe, et Saint-Martin et Saint-Barthélemy, dont
            # les codes postaux (97150, 97133) commencent par 971.
            sys.path.insert(0, str(Path(__file__).parent)); import services as S
            verifie(f"K5 Guadeloupe (#carte-971) : carte ouverte par l'adresse, {A['971']['grappes']} marqueurs, tous dans le territoire du 971 (services.BOITES), aucun à Saint-Martin (97150, Marigot)",
                    len(pts) == A["971"]["grappes"] and all(S.dans_boite("971", la, lo) for la, lo in pts) and not marigot, [pts[:5], marigot])
            capture(pg, "guadeloupe_carte.png", "#p-carte")
        except Exception:
            print("        K5 Leaflet injoignable : carte non vérifiée")
        pg.close()
        # K6 France
        pg = page("#carte")
        pg.wait_for_selector("#carte svg a", timeout=30000)
        r = pg.evaluate("""() => { const a = [...document.querySelectorAll('#carte svg a')]; const f = a.filter((x) => x.getAttribute('tabindex') !== '-1');
          return { n: f.length, codes: f.map((x) => x.getAttribute('href').slice(11)), noms: f.every((x) => /: \\d/.test(x.getAttribute('aria-label') || '')) }; }""")
        attendu = 101 + 6
        verifie(f"K6a carte de France : {attendu} liens focalisables et nommés (départements, DROM, collectivités d'outre-mer), un seul par département",
                r["n"] == attendu and len(set(r["codes"])) == attendu and r["noms"] and {"971", "976", "75", "2A", "987"} <= set(r["codes"]), r)
        capture(pg, "france.png", "#carte")
        pg.click('#carte a[href="#parcourir-45"]:not([tabindex])'); liste_prete(pg)
        verifie("K6b le lien du Loiret mène à #parcourir-45 et à sa liste", pg.evaluate("() => location.hash") == "#parcourir-45" and pg.input_value("#p-dep") == "45")
        pg.close()
        # K8 version avec assistant
        pg = page("#parcourir-45", sans_api=True); liste_prete(pg)
        r = pg.evaluate("""() => ({ n: document.querySelectorAll('#p-groupes > .p-groupe').length, bouton: !!document.getElementById('p-voir-carte'),
          lien: (document.querySelector('#p-carte-lien a')||{}).href || '', cible: (document.querySelector('#p-carte-lien a')||{}).target || '', france: !document.getElementById('carte').hidden })""")
        verifie("K8 version avec assistant : liste regroupée, aucune carte, « Voir la carte » vers la page FORM (#carte-45, nouvel onglet)",
                r["n"] == A["45"]["services"] and not r["bouton"] and not r["france"] and r["lien"].endswith("trouver-sa-demarche.html#carte-45") and r["cible"] == "_blank", r)
        capture(pg, "artefact_loiret.png")
        pg.close()
        if captures:   # mobile (390 px) : carte du Loiret ouverte par l'adresse, au-dessus de la liste
            pg = page("#carte-45", largeur=390); liste_prete(pg)
            try: pg.wait_for_selector("#p-map .mq", timeout=20000); pg.wait_for_timeout(1500)
            except Exception: pass
            pg.screenshot(path=str(captures / "loiret_mobile.png"), full_page=False); pg.close()
        nav.close()
    verifie("K9 aucune exception JavaScript", not exceptions, exceptions[:3])
    srv.shutdown()
    print(f"\nParcourir et carte par département : {'tous les tests passent' if not echecs else f'{echecs} échec(s)'}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
