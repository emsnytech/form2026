#!/usr/bin/env python3
"""Lieux d'aide d'un encart d'urgence (violences), dans Chromium (décision de l'éditeur du 26 décembre 2026).

    python3 scripts/assistant/test_lieux_aide.py

API Géo et Annuaire de l'administration simulés ; les cas sont joués quatre à la fois.
- L1 sous chaque encart (sans lieu, commune dans la question, code postal déjà saisi) : aucune requête vers l'API Géo ni
  l'Annuaire à l'affichage, ni à l'ouverture du champ ;
- L2 après « Chercher » : un appel à l'Annuaire, avec la commune demandée ; pour chaque type, le lieu le plus proche ;
  aucune erreur JavaScript, aucun débord à 390 px ;
- L3 les trois mêmes types (commissariat, gendarmerie, CIDFF), quel que soit l'encart ;
- L4 « par mon père » ne propose pas la commune de Péré ; « j'habite à Rezé » propose Rezé ;
- L5 version sans API : trois liens vers l'Annuaire, aucune requête, même après le clic ;
- L6 aucune requête ne porte un mot de la question ;
- L8 l'Annuaire ne répond pas : trois liens vers sa recherche ; liste des communes lente : la recherche l'attend ;
- L9 hors encart, « Contacts utiles » : la préfecture est demandée avec la commune nommée si elle est sans homonyme (Rezé, pas
  Nantes), sinon avec la ville principale du département (Gironde : Bordeaux) ; cas faux : l'ancien choix est vu ;
- L10 « Contacts utiles » : une commune nommée sans homonyme donne les mêmes guichets que si elle est saisie ; sans guichet connu,
  le lien vers l'Annuaire ; un homonyme (Saint-Denis) ne donne aucun guichet de commune ; cas faux : l'ancien choix (préfecture) est vu ;
- L7 cas faux : la page sans le verrou envoie sans clic, et le contrôle le voit.
"""
import asyncio, functools, http.server, json, re, sys, threading
from pathlib import Path
from urllib.parse import unquote

RACINE = Path(__file__).resolve().parents[2]
GEO, AN = "https://geo.api.gouv.fr/", "https://api-lannuaire.service-public.gouv.fr/"
REZE = {"nom": "Rezé", "code": "44143", "codeDepartement": "44", "codeEpci": "", "centre": {"type": "Point", "coordinates": [-1.55, 47.18]}}
TYPES = '("commissariat_police","gendarmerie","cidf")'
VERROU = "const sousEncart = () => "
QUESTIONS = ["mon mari me frappe", "violences conjugales que faire", "ma femme me frappe", "mon mari frappe mes enfants", "mon père me maltraite",
             "j'ai été violée", "mon oncle m'a touchée", "on me menace"]
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


async def cas(nav, sem, base, q, saisi="", cp="", init=None, corps=None, panne=False, lent=False):
    """Requêtes vers les deux services : à l'affichage, à l'ouverture du champ, après « Chercher ». q vide : lien de « Comment ça marche »."""
    async with sem:
        ctx = await nav.new_context(viewport={"width": 390, "height": 844}); pg = await ctx.new_page(); L, err = [], []
        pg.on("pageerror", lambda e: err.append(str(e)[:160]))
        if init: await pg.add_init_script(init)

        async def route(r):
            u = unquote(r.request.url)
            if u.startswith(base):
                if corps and u.endswith("trouver-sa-demarche.html"): return await r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps)
                if lent and u.endswith("/communes.json"): await asyncio.sleep(3)
                return await r.continue_()
            if panne: return await r.abort()
            if u.startswith((GEO, AN)): L.append(u)
            if u.startswith(GEO): d = [REZE]
            elif "competence" in u:
                d = {"results": [{"code_type_service_local": t, "id_service_local": json.dumps([f"loin-{t}", f"pres-{t}"])} for t in re.findall(r'"([a-z_]+)"', u.split(" IN ")[-1])]}
            else:
                d = {"results": [{"id": i, "nom": i, "adresse": json.dumps([{"type_adresse": "Adresse", "code_postal": "44400", "nom_commune": "Rezé", "longitude": "-1.55",
                     "latitude": "47.19" if i.startswith("pres") else "47.9"}])} for i in re.findall(r'id="([^"]+)"', u)]}
            await r.fulfill(status=200, headers={"Access-Control-Allow-Origin": "*"}, content_type="application/json", body=json.dumps(d))
        await pg.route("**/*", route); await pg.goto(base + "trouver-sa-demarche.html" + ("" if q else "#numeros-utiles"), timeout=120000)
        await pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
        if not lent: await pg.wait_for_load_state("networkidle")   # communes et table des guichets chargées
        if cp:
            await pg.evaluate("() => { document.getElementById('filtres').open = true; }"); await pg.fill("#cp", cp)
            await pg.wait_for_function("() => document.getElementById('cp-etat').textContent.includes('Rezé')")
        L.clear()
        if q: await pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('f').requestSubmit(); }", q)
        await pg.wait_for_timeout(1200); avant = list(L); L.clear()
        await pg.click("#urg-lieux-ouvrir"); await pg.wait_for_timeout(300)
        ouverture, propose = list(L), await pg.input_value("#urg-lieu"); L.clear()
        if saisi: await pg.fill("#urg-lieu", saisi)
        await pg.click("#urg-lieux-go"); await pg.wait_for_timeout(4000 if lent else 900)
        r = {"q": f"« {q} » {cp}".strip(), "avant": avant + ouverture, "propose": propose, "apres": list(L), "err": err,
             "lieux": await pg.eval_on_selector_all("#urg-lieux-r li", "l => l.map((x) => x.textContent)"),
             "deborde": await pg.evaluate("() => document.documentElement.scrollWidth - innerWidth")}
        await ctx.close(); return r


