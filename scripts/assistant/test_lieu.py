#!/usr/bin/env python3
"""Lieu et code postal de « Où faire sa démarche ? » (consigne du 11 décembre 2026), dans Chromium (Playwright), API Géo
simulée, Annuaire simulé (aucun résultat) et aucun autre appel extérieur.

    python3 scripts/assistant/test_lieu.py [--ref <commit>]

Défaut 1 : après une réponse, un code postal à plusieurs communes tapé dans la pastille (#cp-res) ouvrait la liste de choix
dans la vue d'accueil, masquée : rien ne s'affichait et la recherche ne se relançait pas. La liste s'affiche maintenant dans
la pastille, et le choix relance la recherche.
Défaut 2 : le lieu posé persistait et ignorait le lieu de la nouvelle phrase (Paris, puis « carte d'identité à Lille »,
restait sur Paris). Règle : un lieu nommé dans la nouvelle phrase remplace le lieu posé ; une phrase sans lieu le garde ;
« Nouvelle recherche » remet tout à zéro.

- L1 code postal à plusieurs communes dans la pastille : liste visible dans la pastille, état annoncé (role=status) ; le
  choix pose la commune et relance la recherche ;
- L2 lieu nommé : Paris (code postal) puis « carte d'identité à Lille » → Lille, comme sur une page neuve ; une phrase sans
  lieu garde Paris ; une phrase qui nomme Paris garde Paris ; un département nommé (Gironde) remplace Paris ; un mot courant
  qui est aussi une commune, non introduit (« refus don d'organes » : Don, 59), ne remplace pas Lille ;
- L3 « Nouvelle recherche » : question, code postal, commune, département, public et filtres à zéro ; la question suivante
  donne la même réponse qu'une page neuve ;
- L4 cinq questions enchaînées = cinq pages neuves (même pastille, même « Où aller », mêmes démarches) ;
- L5 artefact (window.FORM_SANS_API, sans API Géo, département seul) : un département choisi, puis une phrase qui nomme Lille
  → le département est retiré et Lille est proposée ; « Nouvelle recherche » remet le département à zéro ; aucun champ code postal ;
- L6 cas faux : la page d'avant la correction montre les deux défauts (liste invisible ; Paris gardé). Référence figée :
  AVANT_CORRECTION, dernier commit de main avant #161 (--ref pour une autre). Pas origin/main : une fois la correction
  mergée, main ne montre plus les défauts. Le commit est récupéré s'il manque (clone superficiel de la CI) ; introuvable = échec ;
- L7 aucune exception JavaScript.
"""
import functools, http.server, json, re, subprocess, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
AVANT_CORRECTION = "3c0b3d0a0a0c42741a36e127986deb443b786f69"   # main juste avant #161 (#160)
D = RACINE / "donnees" / "assistant"
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


ETAT = """() => { const t = (id) => { const e = document.getElementById(id); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; };
  const vis = (id) => { const e = document.getElementById(id); return !!(e && !e.hidden && (e.offsetWidth || e.offsetHeight)); };
  return { past: t('rep-pastille'), fs: t('fs-aide'), ou: t('ou-service'), ccas: t('ccas-ou'), dep: document.getElementById('dep').value,
    cp: document.getElementById('cp').value, pub: (document.getElementById('pub') || {}).value || '', q: document.getElementById('q').value,
    lieu: window.LIEU_CONNU || '', accueil: !document.getElementById('vue-accueil').hidden, reponse: !document.getElementById('vue-reponse').hidden,
    ids: [...document.querySelectorAll('#vue-reponse [data-id]')].map((e) => e.dataset.id).slice(0, 8),
    choixPastille: vis('commune-res'), etatPastille: t('cp-res-etat'), cpRes: !!document.getElementById('cp-res'),
    filtres: !!(document.getElementById('filtres') || {}).open } }"""
