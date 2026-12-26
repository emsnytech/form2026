#!/usr/bin/env python3
"""Réponses préparées (exemples.json) : mise en forme en liste et références inchangées (consigne du 13 décembre 2026),
dans Chromium (Playwright), aucun appel extérieur.

    python3 scripts/assistant/test_reponses_preparees.py [--ref <commit>]

La référence est figée (AVANT, main juste avant la réécriture, 0d474df), et non origin/main : une fois la réécriture
mergée, main n'est plus le « avant ». Le commit est récupéré s'il manque (clone superficiel de la CI) ; introuvable = échec.

- RP1 chacune des 7 réponses préparées s'affiche avec une phrase d'accroche puis une liste (ul) de 2 à 4 puces ;
- RP2 mêmes données qu'avant, hors texte : q, pub, dep, recherches et refs identiques, dans le même ordre ; les
  identifiants cités dans le texte ([[ID]] ou [[ID|nom court]]) sont les mêmes ; chaque citation donne un lien dans la page ;
- RP3 largeur de lecture : texte de la réponse d'environ 65 signes par ligne en 1280 px (55 à 75), cartes de démarche à
  leur largeur d'avant ;
- RP4 cas faux : les textes d'avant (paragraphes sans liste) sont refusés par RP1 ; une référence retirée, un
  identifiant cité changé et une recherche modifiée sont refusés par RP2 ; RP4c : sur la réponse sous exception
  (EXCEPTIONS_RP2, décision de l'éditeur du 24 décembre 2026), tout écart à ses valeurs exactes est refusé ;
- RP5 aucune exception JavaScript.
"""
import copy, functools, http.server, json, re, subprocess, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
AVANT = "0d474df48cfb652dd093e0d56bf3167b2a4b1087"   # main avant la réécriture des réponses préparées (#162)
echecs = []
# Réponses préparées changées après 0d474df, sur décision de l'éditeur : question → valeurs exactes attendues (recherches, refs,
# identifiants cités), raison et date. Pour elles seules, RP2 compare à ces valeurs, et non à 0d474df ; q, pub, dep et les
# champs restent comparés à 0d474df ; tout autre écart échoue. Les autres réponses restent comparées à 0d474df.
EXCEPTIONS_RP2 = {
    "Je veux organiser une brocante dans ma rue": {
        "raison": "déclaration préalable de vente au déballage supprimée depuis le 26 novembre 2026 (SP-F22397 ; loi n° 2026-403, "
                  "article 5) ; texte validé par l'éditeur",
        "date": "2026-12-26",
        "recherches": ["vente au déballage règles à respecter", "autorisation d'occupation du domaine public mairie",
                       "registre des vendeurs vente au déballage"],
        "refs": ["SP-F22397", "SP-F31613", "SP-R77258", "SP-R10959", "SP-F24345"],
        "cites": ["SP-F31613", "SP-R77258", "SP-R10959", "SP-F24345"],
    },
    "Ma commune veut rénover l'école pour consommer moins d'énergie": {
        "raison": "DN-69071 (Fonds vert, rénovation énergétique des bâtiments publics locaux) close le 22 décembre 2026 ; "
                  "réponse réécrite autour de DN-128030 (demande nationale DETR et DSIL, DGCL), décision de l'éditeur",
        "date": "2026-12-24",
        "recherches": ["rénovation énergétique bâtiment scolaire école commune subvention", "DETR DSIL rénovation énergétique école",
                       "demande de subvention DETR DSIL commune"],
        "refs": ["DN-128030", "DN-148740"],
        "cites": ["DN-128030", "DN-148740"],
    },
}
CITE = re.compile(r"\[\[((?:DN|SP)-[A-Za-z0-9]+)(?:\|[^\]\n]{1,60})?\]\]")


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def ecarts_donnees(avant, apres, exceptions=None):
    """Écarts hors mise en forme entre deux exemples.json (liste vide : mêmes données). Une réponse de EXCEPTIONS_RP2 est
    comparée aux valeurs exactes de son exception pour recherches, refs et identifiants cités."""
    exceptions = EXCEPTIONS_RP2 if exceptions is None else exceptions
    e = []
    if len(avant) != len(apres): return [f"{len(avant)} réponses avant, {len(apres)} après"]
    for a, b in zip(avant, apres):
        x = exceptions.get(a["q"])
        for k in ("q", "pub", "dep", "recherches", "refs"):
            attendu = x[k] if x and k in ("recherches", "refs") else a.get(k)
            if attendu != b.get(k): e.append(f"« {a['q']} » : {k} changé")
        cites = sorted(x["cites"]) if x else sorted(CITE.findall(a["texte"]))
        if cites != sorted(CITE.findall(b["texte"])): e.append(f"« {a['q']} » : identifiants cités changés")
        if set(a) != set(b): e.append(f"« {a['q']} » : champs changés")
    return e


