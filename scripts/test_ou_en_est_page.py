#!/usr/bin/env python3
"""Page « Où en est une démarche ? » dans un navigateur (Playwright, 1280 et 390 px). Aucune requête hors du site, sauf clic.

E1 toutes les voies de donnees/ou_en_est.json affichées, avec leur niveau ; lieu et public sur la ligne ; « Non évalué » avec son motif
E2 aucun texte de travail à l'écran, liste et fiches ; chaque texte remplacé par la page sert encore ; cas faux
E3 filtres niveau et public au clavier : les nombres suivent
E4 recherche par le moteur de DÉMAT'IA : démarches relues trouvées, les autres « pas encore relue » avec le lien ; cas faux
E5 fiche de chaque voie : champs, source, date, signalement ; ouverture et retour au clavier, lien direct
E6 cibles d'au moins 44 px, aucun débordement, aucune erreur JavaScript, aucune requête hors du site
E8 encart d'urgence de DÉMAT'IA : chaque question de test_urgence.py a le sien (ou aucun), en premier, jamais « pas encore relue » ;
   question absente de l'adresse, de l'historique et des requêtes ; « Quitter » ; fichiers absents ; styles identiques ; cas faux
E9 aucun texte n'en chevauche un autre, liste et fiches ; cas faux : l'ancien style du titre de voie est vu
E10 téléphone : démarches repliées (intitulé, voies, niveaux), un appui ouvre ; recherche et filtre ouvrent ; ordinateur : rien de replié
E7 table simulée : voie close, formulaire modifié, nouvelle version d'un CERFA, aucun niveau inventé ; table absente, moteur absent : dit
"""
import copy, functools, http.server, json, re, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "scripts"), str(RACINE / "scripts/assistant")]
import ou_en_est as o  # noqa: E402
import test_urgence as tu  # noqa: E402  (ses questions et ses encarts attendus)


class Muet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Muet, directory=str(RACINE))); threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{srv.server_port}/ou-en-est-une-demarche.html"
T = json.loads(o.TABLE.read_text(encoding="utf-8")); V = o.voies(T); PAGE = (RACINE / "ou-en-est-une-demarche.html").read_text(encoding="utf-8"); echecs = 0
TRAVAIL = re.compile(r"à relever|service non lu|lu en entier|même constat|même formulaire|volume non|conditionnelles|SP-R\d|undefined|null|NaN")
plat = lambda s: re.sub(r"\s+", " ", s.replace("\u202f", " ").replace("\xa0", " ")).strip()
TROUVEES = {"subvention association": 1, "créer une association": 2, "permis de construire": 3, "domiciliation": 4, "logement social": 5, "permis de louer": 6, "mdph": 7, "css": 8, "apa": 9, "bourse collège": 10, "instruction en famille": 11,
            "pacs": 12, "acte de naissance": 13, "changer de nom": 14, "inscription liste électorale": 15, "véhicule d'occasion": 16, "titre de séjour": 17, "salarié étranger": 18, "débit de boissons": 19, "dsil": 20, "carte grise": 16, "voter": 15, "ouvrir un bar": 19, "bar": 19, "CERFA 13406": 3, "127984": 1, "mairie de Limoges": 1, "préfecture de la Seine-Saint-Denis": 17, "acte de naissence": 13}
HORS = ["passeport", "carte d'identité", "mariage", "rsa", "permis de conduire", "naturalisation", "permis de démolir", "allocation logement", "dissolution association", "bourse de lycée", "chèque énergie", "cerfa 13404", "retraite"]


def dire(nom, fautes, quoi):
    global echecs; echecs += bool(fautes); print(("OK      " if not fautes else "ÉCHEC   ") + f"{nom} {quoi}" + "".join(f"\n          {x}" for x in fautes[:8]), flush=True)


