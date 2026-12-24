#!/usr/bin/env python3
"""« Parcourir » et carte des démarches par département (PR B de la consigne du 9 décembre 2026), dans Chromium (Playwright),
sur la page du dépôt servie en local. Les attentes sont lues dans services_dn.json et index.json, jamais écrites à la main.

    python3 scripts/assistant/test_carte_departements.py                 # contrôles
    python3 scripts/assistant/test_carte_departements.py --captures DIR  # et captures d'écran dans DIR

Vérifie :
  K1 Loiret (#parcourir-45) : un groupe par service (nombre de services et de démarches de services_dn.json), la préfecture du
     Loiret et ses démarches (nombre lu dans services_dn.json, garde-fou de 25 % autour de 42), pastille « Service régional », intitulé d'origine sous chaque démarche ;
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
  K9 aucune exception JavaScript ;
  K10 opérateurs nationaux (operateurs_nationaux.json, PR C) : à Paris, chaque service de la liste est dans le bloc replié des
     organismes nationaux avec la pastille « Opérateur national », ni dans la liste principale ni sur la carte ; un service
     d'établissement ou indéterminé hors de la liste reste dans la liste principale et sur la carte ;
  K11 carte de France : chaque département a le niveau de teinte de son nombre de démarches (services_dn.json : aucune, 1 à
     25, 26 à 75, 76 à 150, plus de 150) ; la légende donne ces cinq niveaux et le nombre de départements de chacun ; « aucune »
     a des hachures.
  K12 filtre « Ministère » (PR H), au clavier : dans le Loiret, cocher « Justice » (Tab puis Espace) ne laisse que les services
     qui ont au moins une démarche de ce ministère, avec leurs comptes (services_dn.json), le compte de la case, la phrase
     d'état et l'adresse #parcourir-45&ministere=justice ; « Non renseigné » donne ses propres comptes ;
  K13 carte de France filtrée (#carte&ministere=justice) : chaque département a le nombre de démarches distinctes du filtre et
     le niveau de teinte qui va avec (mêmes seuils), « aucune » hachurée, légende recalculée, filtre dit sous le titre, liens
     qui gardent le filtre ;
  K14 lien profond à deux ministères (#parcourir-75&ministere=education,justice) : cases cochées à l'ouverture, une démarche à
     plusieurs familles comptée une fois ; décocher met l'adresse à jour ;
  K15 aucun filtre : liste du Loiret et de Paris, bandeau et carte de France identiques à la page de origin/main (même données) ;
  K16 version avec assistant : le filtre y est, et « Voir la carte » garde le filtre (#carte-45&ministere=justice) ;
  K17 mesure « Dossiers » : teinte de la carte de France selon les dossiers déposés (champ n de l'index), légende en dossiers.
  K18 « Où aller » (PR E1, carte.js), Paris, Nord, La Réunion (#d=SP-F2882&c=…&cp=…) : chaque couche de la légende a sa
      forme (cercle, hexagone, étoile, repère ; pointillés pour l'itinérant) et un libellé, jamais « médiation » seul ; le
      nombre de chaque ligne est celui des marqueurs de cette forme, leur total celui des marqueurs ; chaque marqueur est
      focalisable (Tab), nommé, et Entrée ouvre son info-bulle.
  K19 « Où aller » par département (PR E2), Paris, Nord, La Réunion, Lozère : requêtes réseau relevées ; la table de
      voisinage et les fichiers par département (_sans_dep.json compris) sont lus, jamais les fichiers complets ; chaque
      fichier une seule fois. Uvea (Wallis-et-Futuna, 5e France services à plus de 50 km) : repli, fichiers complets lus.
Leaflet vient d'Internet (cdnjs) : sans lui, K2 et K5 ne sont pas vérifiés (dit, sans échec). Les tuiles (Plan IGN, OpenStreetMap) sont
servies sans réseau par tuiles_simulees.py : aucun contrôle ne lit le fond de carte.
"""
import functools, http.server, json, math, subprocess, sys, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuiles_simulees as TS  # noqa: E402  (fond de carte servi sans réseau)

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
# K19 : nombre de France services attendu, lu directement dans france_services.json (sans ou_aller.js ni lieux_departements.py),
# au lieu d'un nombre écrit en dur (décision de l'éditeur du 24 décembre 2026). Garde-fou : plus de 5 % d'écart au repère
# daté (3 081 le 8 décembre 2026) échoue, avec son cas faux.
NFS_REPERE, NFS_REPERE_DATE = 3081, "2026-12-08"
NFS_ATTENDU = len(json.loads((D / "france_services.json").read_text(encoding="utf-8"))["structures"])
dans5 = lambda v, ref: abs(v - ref) <= 0.05 * ref
echecs = 0


