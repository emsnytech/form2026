#!/usr/bin/env python3
"""Ce qui part du navigateur pendant une recherche simple, dans Chromium (consigne du 25 décembre 2026, PR D2).

    python3 scripts/assistant/test_requetes.py

API Géo, Annuaire de l'administration et tuiles simulés ; Leaflet reste en ligne (sans lui, la carte est dite NON VÉRIFIÉ).
- R1 aucune requête (adresse, corps, référent) ne contient le texte de la question, ni un de ses mots hors du site : sans
  commune, avec commune, avec code postal, question suivante ; les services simulés ont bien été appelés ;
- R2 services appelés : API Géo (code postal) et Annuaire (code de commune et type de guichet), aucun autre avant une carte ;
- R3 carte ouverte : IGN, OpenStreetMap quand l'IGN ne répond pas, Leaflet (cdnjs) ; jamais la question ;
- R4 cas faux : une page qui envoie la question dans une adresse, dans un corps, ou un seul de ses mots, est vue ;
- R5 textes : phrase sous le champ, dans la recherche simple seulement ; « Comment ça marche » sans les affirmations
  retirées ; à 390 px, aucun débord.
"""
import functools, http.server, json, re, sys, threading, unicodedata
from pathlib import Path
from urllib.parse import unquote, unquote_plus, urlsplit

RACINE = Path(__file__).resolve().parents[2]
PHRASE = ("Cette recherche fonctionne sans IA. Votre question reste dans votre navigateur. Pour trouver les guichets, votre commune "
          "et le type de guichet (mairie, préfecture…) sont envoyés à des services de l'État.")
RETIREES = ("Rien d'autre n'est envoyé", "seul le code de la commune", "le seul code de la commune", "Seuls le code postal")
Q, SUITE = "porter plainte contre mon voisin bruyant", "refaire mon passeport perdu"
GEO, ANNUAIRE, IGN, OSM, CDN = "geo.api.gouv.fr", "api-lannuaire.service-public.gouv.fr", "data.geopf.fr", "tile.openstreetmap.org", "cdnjs.cloudflare.com"
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def norm(s):
    s = unicodedata.normalize("NFD", unquote_plus(unquote(str(s))).lower()).encode("ascii", "ignore").decode()
    return " " + re.sub(r"[^a-z0-9]+", " ", s).strip() + " "


def fuites(requetes, questions, base):
    """Requêtes qui portent une question entière, ou, hors du site, un de ses mots (plus de 3 lettres, commune exceptée)."""
    mots, out = {w for q in questions for w in norm(q).split() if len(w) > 3} - {"reze", "habite"}, []
    for u, corps, referent in requetes:
        t = norm(u) + norm(corps) + norm(referent)
        if any(norm(q) in t for q in questions) or (not u.startswith(base) and any(f" {w} " in t for w in mots)): out.append(unquote(u)[:160])
    return out


