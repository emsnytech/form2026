#!/usr/bin/env python3
"""Page « Où en est une démarche ? » dans un navigateur (Playwright, 1280 et 390 px). Aucune requête hors du site, sauf clic.

E1 toutes les voies de donnees/ou_en_est.json affichées, avec leur niveau ; lieu et public sur la ligne ; « Non évalué » avec son motif
E2 aucun texte de travail à l'écran, liste et fiches ; chaque texte remplacé par la page sert encore ; cas faux
E3 filtres niveau et public au clavier : les nombres suivent
E4 recherche par le moteur de DÉMAT'IA : démarches relues trouvées, les autres « pas encore relue » avec le lien ; cas faux
E5 fiche de chaque voie : champs, source, date, signalement ; ouverture et retour au clavier, lien direct
E6 cibles d'au moins 44 px, aucun débordement, aucune erreur JavaScript, aucune requête hors du site
E7 table simulée : voie close, formulaire modifié, nouvelle version d'un CERFA, aucun niveau inventé ; table absente, moteur absent : dit
"""
import copy, functools, http.server, json, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
import ou_en_est as o  # noqa: E402


class Muet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muet, directory=str(RACINE))); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/ou-en-est-une-demarche.html"
T = json.loads(o.TABLE.read_text(encoding="utf-8")); V = o.voies(T); PAGE = (RACINE / "ou-en-est-une-demarche.html").read_text(encoding="utf-8"); echecs = 0
TRAVAIL = re.compile(r"à relever|service non lu|lu en entier|même constat|même formulaire|volume non|conditionnelles|SP-R\d|undefined|null|NaN")
plat = lambda s: re.sub(r"\s+", " ", s.replace("\u202f", " ").replace("\xa0", " ")).strip()
TROUVEES = {"subvention association": 1, "créer une association": 2, "permis de construire": 3, "domiciliation": 4, "logement social": 5, "permis de louer": 6, "mdph": 7, "css": 8, "apa": 9, "bourse collège": 10, "instruction en famille": 11,
            "pacs": 12, "acte de naissance": 13, "changer de nom": 14, "inscription liste électorale": 15, "véhicule d'occasion": 16, "titre de séjour": 17, "salarié étranger": 18, "débit de boissons": 19, "dsil": 20, "CERFA 13406": 3, "127984": 1, "mairie de Limoges": 1, "préfecture de la Seine-Saint-Denis": 17, "acte de naissence": 13}
HORS = ["passeport", "carte d'identité", "mariage", "rsa", "permis de conduire", "naturalisation", "permis de démolir", "allocation logement", "dissolution association", "bourse de lycée", "chèque énergie", "cerfa 13404", "retraite"]


def dire(nom, fautes, quoi):
    global echecs; echecs += bool(fautes); print(("OK      " if not fautes else "ÉCHEC   ") + f"{nom} {quoi}" + "".join(f"\n          {x}" for x in fautes[:8]), flush=True)


def ouvrir(nav, large, table=None, bloque=None):
    pg = nav.new_page(viewport={"width": large, "height": 900}); err, dehors = [], []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("request", lambda r: dehors.append(r.url) if "127.0.0.1" not in r.url else None)
    if table is not None: pg.route("**/donnees/ou_en_est.json", lambda r: r.fulfill(status=200 if table else 404, content_type="application/json", body=json.dumps(table)))
    if bloque: pg.route(bloque, lambda r: r.abort())
    pg.goto(URL); pg.wait_for_selector("#demarches .demarche" if table != {} else "#resultat p"); return pg, err, dehors


def lire(pg): return pg.evaluate("()=>[...document.querySelectorAll('#demarches tbody tr')].map(r=>({h:r.querySelector('a.nom').getAttribute('href'),n:r.children[1].querySelector('strong').textContent,t:r.textContent,m:[...r.children[1].querySelectorAll('p')].map(p=>p.textContent).join(' | ')}))")
def chercher(pg, q):
    pg.fill("#q", q); pg.press("#q", "Enter"); pg.wait_for_function("()=>document.querySelector('#toutes')||/n'a pas pu/.test(document.querySelector('#resultat').textContent)", timeout=60000)
    r = pg.evaluate("()=>({t:document.querySelector('#resultat').textContent,corps:!document.querySelector('#corps').hidden,d:[...document.querySelectorAll('#demarches h2')].map(h=>+h.id.slice(1))})"); b = pg.locator("#toutes")
    if b.count(): b.click()
    return r