def ouvrir(nav, large, table=None, bloque=None):
    pg = nav.new_page(viewport={"width": large, "height": 900}); err, dehors = [], []
    pg.on("pageerror", lambda e: err.append(str(e))); pg.on("request", lambda r: dehors.append(r.url) if "127.0.0.1" not in r.url else None)
    if table is not None: pg.route("**/donnees/ou_en_est.json", lambda r: r.fulfill(status=200 if table else 404, content_type="application/json", body=json.dumps(table)))
    if bloque: pg.route(bloque, lambda r: r.abort())
    pg.goto(URL); pg.wait_for_selector("#demarches .demarche" if table != {} else "#resultat p"); return pg, err, dehors


CHEVAUCHE = """()=>{const out=[],zone=[...document.querySelectorAll('#demarches tbody tr, #demarches .tete, #fiche, #vue-liste>.carte, #essentiel, #urgence')].filter(e=>e.offsetParent);
  for(const z of zone){const R=[],w=document.createTreeWalker(z,NodeFilter.SHOW_TEXT);while(w.nextNode()){const n=w.currentNode,p=n.parentElement;if(!n.data.trim()||!p.offsetParent||p.closest('thead'))continue;
      const r=document.createRange();r.selectNodeContents(n);for(const c of r.getClientRects())if(c.width>1)R.push([c,p,n.data.trim().slice(0,40)])}
    for(let i=0;i<R.length;i++)for(let j=i+1;j<R.length;j++){const[a,p,s]=R[i],[b,q,t]=R[j];if(p===q)continue;
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)out.push(s+' / '+t)}
    for(const e of z.querySelectorAll('p,div,table,h1,h2,h3,ul')){const v=e.previousElementSibling;if(!v||!e.offsetParent||!v.offsetParent)continue;const a=v.getBoundingClientRect(),b=e.getBoundingClientRect();
      if(Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)out.push(v.textContent.slice(0,40)+' / '+e.textContent.slice(0,40))}}
  return out}"""
def deplier(pg):
    pg.evaluate("()=>document.querySelectorAll('.plier[aria-expanded=\"false\"]').forEach(b=>b.click())")
