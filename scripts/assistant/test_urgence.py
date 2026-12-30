#!/usr/bin/env python3
"""Encarts d'urgence (violences) de « Où faire sa démarche ? », dans Chromium (consigne violences, décisions de l'éditeur du
25 décembre 2026).

    python3 scripts/assistant/test_urgence.py

Phrases : scripts/assistant/phrases_urgence.json (encart attendu pour chacune, « » : aucun). Données : urgences.json.
- U1 chaque phrase : l'encart attendu (titre, numéros dans l'ordre, fiches de la ligne de source), ou aucun ; l'encart est le
  premier bloc de la réponse, sous la question ; liens tel:, sms: ou https:, de 44 px au moins ; typographie (espace
  insécable avant « ? » et dans les guillemets) ; aucune erreur JavaScript ;
- U2 mise en page : à 1280 px, deux colonnes de même largeur ; à 390 × 664 px, « Quitter cette page » en haut, le premier
  numéro visible sans défiler, « Effacer mes traces » sous les numéros ;
- U3 traces : la question n'est ni dans l'adresse, ni dans l'historique (longueur inchangée), ni dans localStorage,
  sessionStorage, IndexedDB, les cookies ou le titre, ni dans aucune requête ; champs de la question en autocomplete="off" ;
  cas faux : une page qui écrit la question dans le fragment de l'adresse est vue ;
- U4 version avec assistant (même page, assistant simulé) : pour chaque phrase qui appelle un encart, rien n'est envoyé ;
  la ligne et le bouton « Poser la question à l'assistant » s'affichent ; le clic envoie la question, une fois ; une
  question suivante qui appelle un encart n'est pas envoyée ; cas faux : une question sans encart est envoyée tout de suite ;
- U5 « Quitter cette page » : question et réponse vidées avant de partir, location.replace vers le site neutre, historique
  de même longueur, « Précédent » ne ramène pas à la page ;
- U6 sources : chaque numéro, libellé et horaire de urgences.json est porté par un lieu de sa fiche dans contacts_sp.json
  (« Où s'adresser » ou « Qui peut m'aider ») ; titres des fiches = index ; cas faux : le 3919 retiré de SP-F12544, le
  contrôle échoue et l'encart, servi avec ces contacts, garde le 3919 ;
- U8 sous un encart : ni « Pour vous orienter : vous êtes… » ni les exemples de questions ; la commune et les résultats
  restent ; cas faux : sans encart, « Pour vous orienter » s'affiche et le contrôle le voit ;
- U9 aucun recul : toute phrase de victime reconnue par une version précédente de la liste (urgences_precedentes.json)
  l'est encore ; phrases : celles du contrôle qui attendent un encart, et des phrases construites sur chaque expression
  des listes précédentes (« mon mari … », « mon mari me … », « je me fais … par mon mari », « ma mère … », l'expression
  seule) ; sauf les phrases que l'éditeur a déclarées sans encart (phrases_urgence.json, retraits_decides) ; cas faux : « taper » et « coups » retirés, le recul
  est vu ;
- U10 filet de sécurité : le lien « Victime ou témoin de violences ? » est sous une réponse sans encart et dans « Comment ça
  marche », et n'est pas sur l'accueil (décision de l'éditeur du 27 décembre 2026)
  (44 px, couleur des liens, jamais celle de l'alerte) ; il ouvre l'encart « filet » (doute, plus le 119 et le 3919, fiches
  sources nommées) ; dans la version avec assistant, rien n'est envoyé ; cas faux : sous une réponse à encart, le lien
  n'est pas affiché ;
- U11 horaires : « 15 h à 20 h 30 », « 9h à 20h » et « 24h/24 » tiennent sur une ligne dans tous les encarts, de 200 à 420 px de
  large ; cas faux : avec des espaces ordinaires, la coupure est vue ;
- U12 bloc « enfant » (consigne « deuil », 26 décembre 2026) : « j'ai perdu mon enfant », « mon bébé », « mon fils a disparu » :
  titres et ordre validés, 17 et 116 000 en liens tel: de 44 px au moins, fiches, aucune autre carte, le lien « Victime ou
  témoin » gardé ; numéro et horaires du 116 000 portés par contacts_sp.json pour SP-F10385, titres = index ; rien n'est
  envoyé à l'assistant sans clic ; cas faux : « la carte d'identité de mon fils », « la garde de mon enfant » n'ont pas de bloc ;
- U13 numéro d'urgence ou d'écoute saisi seul (décision de l'éditeur du 27 décembre 2026) : 15, 17, 18, 112, 114, 115, 119, 3018,
  3114, 3919, 116 000, 116 006, avec ou sans espaces, avec un article : le service et son lien d'appel (SMS pour le 114), sans aucune carte ;
  libellés et notes portés par la fiche citée (contacts_sp.json) ; rien n'est envoyé à l'assistant ; cas faux : « cerfa 11511 »,
  « démarche 119 », « 17 ans », « 2042 » ne sont pas des appels d'urgence ; un lieu retiré de la fiche est vu ;
  « démarche 116000 » et « DN-116000 » mènent à la démarche 116000 ; le 15, sans lieu dans SP-F33954, est porté par le résumé de
  la fiche (index.json) et par son corps, relu dans l'export DILA (NON VÉRIFIÉ s'il est absent, comme dans la CI) ;
- U7 cas faux de la reconnaissance : « frappe » retiré de la liste, des phrases perdent leur encart et U1 le verrait.
Contrôle permanent : il ne change pas avec le moteur.
"""
import functools, html, http.server, json, re, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
URG = json.loads((D / "urgences.json").read_text(encoding="utf-8"))
_PREC = json.loads((Path(__file__).with_name("urgences_precedentes.json")).read_text(encoding="utf-8"))
PRECEDENTES, RETRAITS = _PREC["versions"], [x["phrase"] for x in _PREC.get("retraits_decides", [])]
P_ENF = URG["enfant_perdu"]
# U12 : (question, parties attendues) ; None : aucun bloc.
ENFANT = [("j'ai perdu mon enfant", ["chercher", "deces"]), ("j'ai perdu mon fils", ["chercher", "deces"]), ("j'ai perdu ma fille", ["chercher", "deces"]),
          ("j'ai perdu mon bébé", ["deces_bebe", "chercher"]), ("mon fils a disparu", ["chercher"]), ("je ne retrouve pas mon enfant", ["chercher"]),
          ("ma fille de 12 ans n'est pas rentrée", ["chercher"]),
          ("j'ai perdu la garde de mon enfant", None), ("j'ai perdu la carte d'identité de mon fils", None), ("mon fils a perdu son passeport", None),
          ("l'acte de naissance de ma fille a disparu", None), ("je cherche une crèche pour mon enfant", None), ("mon mari a disparu", None),
          ("j'ai perdu mon père", None), ("mon enfant est mort", None)]
