#!/usr/bin/env python3
"""Navigation de l'explorateur (consigne de navigation, PR B, 27 décembre 2026), dans Chromium (Playwright).

    python3 scripts/test_navigation_explorateur.py

- NV1 chaque adresse de VALID_TABS (hors « accueil », la méthodologie) est rangée dans un volet et un seul ; un volet ouvre sa
  première vue ; cas faux : une vue retirée des volets est vue ;
- NV2 chaque adresse, écrite à la main, ouvre sa vue et son volet, avec un contenu propre à chacune ; cas faux dans le
  navigateur : la vue retirée des volets n'a plus rien de marqué ;
- NV3 ouverture directe : sans adresse et adresse inconnue → #stats ; une adresse connue → sa vue ; #organismes → sa page ;
- NV4 « Précédent » et « Suivant » du navigateur, défilement retrouvé ;
- NV5 vues de détail (démarche, CERFA, registre) : volet et vue d'origine marqués, « Précédent » et le bouton de retour y ramènent ;
- NV6 « Outils liés » : les bons liens sous les bonnes vues, aucun ailleurs ;
- NV7 à 1280 et 390 px : pas de défilement horizontal, cibles de 44 px au moins, <nav> nommés, ouverture au clavier ;
- NV8 la place de « Où en est une démarche ? » existe en tête du volet « Démarches et formulaires », vide et masquée.
"""
import functools, http.server, re, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
CADRER, COMPARER = "cadrage-dematerialisation.html", "comparer-cadre-fonctionnel.html"
OUTILS = {**{v: [CADRER, COMPARER] for v in ("demarches", "dila", "essentielles", "cerfa")}, "donnees": [CADRER], "pj": [CADRER]}
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def volets(html):
    """Volet → ses vues, lus dans les <nav class="vues"> ; et volet → adresse ouverte par le volet."""
    vues = {m[1]: re.findall(r'href="#(\w+)" data-vue="\1"', m[2]) for m in re.finditer(r'<nav class="vues" data-volet="(\w+)".*?>(.*?)</nav>', html, re.S)}
    return vues, dict((v, a) for a, v in re.findall(r'href="#(\w+)" data-vue="\1" data-volet="(\w+)"', html))


def ecarts(html):
    valides = set(re.findall(r"'([^']+)'", re.search(r"VALID_TABS\s*=\s*\[([^\]]*)\]", html)[1])) - {"accueil"}
    vues, tetes = volets(html); rangees = [v for l in vues.values() for v in l]
    e = [f"{v} : dans aucun volet" for v in sorted(valides - set(rangees))] + [f"{v} : pas dans VALID_TABS" for v in sorted(set(rangees) - valides)]
    e += [f"{v} : rangée deux fois" for v in sorted(set(rangees)) if rangees.count(v) > 1]
    return e + [f"volet {k} : ouvre {tetes.get(k)}, première vue {l[0]}" for k, l in vues.items() if tetes.get(k) != l[0]]


ETAT = """() => ({adresse: location.hash, volet: [...document.querySelectorAll('.volets [aria-current]')].map(a => a.dataset.volet),
  vue: [...document.querySelectorAll('.vues [aria-current]')].map(a => a.dataset.vue), ouverts: [...document.querySelectorAll('.vues')].filter(n => n.offsetParent).map(n => n.dataset.volet),
  outils: [...document.querySelectorAll('#outils-lies a')].filter(a => a.offsetParent).map(a => a.getAttribute('href')),
  contenu: document.getElementById('content').textContent.replace(/\\s+/g, ' ').trim().slice(0, 300)})"""