COMPARE = ("past", "fs", "ou", "ccas", "dep", "cp", "lieu", "ids")


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent : non testé."); return 1
    ref = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else AVANT_CORRECTION
    if subprocess.run(["git", "cat-file", "-e", f"{ref}^{{commit}}"], cwd=RACINE, capture_output=True).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", ref], cwd=RACINE, capture_output=True)
    co = json.loads((D / "communes.json").read_text(encoding="utf-8")); K = {k: i for i, k in enumerate(co["champs"])}
    communes = {c[K["code"]]: c for c in co["communes"]}
    CP = {"59000": "59350", "75015": "75056", "73000": "73065"}
    PLUSIEURS = [c for c in co["communes"] if c[K["departement"]] == "38"][:3]   # code postal simulé 99999 : trois communes de l'Isère
    try: html_ref = subprocess.run(["git", "show", f"{ref}:trouver-sa-demarche.html"], cwd=RACINE, capture_output=True, text=True, check=True).stdout
    except subprocess.CalledProcessError: html_ref = None

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    exceptions = []

    def g(c):
        return {"nom": c[K["nom"]], "code": c[K["code"]], "codeDepartement": c[K["departement"]], "codeEpci": "",
                "centre": {"type": "Point", "coordinates": [c[K["lon"]], c[K["lat"]]]}}

    def externe(route):
        u = route.request.url
        if u.startswith(base): return route.continue_()
        if u.startswith("https://geo.api.gouv.fr/"):
            m = re.search(r"/communes/([0-9AB]{5})", u)
            if not m and "codePostal=99999" in u: return route.fulfill(status=200, content_type="application/json", body=json.dumps([g(c) for c in PLUSIEURS]))
            c = communes.get(m.group(1) if m else CP.get((re.search(r"codePostal=(\d{5})", u) or [None, ""])[1], ""))
            if not c: return route.fulfill(status=200, content_type="application/json", body="{}" if m else "[]")
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(g(c) if m else [g(c)]))
        if "api-lannuaire" in u: return route.fulfill(status=200, content_type="application/json", body='{"total_count":0,"results":[]}')
        return route.abort()

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def page(sans_api=False, html=None):
            pg = nav.new_page(viewport={"width": 1280, "height": 900})
            pg.route("**/*", externe)
            if html is not None: pg.route("**/trouver-sa-demarche.html", lambda r: r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html))
            if sans_api: pg.add_init_script("window.FORM_SANS_API = true;")
            pg.on("pageerror", lambda e: exceptions.append(str(e).split("\n")[0]))
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            # Compteur de réponses : chaque appel d'afficherResultats (déclaration globale de la page, enveloppée par ou_aller.js).
            pg.evaluate("() => { const f = window.afficherResultats; window.__rep = 0; window.afficherResultats = function (...a) { window.__rep++; return f.apply(this, a); }; }")
            pg.wait_for_timeout(500)
            return pg

        def stable(pg):
            """État de la page une fois qu'il ne change plus (deux relevés égaux à 400 ms, 10 s au plus)."""
            a = pg.evaluate(ETAT)
            for _ in range(25):
                pg.wait_for_timeout(400); b = pg.evaluate(ETAT)
                if b == a: return b
                a = b
            return a

        def demander(pg, q):
            n = pg.evaluate("() => window.__rep")
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("(n) => window.__rep > n && !document.getElementById('vue-reponse').hidden", arg=n, timeout=30000)
            return stable(pg)

        def taper_cp(pg, v):
            pg.click("#cp-res"); pg.keyboard.type(v, delay=60); pg.wait_for_timeout(300)
            return stable(pg)

        def neuve(q, sans_api=False):
            pg = page(sans_api); e = demander(pg, q); pg.close(); return e

        def egal(a, b): return {k: (a[k], b[k]) for k in COMPARE if a[k] != b[k]}

        # L1 : code postal à plusieurs communes dans la pastille
        pg = page(); demander(pg, "déclarer une naissance"); e = taper_cp(pg, "99999")
        nom = PLUSIEURS[1][K["nom"]]
        options = pg.evaluate("() => [...document.querySelectorAll('#rep-pastille #commune-res option')].map((o) => o.textContent)")
        pg.select_option("#commune-res", "1"); apres = stable(pg)
        verifie(f"L1 code postal à plusieurs communes tapé dans la pastille : liste visible dans la pastille ({len(options) - 1} communes), état annoncé ; le choix pose {nom} et relance la recherche",
                e["choixPastille"] and options[1:] == [c[K["nom"]] for c in PLUSIEURS] and "3 communes" in (e["etatPastille"] or "")
                and apres["lieu"] == f"{nom} (38)" and f"Résultats adaptés à {nom} (38)" in apres["past"] and apres["dep"] == "38" and apres["q"] == "déclarer une naissance",
                json.dumps({"avant": {k: e[k] for k in ("choixPastille", "etatPastille", "past")}, "options": options, "apres": {k: apres[k] for k in ("lieu", "past", "dep")}}, ensure_ascii=False)[:500])
        pg.close()

        # L2 : lieu nommé dans la nouvelle phrase
        pg = page(); demander(pg, "déclarer une naissance"); paris = taper_cp(pg, "75015")
        sans = demander(pg, "permis de conduire")
        lille = demander(pg, "carte d'identité à Lille"); lille_neuve = neuve("carte d'identité à Lille")
        pg3 = page(); demander(pg3, "déclarer une naissance"); taper_cp(pg3, "59000"); don = demander(pg3, "refus don d'organes"); pg3.close()
        pg2 = page(); demander(pg2, "déclarer une naissance"); taper_cp(pg2, "75015"); meme = demander(pg2, "acte de naissance à Paris")
        gironde = demander(pg2, "carte grise en Gironde"); gironde_neuve = neuve("carte grise en Gironde"); pg2.close()
        verifie("L2 lieu nommé dans la nouvelle phrase : Paris (code postal) puis « carte d'identité à Lille » → Lille, comme une page neuve ; phrase sans lieu → Paris gardé ; « … à Paris » → Paris gardé ; « … en Gironde » → Gironde, comme une page neuve ; Lille posé puis « refus don d'organes » (Don, 59, mot courant non introduit) → Lille gardé",
                paris["lieu"] == "Paris (75)" and sans["lieu"] == "Paris (75)" and sans["dep"] == "75" and lille["lieu"] == "Lille (59)" and lille["cp"] == "" and lille["dep"] == ""
                and not egal(lille, lille_neuve) and meme["lieu"] == "Paris (75)" and meme["cp"] == "75015" and gironde["dep"] == "" and gironde["cp"] == "" and not egal(gironde, gironde_neuve) and don["lieu"] == "Lille (59)" and don["cp"] == "59000",
                json.dumps({"sans": sans["lieu"], "lille": lille["lieu"], "ecart_lille": egal(lille, lille_neuve), "meme": meme["lieu"], "ecart_gironde": egal(gironde, gironde_neuve), "don": don["lieu"]}, ensure_ascii=False)[:600])

        # L3 : Nouvelle recherche
        pg.evaluate("() => { const p = document.getElementById('pub'); if (p) p.value = p.options[1].value; }")
        demander(pg, "déclarer une naissance"); taper_cp(pg, "75015"); pg.click("#lien-nouvelle"); z = stable(pg)
        apres = demander(pg, "aide au logement"); ref_neuve = neuve("aide au logement")
        verifie("L3 « Nouvelle recherche » : question, code postal, commune, département, public, filtres à zéro, vue d'accueil ; la question suivante = page neuve",
                z["accueil"] and not z["reponse"] and (z["q"], z["cp"], z["dep"], z["pub"], z["lieu"]) == ("", "", "", "", "") and not z["filtres"] and not egal(apres, ref_neuve),
                json.dumps({"z": {k: z[k] for k in ("q", "cp", "dep", "pub", "lieu", "filtres", "accueil")}, "ecart": egal(apres, ref_neuve)}, ensure_ascii=False)[:500])
        pg.close()

        # L4 : cinq questions enchaînées = cinq pages neuves
        Q = ["déclarer une naissance", "carte d'identité à Lille", "permis de conduire", "aide au logement à Chambéry", "inscription sur les listes électorales"]
        pg = page(); ecarts = []
        for q in Q:
            a, b = demander(pg, q), neuve(q)
            if egal(a, b): ecarts.append(f"« {q} » : {egal(a, b)}")
        pg.close()
        verifie(f"L4 cinq questions enchaînées = cinq pages neuves ({' ; '.join(Q)})", not ecarts, " | ".join(ecarts)[:600])

        # L5 : artefact, sans API Géo, département seul
        pg = page(sans_api=True); demander(pg, "déclarer une naissance")
        pg.evaluate("() => { const d = document.getElementById('dep'); d.value = '75'; d.dispatchEvent(new Event('change')); }")
        d75 = demander(pg, "permis de conduire"); dl = demander(pg, "carte d'identité à Lille"); dl_neuve = neuve("carte d'identité à Lille", sans_api=True)
        pg.click("#lien-nouvelle"); z = stable(pg); pg.close()
        verifie("L5 artefact (sans API Géo, département seul) : département 75 gardé par une phrase sans lieu, remplacé par « … à Lille » (comme une page neuve) ; « Nouvelle recherche » le remet à zéro ; aucun champ code postal",
                d75["dep"] == "75" and dl["dep"] == "" and not egal(dl, dl_neuve) and z["dep"] == "" and not d75["cpRes"] and not dl["cpRes"],
                json.dumps({"d75": d75["dep"], "dl": dl["dep"], "ecart": egal(dl, dl_neuve), "z": z["dep"], "cpRes": [d75["cpRes"], dl["cpRes"]]}, ensure_ascii=False)[:500])

        # L6 : cas faux, la page de la référence montre les deux défauts
        if html_ref:
            n = len(exceptions)
            pg = page(html=html_ref); demander(pg, "déclarer une naissance"); e = taper_cp(pg, "99999")
            demander(pg, "déclarer une naissance"); taper_cp(pg, "75015"); l = demander(pg, "carte d'identité à Lille"); pg.close()
            del exceptions[n:]
            verifie(f"L6 cas faux : la page de {ref} montre les deux défauts (liste des communes hors de la pastille ; Paris gardé après « … à Lille »)",
                    not e["choixPastille"] and l["lieu"] == "Paris (75)", json.dumps({"choix": e["choixPastille"], "lieu": l["lieu"]}, ensure_ascii=False))
        else:
            verifie(f"L6 cas faux : page de {ref} lue", False, "commit introuvable, même après git fetch")
        nav.close()
    verifie("L7 aucune exception JavaScript", not exceptions, " | ".join(sorted(set(exceptions)))[:400])
    srv.shutdown()
    print("Lieu et code postal : tous les tests passent." if not echecs else f"Lieu et code postal : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
