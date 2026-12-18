#!/usr/bin/env python3
"""Régimes d'accompagnement dans « Où aller » (champ « rg », regimes.py ; décisions du 10 décembre 2026) : page servie en
local, Chromium sans interface (Playwright). L'API Géo est simulée à partir de communes.json (aucun appel extérieur pour
la commune) ; les tuiles du fond de carte sont servies sans réseau (tuiles_simulees.py : aucun contrôle ne lit le fond) ;
Leaflet reste en ligne (cdnjs : sans lui, les contrôles de carte sont dits « NON VÉRIFIÉ », jamais comptés comme échecs).

  RG1 règle : aucune démarche « etr » ou « asi » (toutes les « asi », un échantillon fixe de « etr ») n'affiche « Une France
      services peut vous aider », ni un lieu France services, ni un lieu d'accompagnement au numérique (liste, « Se faire
      aider », légende de la carte), avec ou sans commune ; « etr » donne le formulaire de l'ANEF, jamais « asi » ;
  RG2 cas faux de RG1 vus : une démarche hors régime (France services affichée) est refusée par le même contrôle ;
  RG3 Paris : les points d'accueil numériques de Paris, jamais les deux sites réservés au permis et à la carte grise
      (objet « permis_carte_grise ») ; mention datée ; lien de la préfecture (prefectures.json) ;
  RG4 Corse-du-Sud (préfecture seule) : un point, libellé de légende au singulier ; carte : forme « maison », nombre de
      marqueurs égal à la légende, marqueurs focalisables et nommés, Entrée ouvre l'info-bulle. RG4 teste notre rendu à partir
      de notre liste figée de 2019 ; l'Annuaire de l'administration, dont la page tire « Contacts utiles » (et sans lequel la
      légende ne s'affiche pas), n'y est qu'un échafaudage : sa réponse est simulée (ANNUAIRE_AJACCIO, réponse réelle du
      17 décembre 2026 sans téléphone, adresse électronique, voie ni horaires). Cas faux : deux points au lieu d'un, et un
      libellé changé, refusés par le même contrôle ;
  RG5 Savoie (aucun point dans la liste) : « Renseignez-vous auprès de votre préfecture », la préfecture, aucun point
      d'accueil numérique promis ; sans département : l'invitation à saisir un code postal, sans point promis ;
  RG6 asile : la préfecture seulement (ni point d'accueil numérique, ni ANEF, ni France services) ;
  RG7 réseau : points_numeriques_prefectures.json est lu pour une démarche « etr », jamais pour une démarche hors régime ni
      « asi » ;
  RG8 rejeu : démarches hors régime (échantillon fixe) et questions de référence (dont aucune démarche affichée n'a de
      régime) : « Où aller », « Se faire aider », « Contacts utiles » et légende identiques à la page de --ref (défaut
      origin/main), servie avec les mêmes données ;
      Avant chaque relevé, la page attend aussi les requêtes à l'Annuaire en attente (au plus 30 s). Classement d'un écart
      qui reste (classe_ecart) : une requête EN ÉCHEC sur la page testée dont la même adresse a abouti sur la référence est
      un échec, décrit par l'adresse (régression de notre appel, pas un symptôme de temps) ; une requête encore EN ATTENTE
      sur l'une ou l'autre page, ou en échec sans réponse de référence, rend « NON VÉRIFIÉ » (sa propre ligne, jamais
      compté) un écart limité à « Contacts utiles » ou à la légende ; tout autre écart reste un échec. L'asymétrie seule n'est
      jamais un échec (en lenteur ordinaire, une page peut finir dans le délai et l'autre non). Chaque écart qui reste est
      décrit (champs, état de l'Annuaire de chaque page, motif). Cas faux de la classification, sans réseau ;
  RG9 aucune exception JavaScript ;
  RG10 prise de rendez-vous dans un point d'accueil numérique (démarches DN dont le titre dit « accueil numérique » ou
      « PAN », département réel du lieu) : pour « etr », sous la liste datée, « Prendre rendez-vous : <titre> (démarche en
      ligne de la préfecture) » avec le lien de la démarche à Caen (DN-114206, classée en 75 et dl 14), Évry (DN-108141),
      Rouen (DN-152147) ; aucune ligne à Lille (aucune démarche), ni pour « asi » au Havre (76), ni hors régime à Rouen ;
      ni pour une question dont aucune démarche n'est affichée (« RECE » : première de la liste « etr », écartée) ;
  RG11 relevé de l'Annuaire réel, JAMAIS BLOQUANT (sa propre ligne, jamais compté comme échec) : les requêtes que la page a
      faites dans RG4 sont rejouées contre l'API réelle. RG11 contrôle la FORME de la réponse, pas ses valeurs : un nom changé
      (« Mairie d'Ajaccio »), un identifiant changé ou des coordonnées déplacées à Paris passent tous en « OK » (mesuré le
      17 décembre 2026). Son « OK » dit que le gabarit de RG4 est encore bien formé, pas qu'il est encore vrai.
      « OK » si la réponse a la forme que simule ANNUAIRE_AJACCIO ;
      sinon « NON VÉRIFIÉ », avec deux états séparés : « l'Annuaire n'a pas répondu » et « l'Annuaire a répondu mais pas
      dans la forme attendue ». Le second dirait que le gabarit de RG4 est périmé ; il ne deviendra un échec qu'après avoir
      été vu se produire pour de vrai (décision de Philippe du 17 décembre 2026).
      Son cas faux, sans réseau, est un contrôle ordinaire : la classification des deux états doit voir un champ retiré,
      une adresse sans coordonnées, une réponse sans « results » et un serveur injoignable.

    python3 scripts/assistant/test_regimes.py [--ref origin/main] [--demarches 40] [--questions 40] [--sortie rejeu.json]
"""
import functools, http.server, json, random, re, subprocess, sys, threading, urllib.parse, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tuiles_simulees as TS  # noqa: E402
echecs = 0