async def hors_encart(nav, sem, base, q, corps=None):
    """Codes de commune envoyés à l'Annuaire pour la préfecture, sans encart."""
    async with sem:
        ctx = await nav.new_context(); pg = await ctx.new_page(); L = []

        async def route(r):
            u = unquote(r.request.url)
            if corps and u.endswith("trouver-sa-demarche.html"): return await r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps)
            if u.startswith(base): return await r.continue_()
            if u.startswith(AN) and '"prefecture"' in u: L.extend(re.findall(r'code_insee_commune="(\w+)"', u))
            await r.fulfill(status=200, headers={"Access-Control-Allow-Origin": "*"}, content_type="application/json", body='{"results": []}' if u.startswith(AN) else "[]")
        await pg.route("**/*", route); await pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
        await pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000); await pg.wait_for_load_state("networkidle")
        await pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('f').requestSubmit(); }", q)
        await pg.wait_for_timeout(1500); await ctx.close(); return L


REZE = {"nom": "Rezé", "code": "44143", "codeDepartement": "44", "codeEpci": "244400404", "centre": {"type": "Point", "coordinates": [-1.5595, 47.1814]}, "codesPostaux": ["44400"]}


async def guichets(nav, sem, base, q, cp="", corps=None):
    """Types de guichet demandés à l'Annuaire au dernier appel, et texte de « Contacts utiles »."""
    async with sem:
        ctx = await nav.new_context(); pg = await ctx.new_page(); T = []

        async def route(r):
            u = unquote(r.request.url)
            if corps and u.endswith("trouver-sa-demarche.html"): return await r.fulfill(status=200, content_type="text/html; charset=utf-8", body=corps)
            if u.startswith(base): return await r.continue_()
            j = [] if "geo.api.gouv.fr" not in u else REZE if "/communes/44143" in u else [REZE]
            if "competence-geographique" in u:
                m = re.search(r"IN \(([^)]*)\)", u); T.append(sorted(re.findall(r'"([^"]+)"', m[1] if m else "")))
            if u.startswith(AN): j = {"results": []}
            await r.fulfill(status=200, headers={"Access-Control-Allow-Origin": "*"}, content_type="application/json", body=json.dumps(j))
        await pg.route("**/*", route); await pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
        await pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
        if cp:
            await pg.evaluate("(v) => { const c = document.getElementById('cp'); c.value = v; c.dispatchEvent(new Event('input')); }", cp); await pg.wait_for_timeout(1000)
        await pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('f').requestSubmit(); }", q)
        await pg.wait_for_timeout(2500); t = await pg.evaluate("() => document.getElementById('contacts').innerText"); await ctx.close()
        return (T[-1] if T else []), t