def main():
    from playwright.sync_api import sync_playwright
    html = (RACINE / "explorer.html").read_text(encoding="utf-8")
    vues, _ = volets(html); volet_de = {v: k for k, l in vues.items() for v in l}
    faux = html.replace('    <li><a href="#rida" data-vue="rida">Couverture RIDA</a></li>\n', "", 1)
    verifie(f"NV1 {len(volet_de)} vues rangées dans {len(vues)} volets, chacune une fois ; chaque volet ouvre sa première vue", not ecarts(html) and len(vues) == 4, str(ecarts(html)))
    verifie("NV1 cas faux : « rida » retirée des volets est vue", faux != html and ecarts(faux) == ["rida : dans aucun volet"], str(ecarts(faux)))

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
    class Serveur(http.server.ThreadingHTTPServer):
        def handle_error(self, *x): pass   # chargements interrompus par la redirection de #organismes
    srv = Serveur(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/explorer.html"
    with sync_playwright() as p:
        b = p.chromium.launch(); err = []

        def ouvrir(ancre="", largeur=1280, corps=None):
            pg = b.new_page(viewport={"width": largeur, "height": 900}); pg.on("pageerror", lambda e: err.append(str(e)[:200]))
            if corps is not None: pg.route("**/explorer.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps))
            pg.goto(url + ancre, wait_until="load", timeout=180000)
            pg.wait_for_function("() => history.state && history.state.vue", timeout=120000)
            return pg

        def aller(pg, ancre):
            pg.evaluate("(a) => { location.hash = a; }", ancre); pg.wait_for_timeout(250); return pg.evaluate(ETAT)
        bon = lambda e, v: e["adresse"] == "#" + v and e["vue"] == [v] and e["volet"] == [volet_de[v]] == e["ouverts"]

        # NV2, NV6
        pg = ouvrir("#accueil"); etats = {v: aller(pg, v) for v in volet_de}
        mauvais = {v: {k: e[k] for k in ("adresse", "volet", "vue", "ouverts")} for v, e in etats.items() if not bon(e, v)}
        contenus = {e["contenu"] for e in etats.values()}
        verifie(f"NV2 {len(etats)} adresses écrites à la main : chacune ouvre sa vue et son volet, avec son propre contenu", not mauvais and len(contenus) == len(etats) and all(len(c) > 40 for c in contenus), str(mauvais)[:400])
        mal = {v: e["outils"] for v, e in etats.items() if e["outils"] != OUTILS.get(v, [])}
        verifie("NV6 « Outils liés » : les bons liens sous les bonnes vues, aucun ailleurs", not mal, str(mal))
        acc = aller(pg, "accueil")
        verifie("NV2 #accueil : aucun volet ouvert, « Méthodologie et sources » marqué", not acc["vue"] and not acc["volet"] and not acc["ouverts"]
                and pg.get_attribute(".entete a", "aria-current") == "page", str(acc)[:200])
        inconnue = aller(pg, "nexistepas")
        verifie("NV3 adresse inconnue écrite à la main : #stats", bon(inconnue, "stats"), str(inconnue)[:200])

        # NV4
        aller(pg, "demarches"); pg.wait_for_selector("#dem-tbody tr"); pg.evaluate("window.scrollTo(0, 700)"); y = pg.evaluate("scrollY")
        pg.evaluate("document.querySelector('.vues a[data-vue=\"cerfa\"]').click()"); pg.wait_for_timeout(200); haut = pg.evaluate("scrollY"); c1 = pg.evaluate(ETAT)
        pg.click('.volets a[data-volet="conformite"]'); pg.wait_for_timeout(200); c2 = pg.evaluate(ETAT)
        pg.go_back(); pg.wait_for_timeout(300); c3 = pg.evaluate(ETAT); pg.go_back(); pg.wait_for_timeout(300); c4, y4 = pg.evaluate(ETAT), pg.evaluate("scrollY")
        pg.go_forward(); pg.wait_for_timeout(300); c5 = pg.evaluate(ETAT)
        verifie("NV4 « Précédent » deux fois, puis « Suivant » : les vues quittées, dans l'ordre", bon(c1, "cerfa") and bon(c2, "registre") and bon(c3, "cerfa") and bon(c4, "demarches") and bon(c5, "cerfa"),
                str([x["vue"] for x in (c1, c2, c3, c4, c5)]))
        verifie(f"NV4 une vue s'ouvre en haut ; « Précédent » retrouve le défilement ({y} px)", haut == 0 and y > 0 and y4 == y, f"{haut} {y} {y4}")

        # NV5
        for v, ligne, retour in (("demarches", "#dem-tbody tr", "#fiche-back"), ("evenement", "#content tbody tr", "#fiche-back"), ("cerfa", "#content tbody tr.clickable", "#cerfa-back"), ("registre", "#content tbody tr.clickable", "#registre-back")):
            aller(pg, "stats"); aller(pg, v); pg.wait_for_selector(ligne)
            pg.locator(ligne).first.locator("td").first.click(); pg.wait_for_selector(retour, timeout=10000); d = pg.evaluate(ETAT)
            pg.go_back(); pg.wait_for_timeout(300); r1, ouvert1 = pg.evaluate(ETAT), pg.locator(retour).count()
            pg.go_forward(); pg.wait_for_timeout(300); revu = pg.locator(retour).count()
            pg.click(retour); pg.wait_for_timeout(300); r2, ouvert2 = pg.evaluate(ETAT), pg.locator(retour).count()
            verifie(f"NV5 détail ouvert depuis #{v} : origine marquée, « Précédent », « Suivant » et le bouton de retour", bon(d, v) and not d["outils"] and bon(r1, v) and not ouvert1 and revu == 1 and bon(r2, v) and not ouvert2,
                    f"{d['vue']} {r1['vue']} {ouvert1} {revu} {r2['vue']} {ouvert2}")
        place = pg.evaluate("() => { const e = document.querySelector('.vues[data-volet=demarches] > :first-child'); return e && [e.id, e.hidden, e.childElementCount, e.textContent]; }")
        verifie("NV8 place de « Où en est une démarche ? » : en tête du volet « Démarches et formulaires », vide et masquée", place == ["place-etat-demarche", True, 0, ""], str(place))
        pg.evaluate("location.hash = 'organismes'"); pg.wait_for_url("**/gains-par-organisme.html", timeout=30000); pg.close()

        # NV3
        for ancre, v in (("", "stats"), ("#nexistepas", "stats"), ("#pj", "pj")):
            pg = ouvrir(ancre); e = pg.evaluate(ETAT); pg.close()
            verifie(f"NV3 ouverture directe de explorer.html{ancre} : #{v}", bon(e, v), str(e)[:200])
        pg = b.new_page(); pg.goto(url + "#organismes", wait_until="commit")
        try: pg.wait_for_url("**/gains-par-organisme.html", timeout=60000); ok = True
        except Exception: ok = False
        verifie("NV3 #organismes : à l'ouverture comme dans la page ouverte, renvoi vers gains-par-organisme.html", ok, pg.url); pg.close()

        # NV7
        for largeur in (1280, 390):
            pg = ouvrir("#stats", largeur); deb, petites = [], []
            for v in ["accueil", *volet_de]:
                aller(pg, v); m = pg.evaluate("""() => ({d: document.documentElement.scrollWidth - innerWidth, p: [...document.querySelectorAll('.entete a, .volets a, .vues a, .outils-lies a')]
                  .filter(a => a.offsetParent).map(a => [a.textContent.trim(), Math.round(a.getBoundingClientRect().height)]).filter(x => x[1] < 44)})""")
                if m["d"] > 0: deb.append((v, m["d"]))
                petites += m["p"]
            verifie(f"NV7 à {largeur} px : aucun défilement horizontal de la page, cibles de 44 px au moins", not deb and not petites, f"{deb} {petites[:4]}")
            noms = pg.evaluate("[...document.querySelectorAll('nav')].map(n => n.getAttribute('aria-label'))")
            pg.focus('.volets a[data-volet="pieces"]'); pg.keyboard.press("Enter"); pg.wait_for_timeout(200); a = pg.evaluate(ETAT)
            pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.press("Tab"); pg.keyboard.press("Enter"); pg.wait_for_timeout(200); z = pg.evaluate(ETAT)
            verifie(f"NV7 à {largeur} px : <nav> nommés, volet puis vue ouverts au clavier", all(noms) and len(set(noms)) == 5 and bon(a, "donnees") and bon(z, "pj"), f"{noms} {a['vue']} {z['vue']}")
            pg.close()

        pg = ouvrir("#rida", corps=faux); e = pg.evaluate(ETAT); pg.close()
        verifie("NV2 cas faux : une vue absente des volets n'a ni volet ni vue marqués, et le contrôle la refuse", e["adresse"] == "#rida" and not e["vue"] and not bon(e, "rida"), str(e)[:200])
        verifie("Aucune erreur JavaScript", not err, str(err[:2]))
        b.close()
    srv.shutdown()


if __name__ == "__main__":
    main()
    print("Navigation de l'explorateur : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