def main():
    from playwright.sync_api import sync_playwright

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass

    class Srv(http.server.ThreadingHTTPServer):
        request_queue_size, daemon_threads = 128, True
        def handle_error(self, *a): pass
    srv = Srv(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    hotes = lambda L: {urlsplit(u).netloc for u, *_ in L if not u.startswith(base)}

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def ouvrir(init=None, w=1280, ign=True, chemin="trouver-sa-demarche.html"):
            pg = nav.new_context(viewport={"width": w, "height": 900}).new_page(); L = []
            pg.on("request", lambda r: L.append((r.url, r.post_data or "", r.headers.get("referer", ""))))
            if init: pg.add_init_script(init)
            def route(r):
                u = r.request.url; h = urlsplit(u).netloc; ouvert = {"Access-Control-Allow-Origin": "*"}
                if u.startswith(base) or h == CDN: return r.continue_()
                if h == GEO: d = [{"nom": "Rezé", "code": "44143", "codeDepartement": "44", "codeEpci": "244400404", "centre": {"type": "Point", "coordinates": [-1.55, 47.18]}}]
                elif h == ANNUAIRE and "competence" in u:
                    types = re.findall(r'"([a-z_]+)"', unquote(u).split(" IN ")[-1])
                    d = {"results": [{"code_type_service_local": t, "id_service_local": json.dumps([f"id-{t}"])} for t in types]}
                elif h == ANNUAIRE:
                    d = {"results": [{"id": i, "nom": "Guichet simulé", "adresse": json.dumps([{"type_adresse": "Adresse", "numero_voie": "1 rue Simulée", "code_postal": "44400",
                         "nom_commune": "Rezé", "longitude": "-1.55", "latitude": "47.18"}])} for i in re.findall(r'id="([^"]+)"', unquote(u))]}
                elif h == IGN and not ign: return r.abort()
                else: return r.fulfill(status=200, headers=ouvert, content_type="image/svg+xml", body='<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>')
                return r.fulfill(status=200, headers=ouvert, content_type="application/json", body=json.dumps(d))
            pg.route("**/*", route); pg.goto(base + chemin, timeout=60000)
            if chemin == "trouver-sa-demarche.html": pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=60000)
            return pg, L

        def chercher(pg, q):
            if not pg.is_visible("#q"): pg.click("#lien-nouvelle")
            pg.fill("#q", q); pg.click("#chercher"); pg.wait_for_selector("#vue-reponse", state="visible"); pg.wait_for_timeout(1500)

        def cp(pg):
            pg.evaluate("() => { document.getElementById('filtres').open = true; }"); pg.fill("#cp", "44400"); pg.wait_for_timeout(600)

        # R1, R2
        pg, L = ouvrir(); chercher(pg, Q); f = fuites(L, [Q], base)
        verifie("R1 sans commune : aucune requête ne contient le texte de la question", not f, " ; ".join(f[:3])); pg.context.close()
        qc = Q + ", j'habite à Rezé"; pg, L = ouvrir(); chercher(pg, qc); f = fuites(L, [Q, qc], base)
        verifie("R1 avec commune : aucune ; l'Annuaire a bien été appelé", not f and ANNUAIRE in hotes(L), f"{f[:3]} {hotes(L)}"); pg.context.close()
        pg, L = ouvrir(); cp(pg); chercher(pg, Q); f = fuites(L, [Q], base)
        verifie("R1 avec code postal : aucune ; API Géo et Annuaire ont bien été appelés", not f and {GEO, ANNUAIRE} <= hotes(L), f"{f[:3]} {hotes(L)}")
        chercher(pg, SUITE); f = fuites(L, [Q, SUITE], base)
        verifie("R1 question suivante : aucune", not f, " ; ".join(f[:3]))
        geo = [unquote(u) for u, *_ in L if urlsplit(u).netloc == GEO]; an = [unquote(u) for u, *_ in L if "competence" in u]
        verifie("R2 avant une carte : API Géo (code postal) et Annuaire (code de commune, type de guichet), aucun autre service",
                hotes(L) == {GEO, ANNUAIRE} and all("codePostal=44400" in u for u in geo) and bool(an) and all('code_insee_commune="44143"' in u and "code_type_service_local" in u for u in an),
                f"{hotes(L)} {geo[:1]} {an[:1]}")
        pg.context.close()

        # R3
        for ign in (True, False):
            pg, L = ouvrir(ign=ign); cp(pg); chercher(pg, Q); avant = len(L); nom = "R3 carte" + ("" if ign else ", IGN en panne")
            attendu = {CDN, IGN} | (set() if ign else {OSM}); pg.wait_for_selector("#voir-carte", state="visible", timeout=15000)
            pg.click("#voir-carte"); pg.wait_for_timeout(3500); f = fuites(L, [Q], base)
            if pg.evaluate("() => !window.L"): print(f"NON VÉRIFIÉ {nom} (Leaflet injoignable, cdnjs)")
            else: verifie(f"{nom} : {', '.join(sorted(attendu))} seulement, jamais la question", not f and hotes(L[avant:]) == attendu, f"{f[:3]} {hotes(L[avant:])}")
            pg.context.close()

        # R4
        for nom, envoi in (("la question dans une adresse", "fetch('https://exemple.invalid/?q=' + encodeURIComponent(q))"),
                           ("la question dans un corps", "fetch('https://exemple.invalid/', {method: 'POST', body: q})"),
                           ("un seul mot de la question", "fetch('https://exemple.invalid/?m=' + q.split(' ')[1])")):
            pg, L = ouvrir(init="addEventListener('submit', () => { const q = document.getElementById('q').value; " + envoi + ".catch(() => {}); }, true);")
            chercher(pg, Q); verifie(f"R4 cas faux : {nom}, envoi vu", bool(fuites(L, [Q], base))); pg.context.close()

        # R5
        lire = "() => { const e = document.getElementById('q-simple'); return [e.offsetHeight > 0, e.textContent, document.getElementById('q').getAttribute('aria-describedby').includes('q-simple')]; }"
        pg, _ = ouvrir(w=390); r = pg.evaluate(lire); deb = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")
        verifie("R5 recherche simple : la phrase validée est affichée sous le champ, sans débord à 390 px", r == [True, PHRASE, True] and deb <= 0, f"{r} {deb}"); pg.context.close()
        pg, _ = ouvrir(init="window.claude = {use: async () => async () => ({content: '{}'})};"); r = pg.evaluate(lire)
        verifie("R5 version avec assistant : la phrase n'est pas affichée", not r[0] and not r[2], str(r)); pg.context.close()
        pg, _ = ouvrir(w=390, chemin="trouver-sa-demarche-comment.html"); t = pg.evaluate("() => document.body.textContent").replace("\u00a0", " ")
        deb = pg.evaluate("() => document.documentElement.scrollWidth - innerWidth"); restes = [x for x in RETIREES if x in t]
        verifie("R5 « Comment ça marche » : affirmations retirées absentes, « jamais envoyé » gardé", not restes and "le texte de votre question n'est jamais envoyé" in t, str(restes))
        verifie("R5 « Comment ça marche » : aucun débord à 390 px", deb <= 0, f"{deb} px"); pg.context.close()
        nav.close()
    print("Requêtes de la recherche simple : tous les tests passent." if not echecs else f"{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