with sync_playwright() as p:
    nav = p.chromium.launch()
    for large in (1280, 390):
        pg, err, dehors = ouvrir(nav, large); L = lire(pg); f = []
        if len(L) != len(V): f.append(f"{len(L)} lignes, {len(V)} voies")
        for l, v in zip(L, V):
            t = plat(l["t"])
            if plat(l["n"]) != v["affichage"]["niveau"]: f.append(f"{l['h']} : niveau {l['n']}")
            if v.get("territoire") and not (plat(v["territoire"]["nom"]) in t and plat(v["territoire"]["public_vise"]) in t and plat(v["releve"]["titre"]) in t): f.append(f"{l['h']} : titre, lieu ou public absent")
            if v["affichage"]["niveau"] == "Non évalué" and not l["m"]: f.append(f"{l['h']} : « Non évalué » sans motif")
        e = plat(pg.locator("#essentiel").inner_text()); n = sum(v["affichage"]["niveau"] == "Non évalué" for v in V)
        if f"{n} voies sur {len(V)}" not in e or "pas complète" not in e: f.append("l'essentiel : " + e)
        dire("E1", f, f"{large} px : {len(V)} voies, niveaux, lieux, publics et motifs")
        f = []; nombres = lambda: [int(x) for x in pg.locator("#niveaux b").all_inner_texts()]
        tot = [sum(v["affichage"]["niveau"] == k for v in V) for k in o.NIVEAUX]
        if nombres() != tot: f.append(f"niveaux {nombres()} au lieu de {tot}")
        b = pg.locator("#publics button", has_text="Associations"); b.focus(); pg.keyboard.press("Space"); va = [v for d in T["demarches"] if "Associations" in d["public"] for v in d["voies"]]
        if nombres() != [sum(v["affichage"]["niveau"] == k for v in va) for k in o.NIVEAUX] or len(lire(pg)) != len(va): f.append("public Associations")
        pg.locator("#niveaux button").nth(2).focus(); pg.keyboard.press("Enter"); k = sum(v["affichage"]["niveau"] == "Peu ou pas" for v in va)
        if len(lire(pg)) != k or f"{k} voies affichées sur {len(V)}" not in plat(pg.locator("#compte").inner_text()): f.append("niveau et public : " + pg.locator("#compte").inner_text())
        pg.locator("#niveaux button").nth(0).click()
        if "Aucune voie" not in pg.locator("#compte").inner_text(): f.append("filtre vide non dit")
        pg.locator("#niveaux button").nth(0).click(); pg.locator("#publics button").first.click()
        if len(lire(pg)) != len(V): f.append("retour à la liste entière")
        dire("E3", f, f"{large} px : filtres au clavier, nombres")
        mesure = "()=>[...document.querySelectorAll('button,input,a')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<43.5).map(e=>e.outerHTML.slice(0,90)).concat(document.documentElement.scrollWidth>innerWidth?['débordement de '+(document.documentElement.scrollWidth-innerWidth)+' px']:[])"
        f, g, textes = pg.evaluate(mesure), [], [pg.locator("main").inner_text()]; pg.locator("a.nom").nth(3).focus(); pg.keyboard.press("Enter"); pg.wait_for_selector("#fiche:not([hidden])")
        if pg.evaluate("()=>document.activeElement.id") != "titre-fiche": g.append("fiche : titre sans focus")
        pg.locator("#retour").focus(); pg.keyboard.press("Enter")
        if pg.evaluate("()=>document.activeElement.getAttribute('href')") != L[3]["h"]: g.append("retour : la voie ouverte n'a plus le focus")
        for l, v in zip(L, V):
            pg.evaluate("(h)=>{location.hash=h}", l["h"]); pg.wait_for_function("(h)=>location.hash===h&&!document.querySelector('#fiche').hidden&&document.title.length>40", arg=l["h"])
            t = plat(pg.locator("#fiche").inner_text()); textes.append(t); f += pg.evaluate(mesure); q = v["identifiant"] or v["voie"]
            if any(plat(c["libelle"]) not in t or plat(c["source"]) not in t for c in v["champs"]): g.append(f"{q} : champ ou source absent")
            if v["date_lecture"] and not re.search(r"Formulaire lu le \S+ \S+ 20\d\d", t): g.append(f"{q} : date de lecture absente")
            if pg.locator("#fiche a", has_text="Signaler une erreur").get_attribute("href") not in (RACINE / "trouver-sa-demarche-comment.html").read_text(encoding="utf-8"): g.append(f"{q} : autre voie de signalement")
            if v["lien"] and pg.locator(f'#fiche a[href="{v["lien"]}"]').count() != 1: g.append(f"{q} : lien absent")
        if "déduite de l'adresse du service" not in textes[1 + [v["identifiant"] for v in V].index("DN-30015")]: g.append("DN-30015 : commune déduite non dite")
        dire("E5", g, f"{large} px : {len(V)} fiches, clavier, retour")
        f2 = [m[0] + " à l'écran" for m in (TRAVAIL.search(t) for t in textes) if m]
        if large == 1280:
            cles = re.findall(r'"([^"]+)": "', PAGE[PAGE.index("const TEXTES"):PAGE.index("const dit")]); bruts = {x for v in V for x in (v["usage"]["texte"], v["motif"], v["piste"], v["constat"])}
            f2 += [f"texte remplacé qui ne sert plus : {c}" for c in cles if c not in bruts]; dire("E2", [] if TRAVAIL.search("téléchargements à relever") and cles else ["non vu"], "cas faux : un texte de travail est vu")
        dire("E2", f2, f"{large} px : aucun texte de travail")
        dire("E6", f + err + [f"requête : {u}" for u in dehors], f"{large} px : cibles de 44 px, débordement, erreurs, requêtes"); pg.close()

    pg, err, dehors = ouvrir(nav, 1280); f = []
    for q, r in TROUVEES.items():
        x = chercher(pg, q)
        if x["d"] != [r]: f.append(f"« {q} » : {x['d']} au lieu de {r}")
    dire("E4", f, f"{len(TROUVEES)} questions : la démarche relue, et elle seule"); f = []
    for q in HORS:
        x = chercher(pg, q)
        if x["corps"] or "n'a pas encore été relue" not in x["t"]: f.append(f"« {q} » : {x['d']}")
    dire("E4", f + err + dehors, f"{len(HORS)} démarches hors liste : « pas encore relue », jamais une autre démarche")
    dire("E4", [] if chercher(pg, "passeport")["d"] != [13] and pg.evaluate("()=>document.querySelectorAll('#demarches .demarche').length") == 20 else ["non vu"], "cas faux, et retour aux vingt démarches"); pg.close()

    X = copy.deepcopy(T); vx = {v["identifiant"]: v for v in o.voies(X)}
    vx["DN-127984"]["releve"]["etat"] = "close"; vx["DN-20319"]["releve"]["empreinte"] = "x"; vx["CERFA 12156"]["releve"]["empreinte"] = "12156*99"
    for v in vx.values(): v["affichage"] = o.affichage(v)
    pg, err, _ = ouvrir(nav, 1280, X); S = {l["h"]: (plat(l["n"]), plat(l["m"])) for l in lire(pg)}; f = list(err)
    for h, n, m in (("#voie-DN-127984", "Peu ou pas", "Close"), ("#voie-DN-20319", "Non évalué", "Le formulaire a changé depuis sa lecture."), ("#voie-CERFA-12156", "Peu ou pas", "Nouvelle version, constat à relire")):
        if S[h][0] != n or m not in S[h][1]: f.append(f"{h} : {S[h]}")
    pg.evaluate("()=>{location.hash='#voie-DN-127984'}"); pg.wait_for_selector("#fiche:not([hidden])")
    if "Voir la démarche close" not in pg.locator("#fiche").inner_text(): f.append("voie close proposée comme ouverte")
    pg.close(); pg, _, _ = ouvrir(nav, 1280, {})
    if "n'ont pas pu se charger" not in pg.locator("#resultat").inner_text(): f.append("table absente : non dit")
    pg.close(); pg, _, _ = ouvrir(nav, 1280, None, "**/moteur.js"); x = chercher(pg, "pacs")
    if "n'a pas pu se charger" not in x["t"] or not x["corps"] or len(x["d"]) != 20: f.append("moteur absent : non dit")
    dire("E7", f, "voie close, formulaire ou CERFA modifié, table ou moteur absents"); nav.close()
sys.exit(1 if echecs else 0)
