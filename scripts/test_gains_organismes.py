#!/usr/bin/env python3
"""Page « Gains par organisme » (consigne de navigation, PR A, 25 décembre 2026), dans Chromium (Playwright).

    python3 scripts/test_gains_organismes.py

- GO1 la page ne charge que app_organismes_gains.json (aucune autre donnée, aucune erreur JavaScript) ;
- GO2 le nombre d'organismes affiché est celui du fichier ;
- GO3 noms échappés : un nom qui porte du code (« <img src=x onerror=…> » ; relevé dans l'export, remplacé dans le fichier publié depuis
  le 27 décembre 2026, donc ajouté ici aux données servies au navigateur) est recherché, ouvert, et rien ne s'exécute ni
  ne s'insère (pas d'alerte, pas d'élément <img>, nom affiché tel quel dans le bouton, le titre et le lien « Cadrer ») ;
  cas faux : le même nom inséré par innerHTML déclenche l'alerte, et le test la voit ;
- GO4 totaux de cinq organismes de tailles différentes : ligne « Total » de la page = somme recalculée ici depuis le fichier ;
- GO5 date de l'activité affichée = celle de donnees/gains/LISEZMOI_gains.md (« données d'activité au JJ/MM/AAAA ») ;
- GO6 explorer.html#organismes renvoie vers la page.
"""
import functools, http.server, json, re, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
echecs = []
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def fr(n): return f"{round(n):,}".replace(",", " ")


def main():
    from playwright.sync_api import sync_playwright
    D = json.loads((RACINE / "app_organismes_gains.json").read_text(encoding="utf-8"))
    code = "<u>service</u><img src=x onerror=alert('xss')><%= 8*7 %>{{5*3}}${6*3}"   # nom relevé dans l'export (démarche 96955)
    liz = (RACINE / "donnees/gains/LISEZMOI_gains.md").read_text(encoding="utf-8")
    j, m, a = re.search(r"données d'activité au (\d\d)/(\d\d)/(\d{4})", liz).groups()
    date = f"{'1er' if j == '01' else int(j)} {MOIS[int(m) - 1]} {a}"

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *x): pass
    class Serveur(http.server.ThreadingHTTPServer):
        def handle_error(self, *x): pass   # chargements interrompus par la redirection de GO6 (tuyau rompu) : sans objet
    srv = Serveur(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 1280, "height": 900}); err, dialogues, donnees = [], [], []
        pg.on("pageerror", lambda e: err.append(str(e)))
        pg.on("dialog", lambda d: (dialogues.append(d.message), d.dismiss()))
        pg.on("request", lambda r: donnees.append(r.url.split("/")[-1]) if r.url.endswith(".json") else None)
        pg.goto(base + "gains-par-organisme.html", wait_until="load")
        pg.wait_for_function("() => /organismes — tapez/.test(document.getElementById('organismes-list').textContent)", timeout=60000)
        verifie(f"GO1 seule donnée chargée : app_organismes_gains.json ({', '.join(donnees)}), aucune erreur JavaScript",
                donnees == ["app_organismes_gains.json"] and not err, f"{donnees} {err[:2]}")
        txt = pg.inner_text("#organismes-list")
        verifie(f"GO2 {len(D)} organismes annoncés, comme dans le fichier", txt.startswith(f"{len(D):,}".replace(",", " ") + " organismes"), txt)

        def ouvrir(nom, recherche):
            pg.fill("#organismes-search", recherche); pg.wait_for_timeout(150)
            ok = pg.evaluate("(nom) => { const b = [...document.querySelectorAll('#organismes-list button')].find((x) => x.textContent === nom); if (b) b.click(); return !!b; }", nom)
            pg.wait_for_timeout(150)
            if not ok: raise SystemExit(f"bouton introuvable pour {nom!r} (recherche {recherche!r})")
        def charger():
            pg.goto(base + "gains-par-organisme.html", wait_until="load")
            pg.wait_for_function("() => /organismes — tapez/.test(document.getElementById('organismes-list').textContent)", timeout=60000)
        avec = json.dumps({**D, code: next(iter(D.values()))[:1]}, ensure_ascii=False)
        pg.route("**/app_organismes_gains.json", lambda r: r.fulfill(body=avec, content_type="application/json")); charger()
        ouvrir(code, "onerror")
        etat = pg.evaluate("""(nom) => ({img: document.querySelectorAll('#organismes-list img, #organismes-detail img').length,
          titre: document.querySelector('#organismes-detail h2').textContent === nom,
          bouton: [...document.querySelectorAll('#organismes-list button')].some((b) => b.textContent === nom),
          cadrer: [...document.querySelectorAll('#organismes-detail a.outil')].every((a) => !/^javascript:/i.test(a.getAttribute('href'))),
          u: document.querySelectorAll('#organismes-detail u, #organismes-list u').length})""", code)
        verifie("GO3 nom avec du code recherché et ouvert : aucune alerte, aucun élément inséré (<img>, <u>), nom affiché tel quel (bouton, titre), liens sûrs",
                not dialogues and etat["img"] == 0 and etat["u"] == 0 and etat["titre"] and etat["bouton"] and etat["cadrer"], f"{dialogues} {etat}")
        pg.evaluate("(nom) => { document.getElementById('organismes-detail').innerHTML = '<h2>' + nom + '</h2>'; }", code); pg.wait_for_timeout(600)
        verifie("GO3 cas faux : le même nom inséré par innerHTML déclenche l'alerte, et elle est vue", len(dialogues) >= 1, str(dialogues))
        pg.unroute("**/app_organismes_gains.json"); charger()

        tailles = sorted(D, key=lambda k: len(D[k]))
        cinq = [n for n in (tailles[-1], tailles[len(tailles) * 3 // 4], tailles[len(tailles) // 2], tailles[len(tailles) // 4], tailles[0]) if re.search(r"[a-zA-Z]{3}", n)]
        ecarts = []
        for nom in cinq:
            rows = D[nom]
            attendu = [f"Total — {len(rows)} démarche" + ("s" if len(rows) > 1 else ""), fr(sum(r["nb_dossiers"] for r in rows)),
                       fr(sum(r["gain_admin_central"] for r in rows)) + " €", fr(sum(r["gain_usagers_30"] for r in rows)) + " €",
                       fr(sum(r["gain_usagers_60"] for r in rows)) + " €"]
            ouvrir(nom, nom.strip())
            vu = pg.evaluate("() => [...document.querySelectorAll('#organismes-detail tr.total td')].map((t) => t.textContent).filter((x) => x)")
            if vu != attendu: ecarts.append((nom, vu, attendu))
        verifie(f"GO4 totaux de {len(cinq)} organismes ({', '.join(str(len(D[n])) for n in cinq)} démarches) = sommes recalculées depuis le fichier", not ecarts, str(ecarts)[:400])
        eyebrow = pg.text_content(".eyebrow")   # texte source (la page l'affiche en capitales)
        verifie(f"GO5 date de l'activité affichée : « {date} », celle de LISEZMOI_gains.md", f"activité au {date}" in eyebrow, eyebrow)
        pg.close()
        pg = b.new_page(); pg.goto(base + "explorer.html#organismes", wait_until="commit")
        try: pg.wait_for_url("**/gains-par-organisme.html", timeout=60000); ok = True
        except Exception: ok = False
        verifie("GO6 explorer.html#organismes renvoie vers gains-par-organisme.html", ok, pg.url)
        b.close()
    srv.shutdown()


if __name__ == "__main__":
    main()
    print("Gains par organisme : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