def verifie(nom, ok, detail=""):
    global echecs
    print(("OK      " if ok else "ÉCHEC   ") + nom + ("" if ok or not detail else " — " + str(detail)[:400]))
    echecs += not ok


def attendus(fil=None, dossiers=False):
    """Attentes par département ; fil : codes de ministères cochés (None : pas de filtre) ; dossiers : poids des démarches
    (champ n de l'index) dans « total »."""
    sv = json.load(open(D / "services_dn.json")); ops = set(sv.get("operateurs_nationaux", []))
    codes = [m[0] for m in sv.get("ministeres", [])]
    passe = lambda e: fil is None or bool({codes[k] for k in (e[3] if isinstance(e[3], list) else [e[3]])} & set(fil))
    ix = {r["id"]: r for r in json.load(open(D / "index.json")) if r["k"] == "dn"}
    lim = json.load(open(D / "limites_dn.json"))
    retirees = set(lim.get("introuvables", [])) | set(lim.get("closes", {}))
    # dates limites de dépôt passées : retirées par la page (Moteur.appliquerLimites, heure locale)
    maintenant = __import__("datetime").datetime.now().strftime("%Y-%m-%dT%H:%M")
    retirees |= {k for k, v in lim.get("limites", {}).items() if v < maintenant}
    jour = __import__("datetime").date.today().isoformat()
    A = {}
    for i, x in enumerate(sv["services"]):
        ouv = [e for e in x[7] if f"DN-{e[0]}" in ix and f"DN-{e[0]}" not in retirees and not (ix[f"DN-{e[0]}"].get("fe") and ix[f"DN-{e[0]}"]["fe"] < jour)]
        dem = [e for e in ouv if passe(e)]
        a = A.setdefault(x[0], {"services": 0, "nat": 0, "sans": 0, "noms": {}, "lieux": [], "total": 0, "ops": [], "hors": [], "ouvertes": 0, "par_min": {}, "places": []})
        a["ouvertes"] += len(ouv)
        for e in ouv:
            for k in (e[3] if isinstance(e[3], list) else [e[3]]): a["par_min"][codes[k]] = a["par_min"].get(codes[k], 0) + 1
        if not dem: continue
        a["noms"][x[1]] = len(dem); a["total"] += sum(ix[f"DN-{e[0]}"].get("n") or 0 for e in dem) if dossiers else len(dem)
        if i in ops: a["ops"].append(x[1])
        elif x[4] in ("ind", "etab") and any(e[1] >= 0 for e in dem): a["hors"].append(x[1])
        if x[4] == "nat" or i in ops: a["nat"] += len(dem); continue
        a["services"] += any(e[1] >= 0 for e in dem)   # services de la liste principale (au moins une démarche placée)
        if any(e[1] >= 0 for e in dem): a["places"].append(sum(e[1] >= 0 for e in dem))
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
            pg = TS.intercepter(nav.new_page(viewport={"width": largeur, "height": 900}))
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
        # Démarches de la préfecture du Loiret : attente lue dans services_dn.json (A, calcul de ce test), au lieu de 42 écrit
        # en dur (décision de l'éditeur du 24 décembre 2026) ; garde-fou de 25 % autour du repère 42 du 8 décembre 2026.
        pref45 = a["noms"].get("Préfecture - Loiret")
        dans25 = lambda v, ref: v is not None and abs(v - ref) <= 0.25 * ref
        verifie(f"K1 attente lue dans services_dn.json : préfecture du Loiret, {pref45} démarches, à 25 % au plus du repère 42 (2026-12-08) ; "
                "cas faux : 53 (+26 %) et 31 (−26 %) échouent, 52 passe", dans25(pref45, 42) and not dans25(53, 42) and not dans25(31, 42) and dans25(52, 42), str(pref45))
        verifie(f"K1 Loiret : {a['services']} services regroupés (services_dn.json, hors adresse non localisée), préfecture du Loiret et ses {pref45} démarches, pastille « Service régional », intitulé d'origine sous chaque démarche",
                r["n"] == a["services"] and noms.get("Préfecture - Loiret") == pref45 and pref45 is not None and "Service régional" in r["pastilles"] and r["org"],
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
        # K10 opérateurs nationaux : bloc replié, pastille, hors de la liste principale et de la carte
        r = pg.evaluate("""() => { const nom = (d) => d.querySelector('summary').childNodes[0].textContent.trim();
          return { princ: [...document.querySelectorAll('#p-groupes > .p-groupe')].map(nom),
            nat: [...document.querySelectorAll('#p-nat .p-groupe')].map((d) => [nom(d), (d.querySelector('summary .p-pastille') || {}).textContent || '']) }; }""")
        nat = dict(r["nat"]); ops75 = A["75"]["ops"]; hors = A["75"]["hors"][0] if A["75"]["hors"] else None
        ok = ops75 and all(nat.get(o) == "Opérateur national" and o not in r["princ"] for o in ops75) and hors in r["princ"] and hors not in nat
        pg.click("#p-voir-carte")
        try:
            pg.wait_for_selector("#p-map .mq", timeout=20000); pg.wait_for_timeout(800)
            carte = pg.evaluate("() => [...new Set(P_GR.flatMap((g) => g.items.map((x) => x.s.nom)))]")
            ok = ok and not set(ops75) & set(carte) and hors in carte
        except Exception:
            carte = None; print("        K10 Leaflet injoignable : carte non vérifiée")
        verifie(f"K10 opérateurs nationaux ({', '.join(ops75)}) : bloc replié, pastille « Opérateur national », ni dans la liste principale ni sur la carte ; « {hors} » (hors de la liste) reste dans la liste et sur la carte",
                ok, json.dumps([r["nat"], hors in r["princ"], carte and len(carte)], ensure_ascii=False))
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
        # K11 niveaux de teinte et légende
        bornes = [0, 25, 75, 150, float("inf")]; niv = lambda k: next(i for i, b in enumerate(bornes) if k <= b)
        r = pg.evaluate("""() => ({ liens: [...document.querySelectorAll('#carte svg a')].map((a) => [a.getAttribute('href').slice(11), a.getAttribute('class'), +a.dataset.n]),
          leg: [...document.querySelectorAll('#carte .p-legende-fr li')].map((li) => li.textContent.replace(/[\u202f\xa0]/g, ' ')),
          hach: !!document.querySelector('#carte pattern#p-hachures') && getComputedStyle(document.querySelector('#carte a.n0 path, #carte a.n0 rect') || document.body).fill.includes('p-hachures') })""")
        faux = [(c, k, n) for c, k, n in r["liens"] if k != f"n{niv(A.get(c, {}).get('total', 0))}" or n != A.get(c, {}).get("total", 0)]
        codes = {c for c, _, _ in r["liens"]}; par = [0] * 5
        for c in codes: par[niv(A.get(c, {}).get("total", 0))] += 1
        libelles = ["aucune démarche", "1 à 25 démarches", "26 à 75 démarches", "76 à 150 démarches", "plus de 150 démarches"]
        leg = [f"{t} ({p} département{'s' if p > 1 else ''})" for t, p in zip(libelles, par)]
        verifie(f"K11 carte de France : niveau de teinte de chaque département selon son nombre de démarches (services_dn.json), légende en cinq niveaux {par}, hachures pour « aucune »",
                not faux and r["leg"] == leg and (r["hach"] or not par[0]), json.dumps([faux[:5], r["leg"], leg, r["hach"]], ensure_ascii=False))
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
        # ---------- PR H : filtre « Ministère » et mesure
        etat = """() => ({ groupes: [...document.querySelectorAll('#p-groupes > .p-groupe')].map((d) => [d.querySelector('summary').childNodes[0].textContent.trim(), d.querySelectorAll('li').length]),
          total: document.getElementById('p-total').innerText.replace(/[\u202f\xa0]/g, ' '), hash: location.hash,
          coches: [...document.querySelectorAll('#p-min input:checked')].map((c) => c.value),
          cases: Object.fromEntries([...document.querySelectorAll('#p-min label')].map((l) => [l.querySelector('input').value, l.innerText.replace(/[\u202f\xa0]/g, ' ')])),
          resume: document.getElementById('p-min-resume').textContent, aide: document.getElementById('p-min-aide').textContent,
          legendes: [...document.querySelectorAll('#p-min legend')].map((l) => l.textContent) })"""
        J = attendus(["justice"]); NR = attendus(["non_renseigne"])
        pg = page("#parcourir-45"); liste_prete(pg)
        pg.click("#p-min-resume")   # ouvre le repli
        pg.focus("#p-min-justice"); pg.keyboard.press("Space"); pg.wait_for_timeout(300); liste_prete(pg)
        r = pg.evaluate(etat); a = J.get("45", {}); a0 = A["45"]
        n_attendu = a.get("total", 0)
        ok = (len(r["groupes"]) == a.get("services", 0) and len(r["groupes"]) < a0["services"] and r["hash"] == "#parcourir-45&ministere=justice" and r["coches"] == ["justice"]
              and f"({a0['par_min'].get('justice', 0)})" in r["cases"]["justice"] and "Ministère : Justice." in r["total"]
              and (f"{n_attendu} démarche correspond" in r["total"] or f"{n_attendu} démarches correspondent" in r["total"])
              and sorted(n for _, n in r["groupes"]) == sorted(a.get("places", []))
              and r["legendes"] == ["Ministères", "Autres déclarations", "Non renseigné"] and r["aide"])
        verifie(f"K12 Loiret, « Justice » coché au clavier : {a.get('services', 0)} service(s) sur {a0['services']}, {n_attendu} démarche(s) (services_dn.json), case « ({a0['par_min'].get('justice', 0)}) », état annoncé, adresse #parcourir-45&ministere=justice ; groupes du filtre dans l'ordre ministères, autres déclarations, non renseigné",
                ok, json.dumps([r, a.get("services"), n_attendu], ensure_ascii=False))
        capture(pg, "loiret_justice.png")
        pg.uncheck("#p-min-justice"); pg.check("#p-min-non_renseigne"); pg.wait_for_timeout(300); liste_prete(pg)
        r = pg.evaluate(etat); b = NR.get("45", {})
        verifie(f"K12b Loiret, « Non renseigné » : {b.get('services', 0)} service(s), {b.get('total', 0)} démarche(s), case « ({a0['par_min'].get('non_renseigne', 0)}) »",
                len(r["groupes"]) == b.get("services", 0) and f"({a0['par_min'].get('non_renseigne', 0)})" in r["cases"]["non_renseigne"] and sorted(n for _, n in r["groupes"]) == sorted(b.get("places", []))
                and r["hash"] == "#parcourir-45&ministere=non_renseigne", json.dumps(r, ensure_ascii=False))
        pg.close()
        # K13 carte de France filtrée
        pg = page("#carte&ministere=justice"); pg.wait_for_selector("#carte svg a", timeout=30000); pg.wait_for_timeout(300)
        r = pg.evaluate("""() => ({ liens: [...document.querySelectorAll('#carte svg a')].map((a) => [a.getAttribute('href'), a.getAttribute('class'), +a.dataset.n, a.getAttribute('aria-label')]),
          leg: [...document.querySelectorAll('#carte .p-legende-fr li')].map((li) => li.textContent.replace(/[\u202f\xa0]/g, ' ')),
          legLabel: document.querySelector('#carte .p-legende-fr').getAttribute('aria-label'), filtre: (document.getElementById('p-france-filtre') || {}).textContent || '',
          desc: document.querySelector('#carte svg').getAttribute('aria-describedby'), coche: document.getElementById('p-min-justice').checked })""")
        faux = [(h, k, n) for h, k, n, _ in r["liens"] if not h.endswith("&ministere=justice") or k != f"n{niv(J.get(h[11:].split('&')[0], {}).get('total', 0))}" or n != J.get(h[11:].split('&')[0], {}).get("total", 0)]
        par = [0] * 5
        for c in {h[11:].split("&")[0] for h, _, _, _ in r["liens"]}: par[niv(J.get(c, {}).get("total", 0))] += 1
        leg = [f"{t} ({p} département{'s' if p > 1 else ''})" for t, p in zip(libelles, par)]
        verifie(f"K13 carte de France filtrée sur « Justice » : démarches distinctes du filtre par département, mêmes seuils, légende {par}, filtre dit et décrit, liens qui gardent le filtre",
                not faux and r["leg"] == leg and "Justice" in r["filtre"] and "Justice" in r["legLabel"] and r["desc"] == "p-france-filtre" and r["coche"] and par[0] > 0,
                json.dumps([faux[:5], r["leg"], leg, r["filtre"], r["legLabel"]], ensure_ascii=False))
        capture(pg, "france_justice.png", "#carte")
        # K17 mesure « Dossiers » (même page)
        pg.click("#p-min-resume")
        pg.click("#p-min-effacer"); pg.check('input[name="p-mesure"][value="dossiers"]'); pg.wait_for_timeout(400)
        DO = attendus(None, dossiers=True); bd = [0, 5000, 20000, 80000, float("inf")]; nivd = lambda k: next(i for i, b in enumerate(bd) if k <= b)
        r = pg.evaluate("""() => ({ liens: [...document.querySelectorAll('#carte svg a')].map((a) => [a.getAttribute('href').slice(11), a.getAttribute('class'), +a.dataset.n]),
          leg: [...document.querySelectorAll('#carte .p-legende-fr li')].map((li) => li.textContent.replace(/[\u202f\xa0]/g, ' ')), filtre: (document.getElementById('p-france-filtre') || {}).textContent || '', hash: location.hash })""")
        faux = [(c, k, n) for c, k, n in r["liens"] if k != f"n{nivd(DO.get(c, {}).get('total', 0))}" or n != DO.get(c, {}).get("total", 0)]
        verifie("K17 mesure « Dossiers » : teinte de la carte de France selon les dossiers déposés (champ n de l'index), légende en dossiers, filtre effacé",
                not faux and r["leg"][1].startswith("1 à 5 000 dossiers") and "dossiers déposés" in r["filtre"] and r["hash"] == "#carte", json.dumps([faux[:5], r], ensure_ascii=False))
        capture(pg, "france_dossiers.png", "#carte")
        pg.close()
        # K14 lien profond à deux ministères, Paris
        EJ = attendus(["education", "justice"]); E = attendus(["education"])
        pg = page("#parcourir-75&ministere=education,justice"); liste_prete(pg); r = pg.evaluate(etat)
        a = EJ.get("75", {})
        nb = lambda k: f"{k:,}".replace(",", " ")
        ok1 = sorted(r["coches"]) == ["education", "justice"] and len(r["groupes"]) == a.get("services") and sorted(n for _, n in r["groupes"]) == sorted(a.get("places", [])) \
            and f"{nb(a['total'])} démarches correspondent" in r["total"]
        pg.click("#p-min-resume"); pg.uncheck("#p-min-justice"); pg.wait_for_timeout(300); liste_prete(pg); r2 = pg.evaluate(etat); b = E.get("75", {})
        verifie(f"K14 Paris, #parcourir-75&ministere=education,justice : cases cochées à l'ouverture, {a.get('services')} services et {a.get('total')} démarches (une démarche à plusieurs familles comptée une fois) ; décocher « Justice » : adresse et liste à jour ({b.get('services')} services)",
                ok1 and r2["hash"] == "#parcourir-75&ministere=education" and len(r2["groupes"]) == b.get("services") and sorted(n for _, n in r2["groupes"]) == sorted(b.get("places", [])),
                json.dumps([r, r2, a.get("services"), a.get("total")], ensure_ascii=False))
        pg.close()
        # K15 aucun filtre : identique à la page de origin/main (mêmes données)
        avant = subprocess.run(["git", "show", "origin/main:trouver-sa-demarche.html"], cwd=RACINE, capture_output=True, text=True).stdout
        def page_avant(hash_):
            pg = TS.intercepter(nav.new_page(viewport={"width": 1280, "height": 900}))
            pg.route("**/trouver-sa-demarche-avant.html", lambda route: route.fulfill(status=200, content_type="text/html; charset=utf-8", body=avant))
            pg.goto(url.replace("trouver-sa-demarche.html", "trouver-sa-demarche-avant.html") + hash_)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=60000); return pg
        vue = """() => ({ g: document.getElementById('p-groupes').innerHTML, t: document.getElementById('p-total').innerHTML,
          f: (document.querySelector('#carte svg') || {}).innerHTML || '', l: (document.querySelector('#carte .p-legende-fr') || {}).outerHTML || '' })"""
        diff = []
        if avant:
            for h in ("#parcourir-45", "#parcourir-75", "#carte"):
                vues = []
                for f in (page, page_avant):
                    q = f(h)
                    if h == "#carte": q.wait_for_selector("#carte svg a", state="attached", timeout=30000)
                    else: liste_prete(q)
                    q.wait_for_timeout(300); vues.append(q.evaluate(vue)); q.close()
                if vues[0] != vues[1]: diff.append(h + " : " + ", ".join(k for k in vues[0] if vues[0][k] != vues[1][k]))
        verifie("K15 aucun filtre coché : liste et bandeau du Loiret et de Paris, carte de France et légende identiques à la page de origin/main", bool(avant) and not diff, diff or "page de origin/main introuvable")
        # K16 version avec assistant
        pg = page("#parcourir-45&ministere=justice", sans_api=True); liste_prete(pg); r = pg.evaluate(etat)
        lien = (pg.evaluate("() => (document.querySelector('#p-carte-lien a')||{}).href || ''"))
        verifie("K16 version avec assistant : filtre présent (cases, comptes), liste filtrée, « Voir la carte » garde le filtre (#carte-45&ministere=justice)",
                r["coches"] == ["justice"] and len(r["groupes"]) == J.get("45", {}).get("services", 0) and lien.endswith("#carte-45&ministere=justice") and not pg.is_hidden("#p-min"),
                json.dumps([r, lien], ensure_ascii=False))
        capture(pg, "artefact_justice.png")
        pg.close()
        # K18 « Où aller » : légende en formes et libellés, comptes, marqueurs au clavier
        for nom, h in (("Paris", "#d=SP-F2882&c=75056&cp=75015"), ("Nord (Lille)", "#d=SP-F2882&c=59350&cp=59000"), ("La Réunion (Saint-Denis)", "#d=SP-F2882&c=97411&cp=97400")):
            pg = page(h)
            try: pg.wait_for_selector("#carte-lieux-map .mq", timeout=40000); pg.wait_for_timeout(800)
            except Exception:
                print(f"        K18 {nom} : Leaflet ou API Géo injoignable, carte « Où aller » non vérifiée"); pg.close(); continue
            r = pg.evaluate("""() => ({ m: [...document.querySelectorAll('#carte-lieux-map .mq')].map((e) => [e.tabIndex, e.getAttribute('role'), e.getAttribute('aria-label') || '', e.dataset.forme]),
              leg: [...document.querySelectorAll('#carte-lieux-src .legende li')].map((li) => [li.dataset.forme, +li.dataset.n, li.innerText.replace(/[\\u00a0\\u202f]/g, ' ').trim(), !!li.querySelector('svg')]) })""")
            formes = [l[0] for l in r["leg"]]
            par = {f: sum(1 for x in r["m"] if x[3] == f) for f in formes}
            libelles = [l[2].rsplit(" : ", 1)[0] for l in r["leg"]]
            ok = (r["m"] and r["leg"] and len(set(formes)) == len(formes) and all(f for f in formes) and all(par[l[0]] == l[1] for l in r["leg"])
                  and sum(l[1] for l in r["leg"]) == len(r["m"]) and all(l[3] and t for l, t in zip(r["leg"], libelles))
                  and not any(t.lower().startswith("médiation") for t in libelles) and all(t == 0 and ro == "button" and a for t, ro, a, _ in r["m"]))
            pg.focus("#carte-lieux-map .mq"); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
            bulle = pg.evaluate("() => ({ focus: !!(document.activeElement && document.activeElement.classList.contains('mq')), t: (document.querySelector('#carte-lieux-map .leaflet-tooltip') || {}).textContent || '' })")
            verifie(f"K18 « Où aller », {nom} : {len(r['m'])} marqueurs, légende {' ; '.join(libelles)} : une forme par couche, nombres égaux aux marqueurs ; marqueurs focalisables et nommés, Entrée ouvre l'info-bulle",
                    ok and bulle["focus"] and bulle["t"], json.dumps([r, par, bulle], ensure_ascii=False))
            capture(pg, f"ou_aller_{h[17:22]}.png", "#carte-lieux")
            pg.close()
        # K19 « Où aller » : fichiers par département, repli seulement au-delà de R
        verifie(f"K19 attente lue dans les données : {NFS_ATTENDU} France services, à 5 % au plus du repère {NFS_REPERE} ({NFS_REPERE_DATE}) ; "
                "cas faux : 6 % d'écart échoue", dans5(NFS_ATTENDU, NFS_REPERE) and not dans5(round(NFS_REPERE * 1.06), NFS_REPERE), str(NFS_ATTENDU))
        for nom, h, repli in (("Paris", "#d=SP-F2882&c=75056&cp=75015", False), ("Nord (Lille)", "#d=SP-F2882&c=59350&cp=59000", False),
                              ("La Réunion (Saint-Denis)", "#d=SP-F2882&c=97411&cp=97400", False), ("Lozère (Mende)", "#d=SP-F2882&c=48095&cp=48000", False),
                              ("Uvea (Wallis-et-Futuna)", "#d=SP-F2882&c=98613", True)):
            req = []
            pg = TS.intercepter(nav.new_page(viewport={"width": 1280, "height": 900}))
            pg.on("pageerror", lambda e: exceptions.append(str(e).split("\n")[0]))
            pg.on("request", lambda q: req.append(q.url.split("/donnees/assistant/")[1]) if "/donnees/assistant/" in q.url else None)
            pg.goto(url + h); pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=60000)
            try: pg.wait_for_function("() => window.NFS", timeout=40000); pg.wait_for_timeout(1500)
            except Exception:
                print(f"        K19 {nom} : API Géo injoignable, « Où aller » non vérifié"); pg.close(); continue
            lieux = [x for x in req if x.startswith(("france_services", "mediation_numerique", "voisins_departements"))]
            complets = [x for x in lieux if x in ("france_services.json", "mediation_numerique.json")]
            par_dep = [x for x in lieux if "/" in x]
            nfs = pg.evaluate("() => window.NFS")
            ok = ("voisins_departements.json" in lieux and len(lieux) == len(set(lieux)) and nfs == NFS_ATTENDU
                  and (sorted(complets) == ["france_services.json", "mediation_numerique.json"] if repli else not complets and "france_services/_sans_dep.json" in par_dep and "mediation_numerique/_sans_dep.json" in par_dep))
            verifie(f"K19 « Où aller », {nom} : {len(par_dep)} fichier(s) par département, {'repli : fichiers complets lus' if repli else 'aucun fichier complet'}, chaque fichier une fois, NFS {nfs}",
                    ok, json.dumps(lieux, ensure_ascii=False))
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