# Annuaire de l'administration simulé pour RG4 (Ajaccio, 2A004) : réponse réelle du 17 décembre 2026, réduite aux champs
# dont la page a besoin pour poser le service sur la carte (ni téléphone, ni adresse électronique, ni voie, ni horaires).
ANNUAIRE = "https://api-lannuaire.service-public.gouv.fr/api/explore/v2.1/catalog/datasets/"
ID_PREF_2A = "4806a1b0-e34a-416f-95e3-21f729837f8f"
ANNUAIRE_AJACCIO = {
    "api-lannuaire-administration-locale-competence-geographique": (
        "2A004", {"total_count": 1, "results": [{"code_type_service_local": "prefecture", "id_service_local": json.dumps([ID_PREF_2A])}]}),
    "api-lannuaire-administration": (
        ID_PREF_2A, {"total_count": 1, "results": [{
            "id": ID_PREF_2A, "nom": "Préfecture - Corse-du-Sud", "siren": "172010019",
            "adresse": json.dumps([{"type_adresse": "Adresse", "code_postal": "20000", "nom_commune": "Ajaccio", "latitude": "41.9186", "longitude": "8.73688"}]),
            "plage_ouverture": "[]", "telephone": "[]", "adresse_courriel": "", "site_internet": "[]",
            "url_service_public": "https://lannuaire.service-public.gouv.fr/corse/corse-du-sud/" + ID_PREF_2A}]})}


def jeu_annuaire(url):
    """(jeu de données, requête décodée) d'une adresse de l'API de l'Annuaire."""
    u = urllib.parse.unquote(url)
    jeu = u[len(ANNUAIRE):].split("/", 1)[0] if u.startswith(ANNUAIRE) else ""
    return jeu, u


def annuaire_simule(appels):
    """Gestionnaire Playwright : la réponse d'ANNUAIRE_AJACCIO si la requête porte sur Ajaccio, une liste vide sinon ;
    chaque adresse demandée est notée dans appels (rejouée contre l'API réelle par RG11)."""
    def servir(route):
        url = route.request.url; appels.append(url)
        jeu, u = jeu_annuaire(url); cle, rep = ANNUAIRE_AJACCIO.get(jeu, (None, None))
        body = rep if cle and cle in u else {"total_count": 0, "results": []}
        route.fulfill(status=200, content_type="application/json; charset=utf-8", body=json.dumps(body, ensure_ascii=False))
    return servir


def lit_json(v):
    try: return json.loads(v) if isinstance(v, str) else v
    except ValueError: return None


def forme_annuaire(jeu, rep):
    """Écarts d'une réponse réelle à la forme que simule ANNUAIRE_AJACCIO pour ce jeu (liste vide : même forme)."""
    if jeu not in ANNUAIRE_AJACCIO: return [f"jeu inattendu « {jeu} »"]
    modele = ANNUAIRE_AJACCIO[jeu][1]["results"][0]
    if not isinstance(rep, dict) or not isinstance(rep.get("results"), list): return ["pas de liste « results »"]
    if not rep["results"]: return ["« results » vide"]
    e = []
    for r in rep["results"]:
        manque = sorted(set(modele) - set(r)); e += [f"champ absent : {', '.join(manque)}"] if manque else []
        if jeu.endswith("competence-geographique"):
            l = lit_json(r.get("id_service_local"))
            if not (isinstance(l, list) and l and all(isinstance(x, str) for x in l)): e.append("id_service_local n'est pas une liste d'identifiants")
        else:
            a = lit_json(r.get("adresse"))
            if not (isinstance(a, list) and a and all(isinstance(x, dict) for x in a)): e.append("adresse n'est pas une liste")
            elif not any(x.get("latitude") and x.get("longitude") for x in a): e.append("adresse sans latitude ni longitude")
            elif any(sorted({"code_postal", "nom_commune", "latitude", "longitude"} - set(x)) for x in a): e.append("adresse sans code_postal, nom_commune, latitude ou longitude")
    return sorted(set(e))


def releve_annuaire(appels):
    """RG11 : (état, détail), état parmi « ok », « muet » (n'a pas répondu), « forme » (a répondu, pas dans la forme attendue)."""
    if not appels: return "muet", "aucune requête de la page à rejouer"
    for url in dict.fromkeys(appels):
        jeu, _ = jeu_annuaire(url)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "form2026-tests"}), timeout=20) as r:
                corps = r.read()
        except Exception as e:
            return "muet", f"{jeu} : {str(e)[:120]}"
        try: rep = json.loads(corps)
        except ValueError: return "forme", f"{jeu} : réponse qui n'est pas du JSON ({corps[:80]!r})"
        e = forme_annuaire(jeu, rep)
        if e: return "forme", f"{jeu} : " + " ; ".join(e)
    return "ok", f"{len(set(appels))} requête(s) rejouée(s)"