def lire(pg): return pg.evaluate("()=>[...document.querySelectorAll('#demarches tbody tr')].map(r=>({h:r.querySelector('a.nom').getAttribute('href'),n:r.children[1].querySelector('strong').textContent,t:r.textContent,m:[...r.children[1].querySelectorAll('p')].map(p=>p.textContent).join(' | ')}))")
def chercher(pg, q, garder=False):
    pg.fill("#q", q); pg.press("#q", "Enter"); pg.wait_for_function("()=>document.querySelector('#toutes')||/n'a pas pu/.test(document.querySelector('#resultat').textContent)", timeout=60000)
    r = pg.evaluate("()=>({t:document.querySelector('#resultat').textContent,corps:!document.querySelector('#corps').hidden,d:[...document.querySelectorAll('#demarches h2')].map(h=>+h.id.slice(1))})"); b = pg.locator("#toutes")
    if b.count() and not garder: b.click()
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
        f = []; b = pg.locator(".plier")
        if large == 1280: f += ["démarche repliée sur ordinateur"] * (b.count() > 0 or pg.locator("#demarches table:visible").count() != 20)
        else:
            if b.count() != 20 or pg.locator("#demarches table:visible").count(): f.append("à l'ouverture, toutes les démarches ne sont pas repliées")
            for k, d in enumerate(T["demarches"]):
                t = plat(b.nth(k).inner_text()); nv = [f"{n} « {x} »" for x in o.NIVEAUX if (n := sum(v["affichage"]["niveau"] == x for v in d["voies"]))]
                if plat(d["demarche"]) not in t or not re.search(rf"\b{len(d['voies'])} voies?\b", t) or any(x not in t for x in nv): f.append(f"{d['rang']} : {t}")
            f += pg.evaluate("()=>[...document.querySelectorAll('.plier')].filter(e=>e.getBoundingClientRect().height<44).map(e=>'cible : '+e.textContent)")
            b.nth(0).focus(); pg.keyboard.press("Enter")
            if b.nth(0).get_attribute("aria-expanded") != "true" or pg.locator("#demarches table:visible").count() != 1: f.append("un appui n'ouvre pas la démarche")
            pg.keyboard.press("Enter")
            if pg.locator("#demarches table:visible").count(): f.append("un second appui ne la referme pas")
            pg.locator("#niveaux button").nth(1).click(); n = len({v["voie"] for v in V if v["affichage"]["niveau"] == "En partie"})
            if pg.locator("#demarches tbody tr:visible").count() != n: f.append("un filtre n'ouvre pas les démarches trouvées")
            pg.locator("#niveaux button").nth(1).click()
            if pg.locator("#demarches table:visible").count(): f.append("filtre retiré : démarches restées ouvertes")
            if chercher(pg, "pacs", garder=True)["d"] != [12] or pg.locator("#demarches table:visible").count() != 1: f.append("une recherche n'ouvre pas la démarche trouvée")
            pg.click("#toutes"); deplier(pg)
        dire("E10", f, f"{large} px : " + ("rien de replié" if large == 1280 else "démarches repliées, appui, filtre, recherche"))
        g = pg.evaluate(CHEVAUCHE); s = pg.add_style_tag(content=".t .nom{display:inline-flex!important;margin:-11px 0 -6px!important;padding:0!important}"); vu = pg.evaluate(CHEVAUCHE); s.evaluate("(e)=>e.remove()")
        dire("E9", g, f"{large} px : aucun chevauchement dans la liste"); dire("E9", [] if vu else ["non vu"], f"{large} px, cas faux : l'ancien style du titre est vu ({len(vu)} chevauchements)")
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
        deplier(pg); dire("E3", f, f"{large} px : filtres au clavier, nombres")
        mesure = "()=>[...document.querySelectorAll('button,input,a')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<43.5).map(e=>e.outerHTML.slice(0,90)).concat(document.documentElement.scrollWidth>innerWidth?['débordement de '+(document.documentElement.scrollWidth-innerWidth)+' px']:[])"
        f, g, textes = pg.evaluate(mesure), [], [pg.locator("main").inner_text()]; pg.locator("a.nom").nth(3).focus(); pg.keyboard.press("Enter"); pg.wait_for_selector("#fiche:not([hidden])")
        if pg.evaluate("()=>document.activeElement.id") != "titre-fiche": g.append("fiche : titre sans focus")
        pg.locator("#retour").focus(); pg.keyboard.press("Enter")
        if pg.evaluate("()=>document.activeElement.getAttribute('href')") != L[3]["h"]: g.append("retour : la voie ouverte n'a plus le focus")
        for l, v in zip(L, V):
            pg.evaluate("(h)=>{location.hash=h}", l["h"]); pg.wait_for_function("(h)=>location.hash===h&&!document.querySelector('#fiche').hidden&&document.title.length>40", arg=l["h"])
            t = plat(pg.locator("#fiche").inner_text()); textes.append(t); f += pg.evaluate(mesure); g += [f"chevauchement : {x}" for x in pg.evaluate(CHEVAUCHE)]; q = v["identifiant"] or v["voie"]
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

    # E8 : mêmes questions que test_urgence.py ; (question, titre, numéros), ou titre vide : aucun encart
    N8 = tu.URG["numero_seul"]["numeros"]; P8 = tu.P_ENF; f8 = []
    Q8 = [(q, *(tu.attendu(s)[:2] if s else ("", []))) for _, q, s in tu.PHRASES] + [(q, P8[p[0]]["titre"] if p else "", ["17", "116000"] if p else []) for q, p in tu.ENFANT] + [(q, N8[n]["titre"] if n else "", [n] if n else []) for q, n in tu.NUMEROS]
    LIRE8 = """()=>{const u=document.querySelector('#urgence'),r=document.querySelector('#resultat'),f=document.querySelector('#recherche');return{vu:!u.hidden&&u.offsetHeight>0,t:u.querySelector('h2')?.textContent||'',n:[...u.querySelectorAll('.urg-num')].map(a=>a.getAttribute('href').replace(/^(tel|sms):/,'')),
      h:[...u.querySelectorAll('.urg-num,#urg-quitter,.urg-traces,#urg-lieux-ouvrir')].filter(x=>x.offsetHeight).map(x=>x.getBoundingClientRect().height),bas:u.querySelector('.urg-num')?.getBoundingClientRect().bottom,sous:f.nextElementSibling===u,relue:/pas encore été relue/.test(r.textContent),corps:!document.querySelector('#corps').hidden,
      d:document.documentElement.scrollWidth-innerWidth,a:decodeURIComponent(location.pathname+location.search+location.hash)+document.title+JSON.stringify(history.state)+JSON.stringify({...localStorage,...sessionStorage})}}"""
    def demander(pg, q):
        pg.evaluate("(q)=>{document.querySelector('#resultat').innerHTML='';document.querySelector('#q').value=q;document.querySelector('#recherche').requestSubmit()}", q); pg.wait_for_selector("#toutes", timeout=60000); return pg.evaluate(LIRE8)
    for large, haut in ((1280, 900), (390, 664)):
        pg, err, dehors = ouvrir(nav, large); pg.set_viewport_size({"width": large, "height": haut}); f = []; envois = []; pg.on("request", lambda r: envois.append(r.url)); long = pg.evaluate("()=>history.length")
        for q, titre, ns in Q8 if large == 1280 else [x for x in Q8 if x[1]]:
            r = demander(pg, q)
            if r["vu"] != bool(titre): f.append(f"« {q} » : encart {r['vu']}"); continue
            if not titre: continue
            if plat(r["t"]) != plat(titre) or [re.sub(r"\D", "", x) or x for x in r["n"] if not x.startswith("http")] != [x for x in ns if x.isdigit()]: f.append(f"« {q} » : {r['t']} {r['n']} au lieu de {titre} {ns}")
            if r["relue"] or r["corps"] or not r["sous"]: f.append(f"« {q} » : encart pas seul en premier ({r['relue']}, {r['corps']}, {r['sous']})")
            if min(r["h"]) < 43.5 or r["d"] > 0 or r["bas"] > haut or q in r["a"]: f.append(f"« {q} » : cibles {min(r['h'])}, débordement {r['d']}, premier numéro à {r['bas']}, adresse ou stockage {q in r['a']}")
        demander(pg, "mon mari me frappe"); f += pg.evaluate(CHEVAUCHE)
        if pg.evaluate("()=>history.length") != long or any("frappe" in u for u in envois): f.append("la question laisse une trace")
        if pg.locator("#urg-lieux-ouvrir").get_attribute("href") != "trouver-sa-demarche.html#numeros-utiles": f.append("lieux d'aide : bouton sans effet")
        pg.evaluate("()=>{window.__urgenceQuitter=(u)=>{window.__u=[u,document.querySelector('#q').value,document.querySelector('#urgence').innerHTML,document.title]}}"); pg.click("#urg-quitter")
        if pg.evaluate("()=>window.__u") != [tu.URG["quitter"], "", "", ""]: f.append(f"« Quitter cette page » : {pg.evaluate('()=>window.__u')}")
        dire("E8", f + err + dehors, f"{large} px : {len(Q8) if large == 1280 else sum(bool(x[1]) for x in Q8)} questions de test_urgence.py, encart attendu en premier, ou aucun ; aucune trace")
        r = demander(pg, "mon passeport"); dire("E8", [] if not r["vu"] and r["relue"] else ["non vu"], f"{large} px, cas faux : sans violence, pas d'encart et « pas encore relue »"); pg.close()
    f = []
    for coupe in ("**/urgence.js", "**/urgences.json"):
        pg, _, _ = ouvrir(nav, 390, None, coupe); x = chercher(pg, "mon mari me frappe")
        if "relue." in x["t"] or "n'a pas pu se charger" not in x["t"] or "DÉMAT'IA" not in x["t"]: f.append(f"{coupe} absent : {x['t']}")
        pg.close()
    dire("E8", f, "encart impossible à charger : dit, avec le lien vers DÉMAT'IA, jamais « pas encore relue »")
    DEM = set((RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8").split("\n")); css = [l for l in PAGE[PAGE.index("/* Encart d'urgence"):PAGE.index(".urgence:focus")].split("\n")[1:] if l]
    dire("E8", [l[:80] for l in css if l not in DEM] + [] if len(css) > 15 else ["styles absents"], "styles de l'encart identiques à ceux de DÉMAT'IA")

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