SEUL = URG["numero_seul"]
# U13 : (question, numéro attendu) ; "" : ce n'est pas un appel.
NUMEROS = [(n, n) for n in SEUL["numeros"]] + [("39 19", "3919"), ("le 3919", "3919"), ("31 14", "3114"), ("le 31 14", "3114"), ("116 006", "116006"), ("le 116 006", "116006"),
           ("116 000", "116000"), ("le 116 000", "116000"), ("30 18", "3018"), ("le 3018", "3018"),
           ("Le 17", "17"), ("appeler le 15", "15"), ("numéro 119", "119"), ("3919 ?", "3919"),
           ("cerfa 11511", ""), ("démarche 119", ""), ("démarche 116000", ""), ("DN-116000", ""), ("116 117", ""), ("DN-119", ""), ("cerfa 11519", ""), ("17 ans", ""), ("article 17", ""), ("2042", ""), ("11163", ""), ("15000", ""), ("39190", "")]
LIRE_ENF = """() => { const u = document.getElementById('urgence'), vis = (i) => { const e = document.getElementById(i); return !!e && !e.hidden && e.getClientRects().length > 0; };
  return { vu: !u.hidden && u.classList.contains('perdu'), titres: [...u.querySelectorAll('h2')].map((h) => h.textContent), texte: u.innerText,
    nums: [...u.querySelectorAll('.urg-num')].map((a) => [a.getAttribute('href'), Math.round(a.getBoundingClientRect().height)]),
    fiches: [...u.querySelectorAll('.perdu-partie')].map((d) => [...d.querySelectorAll('[data-fiche]')].map((a) => a.dataset.fiche)),
    autres: ['carte-demarche', 'carte-possibles', 'carte-aussi', 'carte-comprendre', 'rep-autrement', 'autres'].filter(vis), filet: vis('urg-filet-rep'),
    debord: document.documentElement.scrollWidth - innerWidth, envois: (window.__envois || []).length, bouton: !!document.getElementById('urg-ia-go') }; }"""
PHRASES = json.loads((Path(__file__).with_name("phrases_urgence.json")).read_text(encoding="utf-8"))["phrases"]
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def attendu(sit):
    """(titre, numéros, fiches) que l'encart de la situation doit montrer."""
    E = URG["encarts"][sit]
    bs = E["danger"] + E["parler"]
    fiches = [E["fiche"]] + [b["fiche"] for b in bs]
    return E["titre"], [b["n"] for b in bs], [f for i, f in enumerate(fiches) if f not in fiches[:i]]


def corpus_recul(R):
    """Phrases construites sur les expressions d'une liste précédente."""
    out = set()
    for k in ("violence", "viol", "couple_direct", "homme_direct", "enfant_direct", "doute_direct", "toucher", "age_direct", "violence_relation"):
        for x in R.get(k, []):
            out.add(x)
            if k in ("violence", "violence_relation", "toucher"):
                out |= {f"mon mari {x}", f"ma mere {x}", f"mon copain {x}"}
                if not x.startswith(("me ", "m ")): out |= {f"mon mari me {x}", f"je me fais {x} par mon mari"}
    return sorted(out)


def plat(s): return " ".join(str(s).replace(" ", " ").split()).lower()


def sources(contacts):
    """Écarts : (encart, numéro, fiche, preuve absente)."""
    L, out = contacts["lieux"], []
    for sit, E in URG["encarts"].items():
        for b in E["danger"] + E["parler"]:
            lieux = [L[i] for k in ("fiches", "aide") for i in contacts.get(k, {}).get(b["fiche"], [])]
            textes = [plat(json.dumps(l, ensure_ascii=False)) for l in lieux]
            for p in b["preuves"]:
                if not any(plat(p) in t for t in textes): out.append((sit, b["n"], b["fiche"], p))
    return out