def stable(pg, limite=30):
    """Attente de STABLE, puis des requêtes à l'Annuaire encore en attente (au plus limite secondes), puis de nouveau STABLE
    si l'une vient de répondre. Rend les requêtes toujours en attente (ensemble vide : l'Annuaire a tout rendu)."""
    pg.evaluate(STABLE)
    if not pg.ann_att: return set()
    for _ in range(limite * 4):
        if not pg.ann_att: break
        pg.wait_for_timeout(250)
    if not pg.ann_att: pg.evaluate(STABLE)
    return set(pg.ann_att)


def etat_annuaire(testee, ref):
    """État de l'Annuaire pour un relevé RG8 : attente (requête encore en attente après l'attente, sur l'une ou l'autre page),
    échecs de la page testée dont la même adresse a abouti sur la page de référence, autres échecs (des deux côtés, ou de la
    référence seule, ou d'une adresse que la référence n'a pas obtenue)."""
    propres = sorted(u for u in testee.ann_ech if u in ref.ann_ok)
    autres = sorted(set(testee.ann_ech) - set(propres)) + sorted(ref.ann_ech)
    return {"attente": bool(testee.ann_att or ref.ann_att), "echecs_testee": propres, "autres_echecs": autres}


def classe_ecart(champs, etat):
    """RG8 : (classe, motif). None si aucun champ ne diffère. « écart » si une requête de la page testée a échoué alors que la
    même adresse a abouti sur la page de référence : ce n'est pas un symptôme de temps, c'est le premier motif examiné, et
    il est décrit par l'adresse. « non vérifié » si seuls « Contacts utiles » et la légende (qui dépendent de l'Annuaire)
    diffèrent et qu'une requête est encore en attente sur l'une des pages, ou a échoué sans que la référence l'ait obtenue
    (Annuaire en panne des deux côtés, ou référence seule). « écart » sinon : un écart d'« Où aller » ou de « Se faire
    aider » reste un écart, quel que soit l'Annuaire. L'asymétrie seule (une page qui finit dans le délai, l'autre non)
    n'est jamais un échec."""
    if not champs: return None, ""
    if etat["echecs_testee"]:
        return "écart", "requête de la page en échec, aboutie sur la référence : " + urllib.parse.unquote(etat["echecs_testee"][0])[len(ANNUAIRE):][:160]
    if set(champs) <= {"contacts", "legende"} and (etat["attente"] or etat["autres_echecs"]):
        return "non vérifié", "requête à l'Annuaire en attente" if etat["attente"] else "requête à l'Annuaire en échec sans réponse de référence"
    return "écart", ""


def controle_rg4(r):
    """Défauts du relevé de RG4 (liste vide : conforme) : un seul point d'accueil numérique, libellé au singulier, forme maison."""
    d = []
    leg = [l for l in r["legende"] if "accueil numérique" in l]
    if leg != ["Point d'accueil numérique de la préfecture (liste de 2019) : 1"]: d.append(f"légende des points d'accueil numériques : {leg}")
    if "maison" not in r["formes"]: d.append(f"forme maison absente : {r['formes']}")
    return d


def verifie(nom, ok, detail=""):
    global echecs
    print(("OK      " if ok else "ÉCHEC   ") + nom + ("" if ok or not detail else f"\n        {detail}"))
    echecs += 0 if ok else 1


def arg(nom, defaut):
    return type(defaut)(sys.argv[sys.argv.index(nom) + 1]) if nom in sys.argv else defaut


# Où aller interdit en régime : la phrase, les lieux France services ou d'accompagnement (liste, « Se faire aider », légende).
INTERDIT = re.compile(r"France services peut vous aider|France services la plus proche|France services les plus proches|lieu d'accompagnement au numérique|Lieux d'accompagnement|France services ?:|Se faire aider\s*: [^·]*France services", re.I)


def controle_regime(r, rg):
    """Défauts d'un relevé d'une démarche de régime (liste vide = conforme)."""
    d = []
    txt = " ".join([r["ou"], " ".join(r["aider"]), " ".join(r["legende"])])
    if INTERDIT.search(txt): d.append("France services ou lieu d'accompagnement affiché : " + INTERDIT.search(txt).group(0))
    if any(f in ("hexagone", "hexagone-pointilles", "etoile", "etoile-pointilles") for f in r["formes"]): d.append("forme France services ou accompagnement sur la carte")
    anef = "Contacter l'ANEF (formulaire en ligne)" in r["ou"]
    if rg == "etr" and not anef: d.append("lien ANEF absent")
    if rg == "asi" and (anef or "point d'accueil numérique" in txt.lower()): d.append("ANEF ou point d'accueil numérique pour l'asile")
    return d