async def jouer(base):
    from playwright.async_api import async_playwright
    page = (RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8")
    async with async_playwright() as p:
        nav = await p.chromium.launch(); sem = asyncio.Semaphore(4)
        c = functools.partial(cas, nav, sem, base)
        plan = [c(q, "Rezé") for q in QUESTIONS] + [c(q + ", j'habite à Rezé") for q in QUESTIONS] + [c(q, cp="44400") for q in QUESTIONS] + [c("", "Rezé"), c("", cp="44400")]
        *R, pere, sans, panne, lente, faux = await asyncio.gather(*plan, c("je me fais frapper par mon père", "Rezé"), c("mon mari me frappe", "Rezé", init="window.FORM_SANS_API = true;"),
                                                    c("on me menace", "Rezé", panne=True), c("on me menace", "Rezé", lent=True),
                                                    c("on me menace, j'habite à Rezé", corps=page.replace(VERROU, VERROU + "false && ")))
        choix = "(!COMMUNE.devine || mairie || nommee)"
        h = functools.partial(hors_encart, nav, sem, base); test = 'L && L.codes.length === 1 && L.deps[0] === dep ? '
        H9 = await asyncio.gather(h("permis de conduire à Rezé"), h("permis de conduire Rezé"), h("mon espace santé, j'habite en Gironde"), h("permis de conduire à Rezé", page.replace(test, "false ? ").replace(choix, "(!COMMUNE.devine || mairie)")))
        k = functools.partial(guichets, nav, sem, base); Q10 = ["acte de naissance", "inscription liste électorale", "congé parental dans la fonction publique"]
        S10, N10, H10, F10 = await asyncio.gather(asyncio.gather(*[k(q, "44400") for q in Q10]), asyncio.gather(*[k(q + " à Rezé") for q in Q10]), k("acte de naissance à Saint-Denis"),
                                                  k("acte de naissance à Rezé", corps=page.replace(choix, "(!COMMUNE.devine || mairie)")))
        await nav.close()
    f = [f"{r['q']} : {r['avant'][0][:120]}" for r in R + [pere] if r["avant"]]
    verifie(f"L1 {len(R)} cas (sans lieu, commune dans la question, code postal saisi) : aucune requête avant « Chercher »", not f, " ; ".join(f[:3]))
    comp = lambda r: [u for u in r["apres"] if "competence" in u]
    f = [f"{r['q']} : {len(comp(r))} appel(s), {r['lieux']}, {r['err'][:1]}, {r['deborde']} px" for r in R
         if len(comp(r)) != 1 or 'code_insee_commune="44143"' not in comp(r)[0] or [x.startswith("pres-") for x in r["lieux"]] != [True] * 3 or r["err"] or r["deborde"] > 0]
    verifie("L2 après « Chercher » : un appel avec la commune demandée, les trois lieux les plus proches, ni erreur ni débord", not f, " ; ".join(f[:3]))
    t = {u.split(" IN ")[-1].split("&")[0] for r in R for u in comp(r)}
    verifie("L3 mêmes types quel que soit l'encart : commissariat, gendarmerie, CIDFF", t == {TYPES}, str(t))
    noms = {r["propose"] for r in R if "habite" in r["q"]}
    verifie("L4 « par mon père » ne propose pas Péré ; « j'habite à Rezé » propose Rezé", pere["propose"] == "" and noms == {"Rezé"}, f"{pere['propose']!r} {noms}")
    verifie("L5 version sans API : trois liens vers l'Annuaire, aucune requête, même après le clic", not sans["avant"] + sans["apres"] and len(sans["lieux"]) == 3 and not sans["err"], str(sans)[:300])
    mots = {w for q in QUESTIONS for w in re.findall(r"\w{4,}", q)}
    f = [u[:160] for r in R for u in r["apres"] if any(w in u for w in mots)]
    verifie("L6 aucune requête ne porte un mot de la question", not f, " ; ".join(f[:2]))
    verifie("L8 l'Annuaire ne répond pas : trois liens ; liste des communes lente : la recherche l'attend",
            len(panne["lieux"]) == 3 and all("recherche sur l'Annuaire" in x for x in panne["lieux"]) and len(lente["lieux"]) == 3 and lente["lieux"][0].startswith("pres-"), f"{panne['lieux']} {lente['lieux']}")
    verifie("L9 hors encart : la commune nommée (Rezé) est envoyée, à défaut la ville principale (Gironde : Bordeaux)", H9[:3] == [["44143"], ["44143"], ["33063"]], str(H9))
    verifie("L9 cas faux : l'ancien choix (Nantes pour Rezé) est vu", page.count(test) == 1 and H9[3] == ["44109"], f"{page.count(test)} {H9[3]}")
    verifie("L10 « Contacts utiles » : commune nommée (Rezé) comme saisie ; sans guichet connu, l'Annuaire ; homonyme (Saint-Denis) : pas de guichet de commune",
            [x[0] for x in S10] == [x[0] for x in N10] == [["mairie"], ["mairie"], []] and "Annuaire de l'administration" in N10[2][1] and H10[0] == [], f"{S10} {N10} {H10}"[:600])
    verifie("L10 cas faux : l'ancien choix (préfecture pour une commune nommée) est vu", page.count(choix) == 1 and F10[0] == ["prefecture"], f"{page.count(choix)} {F10[0]}")
    verifie("L7 cas faux : la page sans le verrou envoie sans clic, le contrôle le voit", page.count(VERROU) == 1 and len(faux["avant"]) >= 1, f"{page.count(VERROU)} {faux['avant'][:1]}")


def main():
    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass

    class Srv(http.server.ThreadingHTTPServer):
        request_queue_size, daemon_threads = 128, True
        def handle_error(self, *a): pass
    srv = Srv(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    asyncio.run(jouer(f"http://127.0.0.1:{srv.server_address[1]}/"))
    print("Lieux d'aide : tous les tests passent." if not echecs else f"{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
