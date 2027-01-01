#!/usr/bin/env python3
"""Page « Bilan 2026 » dans un navigateur (Playwright, 1280 et 390 px). Aucune requête hors du site.

P1 l'état « Qui publie, et où » calculé par la page = celui de scripts/bilan_2026.py, pour chaque choix ministère × nature × mesure ; cas faux
P2 au clavier : série, mesure, ministère, nature, mois et département changent le titre, l'unité, la note, le tableau et l'annonce
P3 cibles d'au moins 44 px de haut, aucun débordement horizontal, aucune erreur JavaScript
P4 sans JavaScript : titres, cinq séries, trois listes et chiffres lisibles, aucune commande inerte affichée
"""
import functools, http.server, json, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
import bilan_2026 as b  # noqa: E402


class Muet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muet, directory=str(RACINE))); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/bilan-2026.html"
X = json.loads(b.DONNEES.read_text(encoding="utf-8"))["jeux"]["croisement"]["valeurs"]; DEPS = b.fond()[1]; MIN = {k: n for k, n, _ in b.ministeres()}
CHOIX = [{"min": m, "nat": n, "mes": k, "dep": "44"} for m in ["*", *MIN] for n in ["*", *map(str, range(7))] for k in range(3)]
echecs = 0


def dire(nom, fautes, quoi):
    global echecs; echecs += bool(fautes); print(("OK      " if not fautes else "ÉCHEC   ") + f"{nom} {quoi}" + "".join(f"\n          {x}" for x in fautes[:8]))


with sync_playwright() as p:
    nav = p.chromium.launch()
    for large in (1280, 390):
        pg = nav.new_page(viewport={"width": large, "height": 900}); err, dehors = [], []
        pg.on("pageerror", lambda e: err.append(str(e))); pg.on("request", lambda r: dehors.append(r.url) if "127.0.0.1" not in r.url else None); pg.goto(URL)
        t = lambda s: pg.locator(s).inner_text()
        if large == 1280:
            R = pg.evaluate("(C)=>C.map(bilanEtat)", CHOIX); ecarts = lambda R: [f"{c} : {k}" for c, r in zip(CHOIX, R) for k, x in b.etat(X, c, DEPS, MIN).items() if r[k] != x]
            dire("P1", ecarts(R), f"{len(CHOIX)} choix : page et script identiques"); R[5]["niveaux"]["44"] = 9
            dire("P1", [] if len(ecarts(R)) == 1 else ["niveau changé non vu"], "cas faux : un palier changé est vu")
            lu = "()=>document.getElementById('qui').innerHTML.replace(/<!--.*?-->/g,'')"  # marqueurs de zones retirés
            avant = pg.evaluate(lu); pg.evaluate("()=>bilanRendre()")
            dire("P1", [] if avant == pg.evaluate(lu) else ["premier affichage différent du HTML publié"], "premier affichage = HTML publié")
        f = []
        for i, s in enumerate(b.series(json.loads(b.DONNEES.read_text(encoding="utf-8"))["jeux"])):
            bt = pg.locator("#series .selecteur button").nth(i); bt.focus(); pg.keyboard.press("Enter")
            if t("#serie-titre") != s["t"] or t("#serie-unite") != s["u"] or s["t"] not in t("#annonce") or bt.get_attribute("aria-pressed") != "true" or pg.locator("#series .vue:visible").count() != 1: f.append("série " + s["l"])
            if pg.locator("#series .vue:visible svg:visible").count() != 1: f.append("un graphique attendu, " + s["l"])
        pg.locator("#mois").focus(); pg.keyboard.press("j"); pg.wait_for_timeout(50)
        if "Décembre" in t("#series .vue.on .tip"): f.append("mois inchangé")
        pg.select_option("#min", "agriculture"); pg.select_option("#nat", "*"); pg.locator("#qui .selecteur button").nth(1).focus(); pg.keyboard.press("Space"); pg.select_option("#dep", "35")
        e = b.etat(X, {"min": "agriculture", "nat": "*", "mes": 1, "dep": "35"}, DEPS, MIN)
        if t("#titre-carte") != e["titre_carte"] or t("#annonce") != e["titre_carte"] or "Ille-et-Vilaine" not in t("#lieu") or pg.locator("#note-carte").text_content() != e["note"]: f.append("filtres de la carte")
        for boite, n in (("#ages", 2), ("#listes", 3)):
            for i in range(n):
                pg.locator(f"{boite} .selecteur button").nth(i).press("Enter")
                if pg.locator(f"{boite} .vue").nth(i).is_visible() is False or t("#annonce") != pg.locator(f"{boite} .vue.on h3").inner_text(): f.append(f"{boite} {i}")
        dire("P2", f, f"{large} px : commandes au clavier, titres, annonces")
        petites = pg.evaluate("()=>[...document.querySelectorAll('button,select,summary,.topnav a')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>e.outerHTML.slice(0,80))")
        deb = pg.evaluate("()=>document.documentElement.scrollWidth-innerWidth")
        dire("P3", petites + ([f"débordement de {deb} px"] if deb > 0 else []) + err + [f"requête : {u}" for u in dehors], f"{large} px : cibles de 44 px, débordement, erreurs, requêtes"); pg.close()
    c = nav.new_context(java_script_enabled=False, viewport={"width": 390, "height": 900}); pg = c.new_page(); pg.goto(URL)
    f = [s for s, n in (("#series .vue", 5), ("#listes .vue", 3), ("#ages .vue", 2), ("h2", 14)) if sum(x.is_visible() for x in pg.locator(s).all()) != n]
    f += ["commande inerte : " + s for s in ("button", "select") if any(x.is_visible() for x in pg.locator(s).all())] + ([] if "5\u00a0441\u00a0844" in pg.locator("main").inner_text() else ["chiffre principal absent"])
    dire("P4", f, "sans JavaScript : tout est lisible"); nav.close()
sys.exit(1 if echecs else 0)