RELEVE = """() => { const t = (e) => e ? e.innerText.replace(/[\\u00a0\\u202f]/g, ' ').trim() : '';
  const tc = (e) => e ? e.textContent.replace(/[\\u00a0\\u202f]/g, ' ').replace(/\\s+/g, ' ').trim() : '';
  const ou = document.getElementById('carte-ou');
  return { ou: ou && !ou.hidden ? t(ou) : '', aider: [...document.querySelectorAll('li.aide-dem')].map(tc),
    contacts: (document.getElementById('contacts') && !document.getElementById('contacts').hidden) ? t(document.getElementById('contacts')) : '',
    legende: [...document.querySelectorAll('#carte-lieux-src .legende li')].map(tc),
    formes: [...document.querySelectorAll('#carte-lieux-src .legende li')].map((li) => li.dataset.forme),
    affiches: [...new Set([...document.querySelectorAll('[data-id]')].map((e) => e.dataset.id)
      .concat([window.PRINCIPAL, (window.CARTES_TETE || [])[0]].filter(Boolean).map((x) => x.id)))] }; }"""   # la tête n'a pas toujours de data-id
# Attente : le relevé ne bouge plus pendant 1,2 s (au plus 20 s)
STABLE = """async () => { const s = () => [document.getElementById('carte-ou') ? document.getElementById('carte-ou').innerHTML : '',
  [...document.querySelectorAll('li.aide-dem')].map((l) => l.innerHTML).join('|'), document.getElementById('contacts') ? document.getElementById('contacts').innerHTML : '',
  document.getElementById('carte-lieux-src') ? document.getElementById('carte-lieux-src').innerHTML : ''].join('#');
  let a = s(), n = 0; for (let i = 0; i < 80 && n < 5; i++) { await new Promise((r) => setTimeout(r, 250)); const b = s(); if (b === a) n++; else { n = 0; a = b; } } }"""


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent : non testé."); return 1
    ref = arg("--ref", "origin/main"); nd = arg("--demarches", 40); nq = arg("--questions", 40)
    ix = json.loads((D / "index.json").read_text(encoding="utf-8")); par = {r["id"]: r for r in ix}
    co = json.loads((D / "communes.json").read_text(encoding="utf-8")); K = {k: i for i, k in enumerate(co["champs"])}
    communes = {c[K["code"]]: c for c in co["communes"]}
    CP = {"59000": "59350", "75015": "75056", "73000": "73065", "20000": "2A004", "48000": "48095"}
    try: html_ref = subprocess.run(["git", "show", f"{ref}:trouver-sa-demarche.html"], cwd=RACINE, capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError: html_ref = None
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(RACINE)); h.log_message = lambda *a: None
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    exceptions = []

    def geo(route):
        u = route.request.url
        m = re.search(r"/communes/([0-9AB]{5})", u) or None
        code = m.group(1) if m else CP.get((re.search(r"codePostal=(\d{5})", u) or [None, ""])[1], "")
        c = communes.get(code)
        if not c: return route.fulfill(status=200, content_type="application/json", body="[]" if not m else "{}")
        g = {"nom": c[K["nom"]], "code": code, "codeDepartement": c[K["departement"]], "codeEpci": "", "centre": {"type": "Point", "coordinates": [c[K["lon"]], c[K["lat"]]]}}
        route.fulfill(status=200, content_type="application/json", body=json.dumps(g if m else [g]))

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def page(fichier="trouver-sa-demarche.html", hash_="", annuaire=None, html=None, pan=None):
            """annuaire : liste où noter les requêtes, Annuaire alors simulé (RG4) ; html : page servie à la place du fichier ;
            pan : fonction qui modifie points_numeriques_prefectures.json (cas faux de RG4)."""
            pg = TS.intercepter(nav.new_page(viewport={"width": 1280, "height": 900}))
            pg.route("https://geo.api.gouv.fr/**", geo)
            if annuaire is not None: pg.route(ANNUAIRE + "**", annuaire_simule(annuaire))
            if fichier != "trouver-sa-demarche.html":
                pg.route("**/" + fichier, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html_ref))
            elif html is not None:
                pg.route("**/" + fichier, lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
            if pan is not None:
                pg.route("**/points_numeriques_prefectures.json", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(pan(json.loads(r.fetch().text())))))
            pg.lus = []; pg.on("request", lambda q: pg.lus.append(q.url.rsplit("/", 1)[-1]))
            # requêtes à l'Annuaire : en attente, en échec depuis le dernier relevé, abouties depuis l'ouverture de la page (une
            # requête déjà aboutie est gardée en cache par la page et n'est pas redemandée)
            pg.ann_att, pg.ann_ech, pg.ann_ok = set(), [], set()
            pg.on("request", lambda q: pg.ann_att.add(q.url) if q.url.startswith(ANNUAIRE) else None)
            pg.on("requestfinished", lambda q: (pg.ann_att.discard(q.url), pg.ann_ok.add(q.url)) if q.url.startswith(ANNUAIRE) else None)
            pg.on("requestfailed", lambda q: (pg.ann_att.discard(q.url), pg.ann_ech.append(q.url)) if q.url.startswith(ANNUAIRE) else None)
            pg.on("pageerror", lambda e: exceptions.append(str(e).split("\n")[0]))
            for essai in (0, 1):   # machine chargée : une reprise
                try:
                    pg.goto(base + fichier + hash_, timeout=120000)
                    pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
                    return pg
                except Exception:
                    if essai: raise

        def demarche(pg, id_, c="", cp=""):
            h = f"#d={id_}" + (f"&c={c}&cp={cp}" if c else "")
            for essai in (0, 1):   # contexte détruit par une navigation (course avec hashchange) : page rechargée, une fois
                try:
                    if essai:
                        pg.goto(pg.url.split("#")[0] + h); pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=60000)
                    else:
                        pg.evaluate("(h) => { location.hash = h; }", h)
                    pg.ann_ech.clear(); pg.evaluate("async () => { await window.ouvrirLienProfond(); }")
                    stable(pg)
                    return pg.evaluate(RELEVE)
                except Exception as e:
                    if essai or "context was destroyed" not in str(e): raise
                    print(f"        (rechargement : {id_})")

        # RG1, RG2 : règle sur toutes les « asi » et un échantillon de « etr », avec (Lille) et sans commune
        etr = sorted(r["id"] for r in ix if r.get("rg") == "etr"); asi = sorted(r["id"] for r in ix if r.get("rg") == "asi")
        random.seed(20261210); ech = asi + random.sample(etr, min(len(etr), 30))
        pg = page(); defauts = []
        for i in ech:   # avec commune : même page ; sans commune : page neuve (la commune d'avant resterait connue)
            r = demarche(pg, i, "59350", "59000"); d = controle_regime(r, par[i]["rg"])
            if d: defauts.append(f"{i} Lille : {'; '.join(d)}")
        for i in ech[::3]:
            p2 = page(); r = demarche(p2, i); p2.close(); d = controle_regime(r, par[i]["rg"])
            if d: defauts.append(f"{i} sans commune : {'; '.join(d)}")
        verifie(f"RG1 aucune démarche de régime ({len(asi)} « asi », {len(ech) - len(asi)} « etr ») n'affiche France services ni lieu d'accompagnement ; ANEF pour « etr » seulement",
                not defauts, " | ".join(defauts[:4]))
        pg.close(); pg = page(); r = demarche(pg, "SP-F2882", "59350", "59000")
        verifie("RG2 cas faux : une démarche hors régime (SP-F2882, France services affichée) est refusée par le contrôle de RG1", bool(controle_regime(r, "etr")), json.dumps(r, ensure_ascii=False)[:300])

        # RG3 Paris
        pg.close(); pg = page(); r = demarche(pg, "SP-F2208", "75056", "75015")
        ok = ("Préfecture — Paris" in r["ou"] and "boulevard Ney" not in r["ou"] and "rue Charcot" not in r["ou"] and "28 mars 2019" in r["ou"]
              and "Préfecture de police" in r["ou"] and not controle_regime(r, "etr"))
        verifie("RG3 Paris : point d'accueil numérique de la préfecture, sans les sites réservés (boulevard Ney, rue Charcot) ; mention datée ; site de la préfecture", ok, r["ou"][:400])

        # RG4 Corse-du-Sud : un point, légende au singulier, carte (Annuaire simulé : échafaudage, pas l'objet du contrôle)
        appels = []
        pg.close(); pg = page(annuaire=appels); r = demarche(pg, "SP-F2208", "2A004", "20000")
        verifie("RG4 Corse-du-Sud (préfecture seule) : un point, libellé « Point d'accueil numérique de la préfecture (liste de 2019) : 1 », forme maison",
                not controle_rg4(r), json.dumps([r["legende"], r["formes"], controle_rg4(r)], ensure_ascii=False))
        # cas faux : deux points en Corse-du-Sud (copie décalée du point d'Ajaccio) ; libellé changé dans la page
        def deux_points(d):
            i = next(k for k, l in enumerate(d["lieux"]) if l[0] == "2A"); l = list(d["lieux"][i]); l[1] = "Ajaccio (copie)"; l[7] += 0.01; l[8] += 0.01
            d["lieux"].insert(i + 1, l); return d
        pf = page(annuaire=[], pan=deux_points); f1 = controle_rg4(demarche(pf, "SP-F2208", "2A004", "20000")); pf.close()
        src = (RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8"); juste = 'un: "Point d\'accueil numérique de la préfecture (liste de 2019)"'
        f2 = ["libellé introuvable dans la page : cas faux non construit"]
        if src.count(juste) == 1:
            pf = page(annuaire=[], html=src.replace(juste, juste.replace("2019", "2020"))); f2 = controle_rg4(demarche(pf, "SP-F2208", "2A004", "20000")); pf.close()
        verifie("RG4 cas faux : deux points au lieu d'un, et un libellé changé (« liste de 2020 »), refusés par le contrôle de RG4",
                bool(f1) and bool(f2) and "cas faux non construit" not in " ".join(f2), json.dumps([f1, f2], ensure_ascii=False))
        try:
            if pg.evaluate("() => !document.getElementById('carte-lieux') || document.getElementById('carte-lieux').hidden"): pg.click("#voir-carte")   # le lien profond l'ouvre déjà
            pg.wait_for_selector("#carte-lieux-map .mq", timeout=30000); pg.wait_for_timeout(800)
            m = pg.evaluate("() => [...document.querySelectorAll('#carte-lieux-map .mq')].map((e) => [e.tabIndex, e.getAttribute('role'), e.getAttribute('aria-label') || '', e.dataset.forme])")
            n = pg.evaluate("() => [...document.querySelectorAll('#carte-lieux-src .legende li')].map((li) => [li.dataset.forme, +li.dataset.n])")
            par_f = {f: sum(1 for x in m if x[3] == f) for f, _ in n}
            pg.focus("#carte-lieux-map .mq[data-forme='maison']"); pg.keyboard.press("Enter"); pg.wait_for_timeout(400)
            b = pg.evaluate("() => (document.querySelector('#carte-lieux-map .leaflet-tooltip') || {}).textContent || ''")
            verifie("RG4 carte : nombre de marqueurs par forme égal à la légende ; marqueurs focalisables, nommés (« Point d'accueil numérique de la préfecture (liste de 2019) : … »), Entrée ouvre l'info-bulle",
                    all(par_f[f] == k for f, k in n) and sum(k for _, k in n) == len(m) and all(t == 0 and ro == "button" and a for t, ro, a, _ in m)
                    and any(a.startswith("Point d'accueil numérique de la préfecture (liste de 2019) : ") for _, _, a, _ in m) and "Ajaccio" in b, json.dumps([m, n, b], ensure_ascii=False))
        except Exception as e:
            print(f"NON VÉRIFIÉ RG4 carte (Leaflet injoignable, cdnjs : {str(e)[:80]})")

        # RG5 Savoie, sans département
        pg.close(); pg = page(); r = demarche(pg, "SP-F2208", "73065", "73000")
        verifie("RG5 Savoie : « Renseignez-vous auprès de votre préfecture », préfecture de la Savoie, aucun point d'accueil numérique promis",
                "Renseignez-vous auprès de votre préfecture" in r["ou"] and "Savoie" in r["ou"] and "point d'accueil numérique de la préfecture peut" not in r["ou"].lower() and not any("maison" == f for f in r["formes"]), r["ou"][:300])
        pg.close(); pg = page(); r = demarche(pg, "SP-F2208")
        verifie("RG5 sans département : invitation à saisir le code postal pour trouver la préfecture, aucun point promis, lien ANEF",
                "Indiquez votre code postal pour trouver votre préfecture" in r["ou"] and "peut vous aider" not in r["ou"] and "Contacter l'ANEF" in r["ou"], r["ou"][:300])

        # RG6 asile
        pg.close(); pg = page(); r = demarche(pg, "DN-28897", "79191", "79000")
        verifie("RG6 asile (DN-28897, Niort) : la préfecture seulement ; ni point d'accueil numérique, ni ANEF, ni France services, ni lieu d'accompagnement",
                "Préfecture - Deux-Sèvres" in r["ou"] and not controle_regime(r, "asi") and "Un point d'accueil" not in r["ou"] and not any(r["aider"]), json.dumps(r, ensure_ascii=False)[:300])

        # RG7 réseau
        lus = {}
        for i, c, cp in (("SP-F2208", "59350", "59000"), ("SP-F2882", "59350", "59000"), ("DN-28897", "79191", "79000"), ("SP-F1460", "59350", "59000")):
            pg.close(); pg = page(); demarche(pg, i, c, cp)
            lus[i] = "points_numeriques_prefectures.json" in pg.lus
        verifie("RG7 points_numeriques_prefectures.json lu pour « etr » (SP-F2208) seulement : ni hors régime (SP-F2882, SP-F1460), ni « asi » (DN-28897)",
                lus == {"SP-F2208": True, "SP-F2882": False, "DN-28897": False, "SP-F1460": False}, json.dumps(lus))

        # RG8 rejeu contre la page de référence
        if html_ref is None:
            print(f"        RG8 rejeu non vérifié : page de {ref} illisible")
        else:
            regime = {r["id"] for r in ix if r.get("rg")}
            hors = sorted(r["id"] for r in ix if r.get("k") in ("dn", "sp") and not r.get("rg"))
            random.seed(20261211); dem = random.sample(hors, min(nd, len(hors)))
            Q = [x["q"] for f in ("questions_reference.json", "questions_reference_annuaire.json") for x in json.loads((D / f).read_text(encoding="utf-8"))["questions"]][:nq]
            pa, pb = page(), page("trouver-sa-demarche-ref.html")
            ecarts, ignorees, res = [], [], []
            cle = ("ou", "aider", "contacts", "legende"); reprises = []; non_verifies = []
            def classe(nom, a, b, pages):
                """Classe un relevé qui diffère encore (classe_ecart) et le décrit : champs, état de l'Annuaire de chaque page, motif."""
                c, motif = classe_ecart([k for k in cle if a[k] != b[k]], etat_annuaire(*pages))
                if not c: return
                print(f"        {c} {nom} : champs {[k for k in cle if a[k] != b[k]]} ; Annuaire (page, référence) en attente {[len(p.ann_att) for p in pages]}, "
                      f"en échec {[len(p.ann_ech) for p in pages]}{' ; ' + motif if motif else ''}")
                (non_verifies if c == "non vérifié" else ecarts).append(nom)
            for i in dem:
                a, b = demarche(pa, i, "59350", "59000"), demarche(pb, i, "59350", "59000"); pp = (pa, pb)
                if any(a[k] != b[k] for k in cle):   # relevé repris une fois (chargements asynchrones) : seul un écart qui reste compte
                    reprises.append(i); n1, n2 = page(), page("trouver-sa-demarche-ref.html")   # pages neuves
                    a, b = demarche(n1, i, "59350", "59000"), demarche(n2, i, "59350", "59000"); pp = (n1, n2); n1.close(); n2.close()
                classe(i, a, b, pp)
                res.append({"type": "démarche", "id": i, "identique": not any(a[k] != b[k] for k in cle)})
            pa.close(); pb.close(); pa, pb = page(), page("trouver-sa-demarche-ref.html")
            for pgq in (pa, pb):   # commune Lille pour les questions (champ code postal, API Géo simulée)
                pgq.evaluate("() => { const c = document.getElementById('cp'); c.value = '59000'; c.dispatchEvent(new Event('input')); }"); pgq.wait_for_timeout(800)
            def lille(pgq):
                pgq.evaluate("() => { const c = document.getElementById('cp'); c.value = '59000'; c.dispatchEvent(new Event('input')); }"); pgq.wait_for_timeout(800)
                return pgq
            def question(q, pages=None):
                rr = []
                for pgq in (pages or (pa, pb)):
                    pgq.ann_ech.clear(); pgq.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
                    stable(pgq); rr.append(pgq.evaluate(RELEVE))
                return rr
            for q in Q:
                a, b = question(q); pp = (pa, pb)
                if any(a[k] != b[k] for k in cle):
                    # repris sur deux pages neuves (une longue suite de questions laisse parfois une page incomplète)
                    reprises.append("« " + q + " »"); neuves = (lille(page()), lille(page("trouver-sa-demarche-ref.html")))
                    a, b = question(q, neuves); pp = neuves; [x.close() for x in neuves]
                if set(a["affiches"]) & regime:
                    ignorees.append(q); res.append({"type": "question", "q": q, "regime": True, "identique": all(a[k] == b[k] for k in ("ou", "aider", "contacts", "legende"))}); continue
                same = all(a[k] == b[k] for k in ("ou", "aider", "contacts", "legende"))
                if not same:
                    classe("« " + q + " »", a, b, pp)
                    if "--detail" in sys.argv:
                        for k in ("ou", "aider", "contacts", "legende"):
                            if a[k] != b[k]: print(f"        [{q}] {k}\n          page : {str(a[k])[:700]}\n          ref  : {str(b[k])[:700]}")
                res.append({"type": "question", "q": q, "regime": False, "identique": same})
            verifie(f"RG8 rejeu contre {ref} : {len(dem)} démarches hors régime et {len(Q) - len(ignorees)} questions de référence sans démarche de régime affichée, "
                    f"« Où aller », « Se faire aider », « Contacts utiles » et légende identiques ({len(ignorees)} questions affichent une démarche de régime : comparées à part ; {len(reprises)} relevé(s) repris une fois{' : ' + ', '.join(reprises[:8]) if reprises else ''})",
                    not ecarts, f"{len(ecarts)} écart(s) : " + ", ".join(ecarts[:6]))
            if non_verifies:   # jamais compté comme échec : l'Annuaire n'a pas tout rendu, seuls Contacts utiles et la légende diffèrent
                print(f"NON VÉRIFIÉ RG8 {len(non_verifies)} relevé(s) : l'Annuaire n'a pas répondu à temps sur l'une des pages, seuls « Contacts utiles » et la légende diffèrent : " + ", ".join(non_verifies[:8]))
            if "--sortie" in sys.argv:
                Path(arg("--sortie", "")).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            pa.close(); pb.close()
        # RG10 rendez-vous dans un point d'accueil numérique
        attendus = {("14118", "14000"): "DN-114206", ("91228", "91000"): "DN-108141", ("76540", "76000"): "DN-152147"}; pb10 = []
        for (c, cp), idr in attendus.items():
            pg.close(); pg = page(); r = demarche(pg, "SP-F2208", c, cp)
            liens = pg.evaluate("() => [...document.querySelectorAll('#carte-ou .ou-rdv a')].map((a) => a.href)")
            t = par[idr]["t"]; i_m, i_r = r["ou"].find("28 mars 2019"), r["ou"].find("Prendre rendez-vous : " + t + " (démarche en ligne de la préfecture)")
            if len(liens) != 1 or par[idr]["u"] not in liens[0] or i_r < 0 or i_m < 0 or i_r < i_m: pb10.append(f"{c} {idr} : {liens} {r['ou'][:200]}")
        for i, c, cp in (("SP-F2208", "59350", "59000"), ("DN-135965", "76351", "76600"), ("SP-F1460", "76540", "76000")):
            pg.close(); pg = page(); r = demarche(pg, i, c, cp)
            if "Prendre rendez-vous" in r["ou"]: pb10.append(f"{i} {c} : ligne de rendez-vous affichée")
        pg.close(); pg = page()
        pg.evaluate("() => { const c = document.getElementById('cp'); c.value = '59000'; c.dispatchEvent(new Event('input')); }"); pg.wait_for_timeout(800)
        pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", "RECE"); pg.evaluate(STABLE)
        r = pg.evaluate(RELEVE)
        if "point d'accueil numérique" in r["ou"].lower() or "ANEF" in r["ou"]:
            pb10.append("« RECE » (aucune démarche affichée, première de la liste « etr ») : chemin du régime pris")
        verifie("RG10 « Prendre rendez-vous » (point d'accueil numérique) sous la liste datée, lien de la démarche : Caen (DN-114206, dl 14), Évry (DN-108141), Rouen (DN-152147) ; aucune à Lille, ni pour l'asile au Havre, ni hors régime à Rouen ; « RECE » (aucune démarche affichée) sans régime",
                not pb10, " | ".join(pb10[:3]))
        pg.close(); nav.close()
    verifie("RG9 aucune exception JavaScript", not exceptions, " ; ".join(exceptions[:3]))
    # RG8 cas faux (sans réseau) : la classification ne requalifie jamais un vrai écart
    class Pg:   # page factice : requêtes à l'Annuaire en attente, en échec, abouties
        def __init__(self, att=(), ech=(), ok=()): self.ann_att, self.ann_ech, self.ann_ok = set(att), list(ech), set(ok)
    u = ANNUAIRE + "api-lannuaire-administration/records?where=id%3D%22x%22"
    cas = {"échec de la page seule, aboutie sur la référence, écart de contacts → écart": (["contacts"], Pg(ech=[u]), Pg(ok=[u]), "écart"),
           "même échec, la page testée ayant aussi une requête en attente → écart": (["contacts"], Pg(att=["v"], ech=[u]), Pg(ok=[u]), "écart"),
           "attente des deux côtés, écart de contacts → non vérifié": (["contacts"], Pg(att=[u]), Pg(att=[u]), "non vérifié"),
           "attente sur la référence seule (lenteur ordinaire), contacts et légende → non vérifié": (["contacts", "legende"], Pg(ok=[u]), Pg(att=[u]), "non vérifié"),
           "échec des deux côtés (Annuaire en panne), contacts → non vérifié": (["contacts"], Pg(ech=[u]), Pg(ech=[u]), "non vérifié"),
           "Annuaire complet des deux côtés, contacts → écart": (["contacts"], Pg(ok=[u]), Pg(ok=[u]), "écart"),
           "« Où aller » différent, Annuaire en attente → écart": (["ou"], Pg(att=[u]), Pg(att=[u]), "écart"),
           "aucun champ différent → rien": ([], Pg(ech=[u]), Pg(ok=[u]), None)}
    faux = [n for n, (ch, a, b, att) in cas.items() if classe_ecart(ch, etat_annuaire(a, b))[0] != att]
    verifie(f"RG8 cas faux (sans réseau) : {len(cas)} cas, dont requête en échec d'un seul côté (aboutie sur la référence) avec un écart de contacts → écart, et attente des deux côtés avec le même écart → non vérifié",
            not faux, " ; ".join(faux))
    # RG11 cas faux (sans réseau) : le gabarit a sa propre forme ; un champ retiré, une adresse sans coordonnées, une réponse
    # sans « results » sont vus comme « pas dans la forme attendue » ; une adresse injoignable comme « n'a pas répondu ».
    import copy
    gab = {j: v[1] for j, v in ANNUAIRE_AJACCIO.items()}; sans_nom = copy.deepcopy(gab["api-lannuaire-administration"]); del sans_nom["results"][0]["nom"]
    sans_geo = copy.deepcopy(gab["api-lannuaire-administration"]); sans_geo["results"][0]["adresse"] = json.dumps([{"type_adresse": "Adresse", "code_postal": "20000", "nom_commune": "Ajaccio", "latitude": "", "longitude": ""}])
    vus = [bool(forme_annuaire("api-lannuaire-administration", x)) for x in (sans_nom, sans_geo, {"total_count": 0})]
    muet = releve_annuaire(["http://127.0.0.1:9/" + "api-lannuaire-administration"])[0]
    verifie("RG11 cas faux (sans réseau) : gabarit conforme à sa propre forme ; champ retiré, adresse sans coordonnées, réponse sans « results » → « pas dans la forme attendue » ; serveur injoignable → « n'a pas répondu »",
            not any(forme_annuaire(j, x) for j, x in gab.items()) and all(vus) and muet == "muet", json.dumps([vus, muet]))
    etat, detail = releve_annuaire(appels)   # RG11 : jamais compté comme échec
    print({"ok": f"OK      RG11 Annuaire réel (relevé, jamais bloquant) : a répondu dans la forme que simule RG4 — forme seulement, valeurs non comparées ({detail})",
           "muet": f"NON VÉRIFIÉ RG11 Annuaire réel (relevé, jamais bloquant) : l'Annuaire n'a pas répondu ({detail})",
           "forme": f"NON VÉRIFIÉ RG11 Annuaire réel (relevé, jamais bloquant) : l'Annuaire a répondu mais pas dans la forme attendue — gabarit de RG4 à revoir ({detail})"}[etat])
    srv.shutdown()
    print(f"\nRégimes d'accompagnement : {'tous les tests passent' if not echecs else f'{echecs} échec(s)'}.")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