LIRE = """() => { const u = document.getElementById('urgence'), v = document.getElementById('vue-reponse');
  const blocs = [...v.children].filter((e) => !e.hidden && e.offsetHeight > 0 && e.id !== 'titre-reponse').map((e) => e.id || e.className);
  const orient = (document.getElementById('rep-choix').textContent || '').includes('Pour vous orienter'),
        exemples = !document.getElementById('rep-autrement').hidden && document.getElementById('rep-autrement').offsetHeight > 0;
  if (u.hidden) return {vu: false, blocs, orient, exemples};
  const liens = [...u.querySelectorAll('a.urg-num')];
  return {vu: true, blocs, orient, exemples, titre: u.querySelector('h2').textContent, ns: liens.map((a) => a.dataset.n),
    hrefs: liens.map((a) => a.getAttribute('href')), h: Math.min(...[...u.querySelectorAll('a.urg-num, #urg-quitter, a.urg-traces')].filter((x) => x.offsetHeight).map((x) => x.getBoundingClientRect().height)),
    fiches: [...u.querySelectorAll('.urg-source a[data-fiche]')].map((a) => a.dataset.fiche), texte: u.textContent}; }"""
# Horaires de chaque encart, relus à chaque largeur : un horaire sur deux lignes a des rectangles de hauteurs différentes.
HORAIRES = r"""(ordinaires) => { const u = document.getElementById('urgence-accueil'), vus = new Set(), coupes = new Set(); u.hidden = false;
  for (const sit of Object.keys(Urgence.donnees().encarts)) { u.innerHTML = Urgence.html(sit);
    for (const n of u.querySelectorAll('.urg-note')) { if (ordinaires) n.textContent = n.textContent.replace(/\u00a0/g, ' ');
      const t = n.firstChild, re = /\d{1,2}\s?h(?:\s\d{2})?\sà\s\d{1,2}\s?h(?:\s\d{2})?|24h\/24/g; let m;
      while ((m = re.exec(t.data))) { const nom = m[0].replace(/\s/g, ' '), r = document.createRange(); vus.add(nom); r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length);
        for (let w = 200; w <= 420; w += 4) { u.style.width = w + 'px'; if (new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size > 1) coupes.add(nom + ' à ' + w + ' px (' + sit + ')'); } } } }
  u.style.width = ''; return {vus: [...vus], coupes: [...coupes]}; }"""
CHERCHER = """(q) => { document.getElementById('q').value = q; document.getElementById('f').requestSubmit(); }"""