RENDU = """() => { const t = document.querySelector('#rep-texte .texte-ia'); if (!t) return null;
  const enfants = [...t.children].filter((e) => !e.classList.contains('prep'));
  const ul = t.querySelector('ul'), li = ul ? [...ul.children] : [];
  return { tete: enfants[0] ? enfants[0].tagName : '', ul: t.querySelectorAll('ul').length, li: li.length, liens: t.querySelectorAll('a[href]').length,
    largeur: Math.round(t.getBoundingClientRect().width), carte: (document.getElementById('carte-demarche') || {}).offsetWidth || 0,
    signes: (() => { const sp = document.createElement('span'); sp.style.cssText = 'white-space:nowrap;position:absolute;visibility:hidden';
      sp.textContent = enfants.map((e) => e.textContent).join(' '); t.appendChild(sp); const m = sp.getBoundingClientRect().width / sp.textContent.length; sp.remove();
      return Math.round(t.getBoundingClientRect().width / m); })() }; }"""


def main():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright absent : non testé."); return 1
    ref = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else AVANT
    if subprocess.run(["git", "cat-file", "-e", f"{ref}^{{commit}}"], cwd=RACINE, capture_output=True).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", ref], cwd=RACINE, capture_output=True)
    lire = lambda f: subprocess.run(["git", "show", f"{ref}:{f}"], cwd=RACINE, capture_output=True, text=True)
    r_ex, r_page = lire("donnees/assistant/exemples.json"), lire("trouver-sa-demarche.html")
    if r_ex.returncode or r_page.returncode:
        verifie(f"Référence {ref} lue", False, "commit introuvable, même après git fetch"); return 1
    avant, apres = json.loads(r_ex.stdout), json.loads((D / "exemples.json").read_text(encoding="utf-8"))

    # RP2 et ses cas faux : sans navigateur
    e = ecarts_donnees(avant, apres)
    verifie(f"RP2 mêmes données qu'en {ref[:7]} hors texte ({len(apres)} réponses : q, pub, dep, recherches, refs, identifiants cités)", not e, " | ".join(e)[:500])
    faux = []
    m = copy.deepcopy(apres); m[0]["refs"] = m[0]["refs"][1:]; faux.append(("référence retirée", m))
    m = copy.deepcopy(apres); m[2]["texte"] = m[2]["texte"].replace("SP-R13630", "SP-R13631"); faux.append(("identifiant cité changé", m))
    m = copy.deepcopy(apres); m[4]["recherches"] = m[4]["recherches"] + ["autre"]; faux.append(("recherche ajoutée", m))
    vus = [n for n, x in faux if ecarts_donnees(avant, x)]
    verifie("RP4a cas faux de RP2 : référence retirée, identifiant cité changé, recherche ajoutée, tous refusés", len(vus) == len(faux), f"vus : {vus}")
    # Exception RP2 : nommée, datée, motivée ; ses valeurs exactes seules passent (cas faux sur la réponse sous exception).
    ex_ok = all(x.get("raison") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x.get("date", "")) for x in EXCEPTIONS_RP2.values())
    faux_ex = []
    for i in [k for k, x in enumerate(apres) if x["q"] in EXCEPTIONS_RP2]:   # chaque exception, pas seulement la première
        nom, cite = apres[i]["q"][:30], EXCEPTIONS_RP2[apres[i]["q"]]["cites"][0]
        m = copy.deepcopy(apres); m[i]["refs"] = m[i]["refs"] + ["DN-37463"]; faux_ex.append((f"{nom} : référence ajoutée", m))
        m = copy.deepcopy(apres); m[i]["texte"] = m[i]["texte"].replace(cite, "DN-69071"); faux_ex.append((f"{nom} : identifiant cité changé", m))
        m = copy.deepcopy(apres); m[i]["recherches"] = m[i]["recherches"][:2]; faux_ex.append((f"{nom} : recherche retirée", m))
        m = copy.deepcopy(apres); m[i]["pub"] = "collectivite" if m[i]["pub"] != "collectivite" else "particulier"; faux_ex.append((f"{nom} : public changé", m))
    vus_ex = [n for n, x in faux_ex if ecarts_donnees(avant, x)]
    verifie(f"RP4c exception RP2 ({len(EXCEPTIONS_RP2)}, nommée, datée, motivée) : sur la réponse sous exception, référence ajoutée, "
            "identifiant cité changé, recherche retirée et public changé sont refusés ; sans l'exception, la réponse actuelle est refusée",
            ex_ok and len(vus_ex) == len(faux_ex) == 4 * len(EXCEPTIONS_RP2) > 0
            and all(ecarts_donnees(avant, apres, {k: v for k, v in EXCEPTIONS_RP2.items() if k != q}) for q in EXCEPTIONS_RP2), f"vus : {vus_ex}")

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    exceptions = []

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def rendus(exemples=None, html=None):
            pg = nav.new_page(viewport={"width": 1280, "height": 900})
            def route(r):
                u = r.request.url.split("?")[0]
                if not u.startswith(base): return r.fulfill(status=200, content_type="application/json", body="[]")
                if exemples is not None and u.endswith("/exemples.json"): return r.fulfill(status=200, content_type="application/json", body=json.dumps(exemples, ensure_ascii=False))
                if html is not None and u.endswith("/trouver-sa-demarche.html"): return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
                return r.continue_()
            pg.route("**/*", route)
            if html is None: pg.on("pageerror", lambda e: exceptions.append(str(e).split("\n")[0]))
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled && document.querySelectorAll('#ex .chip').length", timeout=120000)
            out = []
            for i in range(pg.evaluate("() => document.querySelectorAll('#ex .chip').length")):
                pg.evaluate("() => { const a = document.getElementById('lien-nouvelle'); if (a && !a.hidden) a.click(); }"); pg.wait_for_timeout(300)
                pg.evaluate("(i) => { document.getElementById('exemples').open = true; document.querySelectorAll('#ex .chip')[i].click(); }", i)
                pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden && document.querySelector('#rep-texte .texte-ia')", timeout=30000)
                pg.wait_for_timeout(1200); out.append(pg.evaluate(RENDU))
            pg.close(); return out

        R = rendus()
        mauvais = [f"« {apres[i]['q']} » : {r}" for i, r in enumerate(R) if not (r and r["tete"] == "P" and r["ul"] == 1 and 2 <= r["li"] <= 4)]
        verifie(f"RP1 les {len(apres)} réponses préparées : une accroche puis une liste de 2 à 4 puces", len(R) == len(apres) == 7 and not mauvais, " | ".join(mauvais)[:500])
        liens = [f"« {a['q']} » : {r['liens']} liens pour {len(CITE.findall(a['texte']))} citations" for a, r in zip(apres, R) if r and r["liens"] < len(CITE.findall(a["texte"]))]
        verifie("RP2b chaque identifiant cité donne un lien dans la page", not liens, " | ".join(liens)[:400])
        R0 = rendus(html=r_page.stdout, exemples=avant)
        hors = [r["signes"] for r in R if r and not 55 <= r["signes"] <= 75]
        cartes = sorted({(a["carte"], b["carte"]) for a, b in zip(R, R0) if a and b and a["carte"] and b["carte"]})
        verifie(f"RP3 largeur de lecture : {sorted({r['signes'] for r in R if r})} signes par ligne (55 à 75 ; {sorted({r['signes'] for r in R0 if r})} en {ref[:7]}), cartes de démarche à leur largeur d'avant {cartes}",
                not hors and cartes and all(a == b for a, b in cartes), f"hors bornes : {hors} ; cartes : {cartes}")
        F = rendus(exemples=avant)
        vus = [i for i, r in enumerate(F) if not (r and r["tete"] == "P" and r["ul"] == 1 and 2 <= r["li"] <= 4)]
        verifie(f"RP4b cas faux de RP1 : les {len(avant)} textes de {ref[:7]} (paragraphes sans liste) sont refusés", len(vus) == len(avant), f"refusés : {len(vus)} sur {len(avant)}")
        nav.close()
    verifie("RP5 aucune exception JavaScript", not exceptions, " | ".join(sorted(set(exceptions)))[:400])
    srv.shutdown()
    print("Réponses préparées : tous les tests passent." if not echecs else f"Réponses préparées : {len(echecs)} échec(s).")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