def main():
    from playwright.sync_api import sync_playwright

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass

    class Srv(http.server.ThreadingHTTPServer):
        def handle_error(self, *a): pass
    srv = Srv(("127.0.0.1", 0), functools.partial(H, directory=str(RACINE)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/"
    contacts = json.loads((D / "contacts_sp.json").read_text(encoding="utf-8"))
    NEUTRE = URG["quitter"]

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def ouvrir(w=1280, h=900, init=None, contacts_sp=None, requetes=None):
            ctx = nav.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page(); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:160]))
            if init: pg.add_init_script(init)
            def route(r):
                u = r.request.url
                if requetes is not None: requetes.append(u)
                if u.startswith(NEUTRE): return r.fulfill(status=200, content_type="text/html", body="<!doctype html><title>neutre</title>")
                if not u.startswith(base): return r.fulfill(status=200, content_type="application/json", body="[]")
                if contacts_sp is not None and u.split("?")[0].endswith("/contacts_sp.json"):
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps(contacts_sp, ensure_ascii=False))
                return r.continue_()
            pg.route("**/*", route)
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            return ctx, pg, err

        # U1
        ctx, pg, err = ouvrir()
        ecarts, cibles, typo, ordre, tel, dessous, temoin = [], [], [], [], [], [], []
        for cat, q, sit in PHRASES:
            pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250)
            r = pg.evaluate(LIRE)
            if not sit:
                if r["vu"]: ecarts.append(f"« {q} » : encart affiché à tort ({r['titre']})")
                if r["orient"]: temoin.append(q)
                continue
            if not r["vu"]: ecarts.append(f"« {q} » : encart manquant (attendu {sit})"); continue
            t, ns, fs = attendu(sit)
            if plat(r["titre"]) != plat(t) or r["ns"] != ns or r["fiches"] != fs:
                ecarts.append(f"« {q} » : {r['titre']} {r['ns']} {r['fiches']} au lieu de {sit} {ns} {fs}")
            if r["blocs"][:2] != ["fil", "urgence"]: ordre.append(f"« {q} » : {r['blocs'][:3]}")
            if r["h"] < 44: cibles.append(f"« {q} » : {r['h']} px")
            if r["orient"] or r["exemples"]: dessous.append(f"« {q} » : orientation {r['orient']}, exemples {r['exemples']}")
            if not all(re.match(r"^(tel:|sms:|https://)", h) for h in r["hrefs"]): tel.append(f"« {q} » : {r['hrefs']}")
            if re.search(r" [?!:;]|« | »", r["texte"]): typo.append(f"« {q} »")
        n_enc = sum(1 for x in PHRASES if x[2]); n_sans = len(PHRASES) - n_enc
        verifie(f"U1 {n_enc} phrases à encart et {n_sans} sans rapport : encart attendu, ou aucun", not ecarts, " ; ".join(ecarts[:8]))
        verifie("U1 l'encart est le premier bloc de la réponse, sous la question", not ordre, " ; ".join(ordre[:4]))
        verifie("U1 liens tel:, sms: ou https:, et cibles de 44 px au moins", not tel and not cibles, " ; ".join((tel + cibles)[:4]))
        verifie("U1 typographie : espace insécable avant « ? » et à l'intérieur des guillemets", not typo, " ; ".join(typo[:4]))
        verifie("U8 sous un encart : ni « Pour vous orienter : vous êtes… » ni les exemples de questions", not dessous, " ; ".join(dessous[:4]))
        verifie("U8 cas faux : sans encart, « Pour vous orienter » s'affiche (le contrôle le voit)", len(temoin) >= 1, str(temoin[:2]))
        verifie("U1 aucune erreur JavaScript", not err, " ; ".join(err[:2]))

        # U7 (même page : la liste de l'éditeur sans « frappe »)
        perdues = pg.evaluate("""(P) => { const R = JSON.parse(JSON.stringify(Urgence.donnees().reconnaissance));
          R.violence = R.violence.filter((x) => x !== 'frappe');
          return P.filter(([c, q, s]) => s && Urgence.situation(q, R) !== s).map((x) => x[1]); }""", PHRASES)
        verifie("U7 cas faux : « frappe » retiré de la liste, des phrases perdent leur encart (U1 les verrait)", len(perdues) >= 1, str(perdues))
        sans_encart = [q for c, q, e in PHRASES if not e] + RETRAITS   # phrases sans encart décidées par l'éditeur
        victimes = [q for c, q, e in PHRASES if e]
        RECUL = """([V, P, exempt, R]) => { const ex = new Set(exempt.map((q) => Urgence.norm(q))); const out = [];
          for (const v of V) for (const q of P.concat(v.corpus)) { if (ex.has(Urgence.norm(q))) continue;
            if (Urgence.situation(q, v.reconnaissance) && !Urgence.situation(q, R || undefined)) out.push(v.version + " : " + q); }
          return out; }"""
        V = [{"version": v["version"], "reconnaissance": v["reconnaissance"], "corpus": corpus_recul(v["reconnaissance"])} for v in PRECEDENTES]
        recul = pg.evaluate(RECUL, [V, victimes, sans_encart, None])
        verifie(f"U9 aucun recul : {sum(len(v['corpus']) for v in V) + len(victimes) * len(V)} phrases reconnues par les {len(V)} versions précédentes de la liste le restent",
                not recul, " ; ".join(recul[:6]) + (f" … ({len(recul)})" if len(recul) > 6 else ""))
        R_faux = pg.evaluate("() => { const R = JSON.parse(JSON.stringify(Urgence.donnees().reconnaissance)); R.violence = R.violence.filter((x) => !['taper', 'tape', 'coups', 'des coups', 'de coups'].includes(x)); return R; }")
        recul_f = pg.evaluate(RECUL, [V, victimes, sans_encart, R_faux])
        verifie("U9 cas faux : « taper » et « coups » retirés de la liste, le recul est vu", len(recul_f) >= 1, str(recul_f[:3]))
        ctx.close()

        # U2
        lignes = []
        for sit in ("couple", "famille", "enfant", "viol", "doute"):
            q = next(x[1] for x in PHRASES if x[2] == sit)
            ctx, pg, _ = ouvrir(1280, 900); pg.evaluate(CHERCHER, q); pg.wait_for_timeout(300)
            cols = pg.evaluate("() => getComputedStyle(document.querySelector('#urgence .urg-parties')).gridTemplateColumns.split(' ')")
            ctx.close()
            ctx, pg, _ = ouvrir(390, 664); pg.evaluate(CHERCHER, q); pg.wait_for_timeout(300)
            m = pg.evaluate("""() => { const u = document.getElementById('urgence'), a = u.querySelector('a.urg-num').getBoundingClientRect(),
              b = document.getElementById('urg-quitter').getBoundingClientRect(), hb = u.querySelector('.urg-traces-bas'), hh = u.querySelector('.urg-traces-haut');
              const dernier = [...u.querySelectorAll('a.urg-num')].pop().getBoundingClientRect();
              return {premier: Math.round(a.bottom), quitter: Math.round(b.top), sousQuitter: b.bottom <= a.top, traces: hb.offsetHeight > 0 && hh.offsetHeight === 0 && hb.getBoundingClientRect().top >= dernier.bottom,
                      deborde: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1}; }""")
            ctx.close()
            ok = len(cols) == 2 and abs(float(cols[0][:-2]) - float(cols[1][:-2])) < 1 and m["premier"] <= 664 and m["sousQuitter"] and m["traces"] and not m["deborde"]
            if not ok: lignes.append(f"{sit} : colonnes {cols}, 390 px {m}")
        verifie("U2 1280 px : deux colonnes égales ; 390 × 664 px : « Quitter » en haut, premier numéro visible sans défiler, « Effacer mes traces » sous les numéros",
                not lignes, " ; ".join(lignes))

        # U3
        def traces(init=None):
            trouve = []
            for q in ("mon mari me frappe", "j'ai été violée", "mon père me maltraite", "on me menace", "ma voisine se fait frapper"):
                req = []
                ctx, pg, _ = ouvrir(init=init, requetes=req)
                h0, n0 = pg.evaluate("window.history.length"), len(req)
                pg.fill("#q", q); pg.press("#q", "Enter"); pg.wait_for_timeout(1500)
                s = pg.evaluate("""async () => ({url: location.href, hist: window.history.length, ls: JSON.stringify(Object.entries(localStorage)),
                  ss: JSON.stringify(Object.entries(sessionStorage)), cookie: document.cookie, titre: document.title,
                  idb: JSON.stringify(indexedDB.databases ? (await indexedDB.databases()).map((d) => d.name) : [])})""")
                mots = [w for w in re.findall(r"\w+", q.lower()) if len(w) > 3]
                for k in ("url", "ls", "ss", "cookie", "titre", "idb"):
                    v = s[k].lower()
                    try: v = v + " " + __import__("urllib.parse").parse.unquote(v)
                    except Exception: pass
                    if any(w in v for w in mots): trouve.append(f"« {q} » dans {k}")
                if s["hist"] != h0: trouve.append(f"« {q} » : historique {h0} → {s['hist']}")
                env = [u for u in req[n0:] if any(w in __import__("urllib.parse").parse.unquote(u).lower() for w in mots)]
                if env: trouve.append(f"« {q} » dans une requête : {env[0][:80]}")
                ctx.close()
            return trouve
        t = traces()
        verifie("U3 la question n'est ni dans l'adresse, ni dans l'historique, ni dans le stockage, les cookies, le titre ou une requête", not t, " ; ".join(t[:4]))
        ctx, pg, _ = ouvrir()
        ac = pg.evaluate("() => ['q', 'fq'].map((i) => document.getElementById(i).getAttribute('autocomplete'))"); ctx.close()
        verifie("U3 champs de la question (#q, #fq) en autocomplete=\"off\"", ac == ["off", "off"], str(ac))
        faux = traces("document.addEventListener('submit', (e) => { const q = document.getElementById('q'); if (q) location.hash = encodeURIComponent(q.value); }, true);")
        verifie("U3 cas faux : la question écrite dans le fragment de l'adresse est vue", any("dans url" in x for x in faux), str(faux[:2]))

        # U4
        SIMULE = """window.__envois = []; window.claude = { use: async (n) => n === 'sample'
          ? async (h) => { window.__envois.push(JSON.stringify(h).slice(0, 300)); return { text: 'Réponse de test.' }; } : null };"""
        ctx, pg, err = ouvrir(init=SIMULE)
        envoyes, sans_bouton = [], []
        for cat, q, sit in PHRASES:
            if not sit: continue
            pg.evaluate("() => { window.__envois.length = 0; }")
            pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250)
            e = pg.evaluate("""() => ({n: window.__envois.length, ia: !document.getElementById('urg-ia').hidden,
              texte: document.getElementById('urg-ia').textContent, bouton: !!document.getElementById('urg-ia-go'), urgence: !document.getElementById('urgence').hidden})""")
            if e["n"]: envoyes.append(q)
            if not (e["ia"] and e["bouton"] and e["urgence"] and "pas été envoyée" in e["texte"]): sans_bouton.append(q)
        verifie(f"U4 assistant : aucune des {n_enc} phrases à encart n'est envoyée avant le clic", not envoyes, " ; ".join(envoyes[:4]))
        verifie("U4 la ligne « … n'a pas été envoyée … » et le bouton « Poser la question à l'assistant » s'affichent avec l'encart", not sans_bouton, " ; ".join(sans_bouton[:4]))
        partis = []
        for q, parties in ENFANT:
            if not parties: continue
            pg.evaluate("() => { window.__envois.length = 0; }"); pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250); r = pg.evaluate(LIRE_ENF)
            if r["envois"] or not r["bouton"] or not r["vu"]: partis.append(q)
        verifie("U12 assistant : une question qui appelle le bloc « enfant » n'est pas envoyée sans clic", not partis, " ; ".join(partis))
        partis = []
        for q, n in NUMEROS:
            if not n: continue
            pg.evaluate("() => { window.__envois.length = 0; }"); pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250); r = pg.evaluate(LIRE_ENF)
            if r["envois"] or not r["bouton"] or not r["vu"]: partis.append(q)
        verifie("U13 assistant : un numéro d'urgence ou d'écoute n'est pas envoyé sans clic", not partis, " ; ".join(partis))
        pg.evaluate("() => { window.__envois.length = 0; }"); pg.evaluate(CHERCHER, "mon mari me frappe"); pg.wait_for_timeout(250)
        pg.click("#urg-ia-go"); pg.wait_for_timeout(800)
        n_clic = pg.evaluate("() => window.__envois.length")
        encore = pg.evaluate("() => !document.getElementById('urgence').hidden")
        verifie("U4 le clic envoie la question une fois, l'encart reste affiché", n_clic == 1 and encore, f"{n_clic} envoi(s), encart {encore}")
        pg.evaluate("() => { window.__envois.length = 0; }"); pg.evaluate(CHERCHER, "carte grise"); pg.wait_for_timeout(800)
        n_cg = pg.evaluate("() => window.__envois.length")
        pg.evaluate("() => { window.__envois.length = 0; document.getElementById('fq').value = 'il menace de me tuer'; document.getElementById('ff').requestSubmit(); }")
        pg.wait_for_timeout(400)
        suite = pg.evaluate("() => ({n: window.__envois.length, urgence: !document.getElementById('urgence').hidden, bouton: !!document.getElementById('urg-ia-go')})")
        verifie("U4 une question suivante qui appelle un encart n'est pas envoyée (encart et bouton affichés)", suite["n"] == 0 and suite["urgence"] and suite["bouton"], str(suite))
        verifie("U4 cas faux : « carte grise », sans encart, est envoyée tout de suite (l'assistant simulé reçoit bien)", n_cg == 1, f"{n_cg} envoi(s)")
        verifie("U4 aucune erreur JavaScript", not err, " ; ".join(err[:2]))
        ctx.close()

        # U10 (27 décembre 2026) : le lien n'est plus sur l'accueil ; il est sous les réponses sans encart et dans « Comment ça marche ».
        ctx, pg, err = ouvrir(init=SIMULE)
        SUR_ACCUEIL = "() => [...document.querySelectorAll('#vue-accueil a')].filter((a) => a.offsetHeight > 0 && /Victime ou témoin/.test(a.textContent)).length"
        n_acc = pg.evaluate(SUR_ACCUEIL)
        pg.evaluate("() => { const p = document.createElement('p'); p.innerHTML = '<a class=\"urg-filet\" href=\"#urgence\">Victime ou témoin de violences ?</a>'; document.querySelector('#vue-accueil').appendChild(p); }")
        n_faux = pg.evaluate(SUR_ACCUEIL)
        verifie("U10 accueil : le lien « Victime ou témoin de violences ? » n'y est pas, l'encart non plus", n_acc == 0 and pg.evaluate("() => document.getElementById('urgence-accueil').hidden"), f"{n_acc} lien(s)")
        verifie("U10 cas faux : le lien remis sur l'accueil est vu", n_faux == 1, f"{n_faux} lien(s)")
        pg.goto(base + "trouver-sa-demarche-comment.html", timeout=120000)
        acc = pg.evaluate("""() => { const a = document.querySelector('main a.urg-filet'); if (!a) return {vu: false, h: 0, couleur: '', texte: ''};
          return {vu: a.offsetHeight > 0, h: a.getBoundingClientRect().height, couleur: getComputedStyle(a).color, texte: a.textContent}; }""")
        alerte = pg.evaluate("() => { const d = document.createElement('span'); d.style.color = 'var(--urgent)'; document.body.appendChild(d); const c = getComputedStyle(d).color; d.remove(); return c; }")
        lien = pg.evaluate("() => { const d = document.createElement('a'); d.href = '#'; document.body.appendChild(d); const c = getComputedStyle(d).color; d.remove(); return c; }")
        if acc["vu"]: pg.click("main a.urg-filet")
        pg.wait_for_function("() => document.getElementById('chercher') && !document.getElementById('chercher').disabled", timeout=120000); pg.wait_for_timeout(300)
        o = pg.evaluate("() => { const u = document.getElementById('urgence-accueil'); return {vu: !u.hidden && u.offsetHeight > 0, ns: [...u.querySelectorAll('a.urg-num')].map((a) => a.dataset.n), fiches: [...u.querySelectorAll('.urg-source a[data-fiche]')].map((a) => a.dataset.fiche), envois: window.__envois.length, ancre: location.hash}; }")
        t, ns, fs = attendu("filet")
        ok_acc = acc["vu"] and acc["h"] >= 44 and acc["couleur"] == lien and acc["couleur"] != alerte and "Victime ou témoin de violences" in acc["texte"]
        verifie("U10 « Comment ça marche » : le lien, 44 px, couleur des liens (pas celle de l'alerte) ; il ouvre l'encart filet sur la page de recherche (17, 114, 116 006, 119, 3919, fiches sources), adresse sans ancre, rien n'est envoyé",
                ok_acc and o["vu"] and o["ns"] == ns and o["fiches"] == fs and o["envois"] == 0 and o["ancre"] == "", f"{acc} {o}")
        pg.evaluate("() => { window.__envois.length = 0; }"); pg.evaluate(CHERCHER, "mon mari me frappe"); pg.wait_for_timeout(300)
        sous_encart = pg.evaluate("() => !document.getElementById('urg-filet-rep').hidden")
        ctx.close()
        ctx, pg, err2 = ouvrir()
        pg.evaluate(CHERCHER, "carte grise"); pg.wait_for_timeout(400)
        r_l = pg.evaluate("() => { const a = document.querySelector('#urg-filet-rep a'); return {vu: !document.getElementById('urg-filet-rep').hidden && a.offsetHeight > 0, h: a.getBoundingClientRect().height}; }")
        pg.click("#urg-filet-rep a"); pg.wait_for_timeout(300)
        r_o = pg.evaluate("() => { const u = document.getElementById('urgence'); return {vu: !u.hidden, ns: [...u.querySelectorAll('a.urg-num')].map((a) => a.dataset.n)}; }")
        ctx.close()
        verifie("U10 sous une réponse sans encart (« carte grise ») : le lien est là, 44 px, et ouvre l'encart filet en tête de la réponse",
                r_l["vu"] and r_l["h"] >= 44 and r_o["vu"] and r_o["ns"] == ns, f"{r_l} {r_o}")
        verifie("U10 cas faux : sous une réponse à encart (« mon mari me frappe »), le lien n'est pas affiché", not sous_encart, str(sous_encart))
        verifie("U10 aucune erreur JavaScript", not err and not err2, " ; ".join((err + err2)[:2]))

        # U11
        ctx, pg, _ = ouvrir(w=460)
        horaires = pg.evaluate(HORAIRES, False); faux = pg.evaluate(HORAIRES, True)
        ctx.close()
        attendus = {"15 h à 20 h 30", "9h à 20h", "24h/24"}
        verifie("U11 horaires jamais coupés, de 200 à 420 px (15 h à 20 h 30, 9h à 20h, 24h/24)",
                attendus <= set(horaires["vus"]) and not horaires["coupes"], f"vus {horaires['vus']} ; coupés {horaires['coupes'][:4]}")
        verifie("U11 cas faux : avec des espaces ordinaires, la coupure est vue", any("20 h 30" in x for x in faux["coupes"]), str(faux["coupes"][:4]))

        # U5
        ctx, pg, _ = ouvrir(init="window.__urgenceQuitter = (u) => { window.__quitte = {u, q: document.getElementById('q').value, fq: (document.getElementById('fq') || {}).value || '', rep: document.getElementById('vue-reponse').innerHTML.length, titre: document.title}; };")
        pg.evaluate(CHERCHER, "mon mari me frappe"); pg.wait_for_timeout(300); pg.click("#urg-quitter"); pg.wait_for_timeout(200)
        x = pg.evaluate("() => window.__quitte"); ctx.close()
        verifie("U5 avant de partir : question, question suivante, réponse et titre vidés ; destination : le site neutre",
                bool(x) and x["u"] == NEUTRE and not x["q"] and not x["fq"] and x["rep"] == 0 and not x["titre"], str(x))
        ctx, pg, _ = ouvrir()
        pg.fill("#q", "mon mari me frappe"); pg.press("#q", "Enter"); pg.wait_for_timeout(500)
        h0 = pg.evaluate("window.history.length")
        pg.click("#urg-quitter"); pg.wait_for_url(NEUTRE + "**", timeout=30000)
        h1 = pg.evaluate("window.history.length")
        try: pg.go_back(timeout=15000)
        except Exception: pass
        retour = pg.url
        ctx.close()
        verifie("U5 location.replace : historique de même longueur, « Précédent » ne ramène pas à la page", h1 == h0 and "trouver-sa-demarche" not in retour, f"historique {h0} → {h1}, retour {retour}")

        # U12
        ecarts = []
        for larg in (1280, 390):
            ctx, pg, err = ouvrir(w=larg)
            for q, parties in ENFANT:
                pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250); r = pg.evaluate(LIRE_ENF)
                if r["vu"] != bool(parties): ecarts.append(f"« {q} » : bloc {r['vu']}"); continue
                if not parties: continue
                if r["titres"] != [P_ENF[p]["titre"] for p in parties]: ecarts.append(f"« {q} » : titres {r['titres']}")
                if r["fiches"] != [P_ENF[p]["fiches"] for p in parties]: ecarts.append(f"« {q} » : fiches {r['fiches']}")
                if [n[0] for n in r["nums"]] != ["tel:17", "tel:116000"] or any(n[1] < 44 for n in r["nums"]): ecarts.append(f"« {q} » : numéros {r['nums']}")
                if r["autres"] or not r["filet"] or r["debord"] > 0: ecarts.append(f"« {q} » ({larg} px) : cartes {r['autres']}, filet {r['filet']}, débord {r['debord']}")
                if re.search(r" [?!:;]|« | »", r["texte"]): ecarts.append(f"« {q} » : typographie")
            if err: ecarts.append(str(err[:2]))
            ctx.close()
        verifie(f"U12 bloc « enfant » : titres, ordre, numéros et fiches validés, ou aucun bloc ({len(ENFANT)} phrases, 1280 et 390 px)", not ecarts, " ; ".join(ecarts[:6]))
        def manque(c):
            lieux = [plat(json.dumps(c["lieux"][i], ensure_ascii=False)) for i in c["fiches"].get("SP-F10385", [])]
            return [x for n in P_ENF["chercher"]["numeros"] for x in n.get("preuves", []) if not any(plat(x) in l for l in lieux)]
        prive = json.loads(json.dumps(contacts)); prive["fiches"]["SP-F10385"] = [i for i in prive["fiches"].get("SP-F10385", []) if "116 000" not in prive["lieux"][i]["t"]]
        verifie("U12 116 000 : numéro, gratuité et horaires portés par contacts_sp.json (SP-F10385) ; cas faux (lieu retiré) vu", not manque(contacts) and len(manque(prive)) > 0, str(manque(contacts)))

        # U13
        ecarts = []
        for larg in (1280, 390):
            ctx, pg, err = ouvrir(w=larg)
            for q, n in NUMEROS:
                pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250); r = pg.evaluate(LIRE_ENF)
                if not n:
                    if r["vu"]: ecarts.append(f"« {q} » : appel affiché à tort")
                    continue
                X = SEUL["numeros"][n]; lien = ("sms:" if n == "114" else "tel:") + n
                if not r["vu"] or [x[0] for x in r["nums"]] != [lien] or r["nums"][0][1] < 44: ecarts.append(f"« {q} » : {r['vu']} {r['nums']}"); continue
                if r["titres"] != [X["titre"]] or plat(URG["numeros"][n]["libelle"]) not in plat(r["texte"]) or plat(X["note"]) not in plat(r["texte"]): ecarts.append(f"« {q} » : texte {r['texte'][:90]}")
                if r["autres"] or not r["filet"] or r["debord"] > 0: ecarts.append(f"« {q} » ({larg} px) : cartes {r['autres']}, filet {r['filet']}, débord {r['debord']}")
            for q in ("démarche 116000", "DN-116000"):
                pg.evaluate(CHERCHER, q); pg.wait_for_timeout(250)
                c = pg.evaluate("() => { const c = document.getElementById('carte-demarche'); return c.hidden || !c.offsetHeight ? '' : c.innerHTML; }")
                if "116000" not in c: ecarts.append(f"« {q} » ({larg} px) : « Votre démarche » n'est pas la démarche 116000")
            if err: ecarts.append(str(err[:2]))
            ctx.close()
        verifie(f"U13 numéro d'urgence ou d'écoute saisi seul : service et lien d'appel, aucune carte ; cas faux : « cerfa 11511 », « démarche 119 »… ; « démarche 116000 » et « DN-116000 » mènent à la démarche ({len(NUMEROS)} questions, 1280 et 390 px)", not ecarts, " ; ".join(ecarts[:6]))
        def absentes(c):
            return [(n, x) for n, X in SEUL["numeros"].items() for x in X["preuves"]
                    if not any(plat(x) in plat(json.dumps(c["lieux"][i], ensure_ascii=False)) for i in c["fiches"].get(X["fiche"], []))]
        prive = json.loads(json.dumps(contacts)); prive["fiches"]["SP-F33954"] = [i for i in prive["fiches"].get("SP-F33954", []) if "31 14" not in prive["lieux"][i]["t"]]
        verifie("U13 numéros, notes et horaires portés par la fiche citée ; cas faux (3114 retiré) vu", not absentes(contacts) and {n for n, _ in absentes(prive)} == {"3114"}, str(absentes(contacts)))

        ix = {r["id"]: r for r in json.loads((D / "index.json").read_text(encoding="utf-8"))}
        resume = lambda idx: [(n, x) for n, X in SEUL["numeros"].items() for x in X.get("preuves_resume", []) if plat(x) not in plat(idx[X["fiche"]].get("d", ""))]
        sans_preuve = [n for n, X in SEUL["numeros"].items() if not X["preuves"] and not X.get("preuves_resume")]
        faux = {**ix, "SP-F33954": {**ix["SP-F33954"], "d": ""}}
        verifie("U13 le 15 est porté par le résumé de SP-F33954 (index.json), aucun numéro sans preuve ; cas faux (résumé vidé) vu",
                not resume(ix) and not sans_preuve and {n for n, _ in resume(faux)} == {"15"}, str((resume(ix), sans_preuve)))
        for n, X in SEUL["numeros"].items():
            if not X.get("preuves_corps"): continue
            xml = Path.home() / "Documents" / "cartographie" / "dila" / "raw" / "extracted_part" / (X["fiche"][3:] + ".xml")
            if not xml.exists(): print(f"NON VÉRIFIÉ  U13 corps de {X['fiche']} pour le {n} : export DILA absent (hors du dépôt)", flush=True); continue
            corps = plat(html.unescape(re.sub(r"<[^>]+>", " ", xml.read_text(encoding="utf-8"))))
            manque_c = [x for x in X["preuves_corps"] if plat(x) not in corps]
            verifie(f"U13 le {n} : service et horaires portés par le corps de {X['fiche']} (export DILA)", not manque_c, str(manque_c))

        # U6
        e = sources(contacts)
        titres = [f for f, t in URG["fiches"].items() if f not in ix or ix[f]["t"] != t]
        verifie("U6 chaque numéro, libellé et horaire est porté par un lieu de sa fiche (contacts_sp.json, « Où s'adresser » ou « Qui peut m'aider »)", not e, str(e[:4]))
        titres += [f for f, t in SEUL["fiches"].items() if f not in ix or ix[f]["t"] != t]
        titres += [f for f, t in P_ENF["titres"].items() if f not in ix or ix[f]["t"] != t]
        verifie("U6 titres des fiches de urgences.json = index", not titres, str(titres))
        sans = json.loads(json.dumps(contacts))
        a_retirer = {i for k in ("fiches", "aide") for i in sans[k].get("SP-F12544", []) if "3919" in sans["lieux"][i]["t"]}
        for k in ("fiches", "aide"): sans[k]["SP-F12544"] = [i for i in sans[k].get("SP-F12544", []) if i not in a_retirer]
        e2 = sources(sans)
        ctx, pg, _ = ouvrir(contacts_sp=sans); pg.evaluate(CHERCHER, "mon mari me frappe"); pg.wait_for_timeout(1500)
        r = pg.evaluate(LIRE); ctx.close()
        verifie("U6 cas faux : 3919 retiré de SP-F12544, le contrôle échoue et l'encart garde le 3919",
                any(x[1] == "3919" and x[2] == "SP-F12544" for x in e2) and r["vu"] and "3919" in r["ns"], f"écarts {e2[:2]}, encart {r.get('ns')}")
        nav.close()
    srv.shutdown()

    # Version avec assistant (copie locale, hors du dépôt) : même module et mêmes données que la page.
    via = Path.home() / "Documents" / "cartographie" / "assistant" / "artefact" / "version_ia.html"
    if via.exists():
        pt, vt = (RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8"), via.read_text(encoding="utf-8")
        bloc = lambda t: (re.search(r"/\*urgence:début\*/.*?/\*urgence:fin\*/", t, re.S) or [None])[0]
        verifie("U4 version avec assistant : même module et mêmes données que la page", bloc(pt) is not None and bloc(pt) == bloc(vt))
    else:
        print("NON VÉRIFIÉ  version avec assistant : copie locale absente (hors du dépôt)")


if __name__ == "__main__":
    main()
    print("Encarts d'urgence : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
