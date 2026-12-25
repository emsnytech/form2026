#!/usr/bin/env python3
"""Charte FORM 2026 (étape 1 de la rationalisation, 13 décembre 2026) : fondations communes, aucune couleur en dur hors de la
charte, aucun bouton redéfini, mêmes règles de bouton sur le site et dans la version avec assistant.

    python3 scripts/assistant/test_charte.py

- CH1 commun.css porte la charte : son :root est celui du fichier de charte, charte/charte-form2026.css, dans le dépôt depuis
  le 23 décembre 2026 (comparé partout, CI comprise ; cas faux : une valeur changée dans la charte est vue) ; la police (Arial d'abord, jamais de serif),
  l'anneau de focus (3 px, écart 2 px), le bouton unique (.bouton, .secondaire, .grand à 56 px, couleur par --bouton-fond,
  --bouton-fond-survol, --bouton-contour), le sélecteur compact (.selecteur : 44 px, 15 px, choix en cours en --accent par
  aria-pressed ; sur deux lignes, contour porté par le groupe), la barre de navigation (.topnav a, cible de 44 px, PR finale
  du 24 décembre 2026) ; plus rien du thème sombre.
- CH2 aucune couleur écrite en dur hors de la charte : dans commun.css, dans le <style> et les scripts propres à la page
  « Où faire sa démarche » (le gabarit tel qu'assemblé ; le gabarit lui-même s'il est sur ce poste) et dans « Comment ça
  marche ». Une couleur est dans la charte si sa valeur est l'une de celles du :root de commun.css. Exceptions nommées
  (EXCEPTIONS) : les trois couleurs d'accessibilité et la vigilance, gardées par décision du 13 décembre 2026 ; le contour
  noir et les hachures de la carte de France, dont la gamme ne change pas.
- CH3 aucune page ne redéfinit un bouton : ni .btn, .btn-lien, .b-btn, .ghost (règle ou balisage), et une règle d'une page
  qui vise .bouton ou .selecteur (sélecteur compact, 24 décembre 2026) ne pose que la mise en page (largeur, marges, alignement, flex) ou les trois couleurs --bouton-*. Pages :
  celles qui lient commun.css, et la version avec assistant.
- CH4 la version avec assistant porte commun.css dans un <style> (assembler_page.py, ADAPTATIONS_IA), à la place du lien de
  la page du site : mêmes règles de bouton, et, rendus dans Chromium, mêmes styles calculés pour « Chercher » (.bouton
  grand), « Envoyer » (.bouton) et « Assistant IA (test) » (.bouton secondaire). Sur ce poste, version_ia.html
  elle-même est vérifiée (à jour de commun.css, mêmes styles calculés).
- CH5 contours : un champ ou un bouton dont le contour est le seul indice (sélecteurs, codes postaux, filtres, exemples,
  « ? ») a un contour d'au moins 3:1 sur paper (line2, 1,4:1, ne suffit pas).
- CH8 séparateurs visibles, lus sur les pixels dans Chromium : entre deux cases .kpi (fiches ministères) et entre deux segments
  non choisis d'un .selecteur ; cas faux : un fond opaque remis les couvre (PR finale, 25 décembre 2026).
- CH7 boutons de mode (décision du 15 décembre 2026) : #simple, #vers-simple (« Recherche simple (sans IA) », loupe) et #ia,
  #vers-ia (« Assistant IA (test) », étoile) sont des .bouton secondaire, icône SVG décorative (aria-hidden, currentColor, 18 px) ;
  « Chercher » reste seul en .bouton grand ; aucun bouton de mode en .lien. Cas faux : le balisage d'avant (.lien) est refusé.
- CH6 cas faux : une couleur hors charte, un bouton .btn, une règle .bouton qui change le fond, un thème sombre, une version
  avec assistant sans le <style> commun, un contour line2, un sélecteur à 32 px ou redéfini par une page : chacun est refusé.
"""
import functools, http.server, re, sys, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembler_page as A  # noqa: E402

RACINE = A.RACINE
COMMUN = RACINE / "commun.css"
CHARTE = RACINE / "charte" / "charte-form2026.css"
GABARIT = Path.home() / "Documents" / "cartographie" / "assistant" / "page.html"
COMMENT = RACINE / "trouver-sa-demarche-comment.html"
LIEN = '<link rel="stylesheet" href="commun.css">'
# Hors charte, gardées par décision (13 décembre 2026) ; chacune dit pourquoi.
EXCEPTIONS = {
    "#1b6b36": "accessibilité totale (--acc-tc), gardée par décision du 13 décembre 2026",
    "#a14a06": "accessibilité partielle et vigilance (--acc-pc, --vig), gardées par décision du 13 décembre 2026",
    "#b42318": "accessibilité non conforme (--acc-nc), gardée par décision du 13 décembre 2026",
    "#000": "carte de France : contour noir du département survolé ou ciblé (charte, --carte-survol)",
    "#8a8f94": "carte de France : hachures des départements sans donnée (gamme inchangée)",
}
MISE_EN_PAGE = re.compile(r"^(width|max-width|min-width|align-self|justify-self|margin(-\w+)?|flex(-\w+)?|order|grid(-\w+)?|--bouton-fond|--bouton-fond-survol|--bouton-contour)$")
ANCIENS = re.compile(r"\.(btn|btn-lien|b-btn|ghost)(?![\w-])")
ANCIENS_HTML = re.compile(r'class="(?:[^"]*\s)?(btn|btn-lien|b-btn|ghost)(?:\s[^"]*)?"')
NOMMEES = re.compile(r"(?<![\w-])(white|black|red|green|blue|gray|grey|silver|orange|yellow|navy|maroon|purple)(?![\w-])", re.I)
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def norm(c):
    c = c.lower()
    return "#" + "".join(x * 2 for x in c[1:]) if len(c) == 4 else c


def racine_charte(css):
    """Variables du premier :root{…} (nom → valeur)."""
    m = re.search(r":root\{(.*?)\n\}", css, re.S)
    corps = re.sub(r"/\*.*?\*/", "", m[1], flags=re.S) if m else ""
    return dict((k.strip(), v.strip()) for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", corps))


def palette(css):
    return {norm(v) for v in racine_charte(css).values() if re.fullmatch(r"#[0-9a-fA-F]{3,8}", v)}


def sans_commentaires(t):
    return re.sub(r"/\*.*?\*/", "", t, flags=re.S)


def regles(css):
    """(sélecteur, déclarations) de chaque règle, @media ouverts (sélecteurs et corps sans accolades imbriquées)."""
    css = sans_commentaires(css)
    css = re.sub(r"@media[^{]*\{", "", css)
    return [(s.strip(), d) for s, d in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def styles(html):
    return re.findall(r"<style>(.*?)</style>", html, re.S)


def propre_a_la_page(html):
    """La page sans les modules recopiés (moteur, carte, « Où aller ») ni le <style> commun injecté : ce qu'écrit le gabarit."""
    for _, d, f in A.MODULES:
        html = re.sub(re.escape(d) + ".*?" + re.escape(f), "", html, flags=re.S)
    return re.sub(re.escape(A.STYLE_COMMUN_DEBUT) + ".*?" + re.escape(A.STYLE_COMMUN_FIN), "", html, flags=re.S)


def couleurs_hors_charte(textes, pal):
    """[(source, couleur, extrait)] : couleurs en dur (#hex, rgb/hsl, noms) hors de la palette et des exceptions.
    CSS : valeurs des déclarations seulement (un sélecteur #id n'est pas une couleur). Scripts : chaînes et attributs."""
    out = []
    for nom, t in textes.items():
        css = "\n".join(styles(t)) if "<style>" in t else (t if nom.endswith(".css") else "")
        valeurs = [d for _, d in regles(css)]
        scripts = "\n".join(re.findall(r"<script>(.*?)</script>", t, re.S)) if "<script>" in t else ""
        for bloc in valeurs + [sans_commentaires(scripts)]:
            for m in re.finditer(r"(?<![\w&(/-])#[0-9a-fA-F]{3,8}(?![\w-])", bloc):
                c = norm(m[0])
                if c not in pal and c not in EXCEPTIONS and m[0].lower() not in EXCEPTIONS:
                    out.append((nom, m[0], bloc[max(0, m.start() - 40):m.end() + 10].replace("\n", " ")))
            for m in re.finditer(r"(?<![\w-])(rgba?|hsla?)\([^)]*\)", bloc):
                out.append((nom, m[0], bloc[max(0, m.start() - 40):m.end()].replace("\n", " ")))
        for d in valeurs:
            for p, v in re.findall(r"([\w-]+)\s*:\s*([^;]+)", d):
                if ("color" in p or p in ("background", "border", "outline", "fill", "stroke") or p.startswith("border")) and NOMMEES.search(v):
                    out.append((nom, NOMMEES.search(v)[0], f"{p}:{v}"))
    return out


def boutons_redefinis(textes):
    """[(source, motif)] : anciens boutons (règle ou balisage), ou règle visant .bouton qui pose autre chose que la mise en page."""
    out = []
    for nom, t in textes.items():
        css = "\n".join(styles(t)) if nom.endswith(".html") else t
        for s, d in regles(css):
            if ANCIENS.search(s): out.append((nom, s))
            if re.search(r"\.(bouton|selecteur)(?![\w-])", s):
                props = [p.strip() for p in re.findall(r"([\w-]+)\s*:", d)]
                hors = [p for p in props if not MISE_EN_PAGE.match(p)]
                if hors: out.append((nom, f"{s} {{{', '.join(hors)}}}"))
        if nom.endswith(".html"):
            out += [(nom, m[0]) for m in ANCIENS_HTML.finditer(t)]
    return out


def avec_style_commun(page_site, adaptations=None):
    """Ce que fait ADAPTATIONS_IA à la feuille commune, appliqué à la page du site (lien retiré : le gabarit n'en a pas)."""
    t = page_site.replace(LIEN + "\n", "", 1)
    for motif, rempl in (A.ADAPTATIONS_IA if adaptations is None else adaptations):
        if motif == r"\n<style>":
            t = re.sub(motif, rempl, t, count=1, flags=re.S)
    return t


# Styles calculés comparés entre le site et la version avec assistant, et cibles du contrôle des contours.
PROPS = ["background-color", "color", "border-top-color", "border-top-width", "border-top-style", "border-radius", "min-height",
         "padding-left", "padding-right", "font-family", "font-size", "font-weight", "line-height"]
CALCULES = f"""() => {{ window.FORM_ASSISTANT_URL = window.FORM_ASSISTANT_URL || '#'; const ia = document.getElementById('ligne-ia');
  if (ia && !document.getElementById('ia')) {{ ia.hidden = false; ia.innerHTML = '<button type="button" class="bouton secondaire" id="ia">Assistant IA (test)</button>'; }}
  const r = {{}}; for (const id of ['chercher', 'fgo', 'ia']) {{ const e = document.getElementById(id); if (!e) {{ r[id] = null; continue; }}
    const s = getComputedStyle(e); r[id] = Object.fromEntries({PROPS!r}.map((p) => [p, s.getPropertyValue(p)])); }}
  return r; }}"""
CONTOURS = """() => { const lum = (c) => { const m = c.match(/[\\d.]+/g).map(Number).slice(0, 3).map((x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * m[0] + 0.7152 * m[1] + 0.0722 * m[2]; };
  const rap = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const fond = getComputedStyle(document.body).backgroundColor;
  const cibles = { 'select': 'select', '#p-filtre': '#p-filtre', '#p-zone': '#p-zone', 'input#cp': 'input#cp', '.chip': '.chip', '.symb-q': '.symb-q' };
  const out = {}; for (const [n, s] of Object.entries(cibles)) { let e = document.querySelector(s);
    if (!e) { e = document.createElement(s.startsWith('.') ? 'button' : s.replace(/#.*/, '')); if (s.startsWith('.')) e.className = s.slice(1); else if (s.includes('#')) e.id = s.split('#')[1]; document.body.appendChild(e); }
    out[n] = Math.round(rap(getComputedStyle(e).borderTopColor, fond) * 100) / 100; }
  return out; }"""


MODES = {"simple": ("Recherche simple (sans IA)", "loupe"), "vers-simple": ("Recherche simple (sans IA)", "loupe"),
         "ia": ("Assistant IA (test)", "etoile"), "vers-ia": ("Assistant IA (test)", "etoile")}


def boutons_modes(html):
    """Erreurs du balisage des boutons de mode dans la page (ou le gabarit) : classe, libellé, icône."""
    err = []
    icones = {n: re.search(r"const ICONE_%s = '(<svg[^']*</svg>)'" % n.upper(), html) for n in ("loupe", "etoile")}
    for n, m in icones.items():
        if not m: err.append(f"ICONE_{n.upper()} absente"); continue
        sv = m.group(1)
        if not ('aria-hidden="true"' in sv and 'stroke="currentColor"' in sv and 'width="18"' in sv and 'height="18"' in sv): err.append(f"icône {n} : aria-hidden, currentColor ou 18 px manquant")
    for i, (lib, ic) in MODES.items():
        m = re.search(r'<button type="button" class="([^"]+)" id="%s">(.*?)</button>' % re.escape(i), html)
        if not m: err.append(f"#{i} introuvable"); continue
        cl, corps = m.groups()
        if cl != "bouton secondaire": err.append(f"#{i} : classe « {cl} »")
        texte = re.sub(r"<svg.*?</svg>|\$\{ICONE_\w+\}", "", corps).strip()
        if texte != lib: err.append(f"#{i} : libellé « {texte} »")
        if not (corps.startswith("${ICONE_%s}" % ic.upper()) or (icones.get(ic) and corps.startswith(icones[ic].group(1)))): err.append(f"#{i} : icône {ic} absente ou pas en tête")
    grands = re.findall(r'<button[^>]*class="bouton grand"[^>]*id="([^"]+)"', html)
    if grands != ["chercher"]: err.append(f".bouton grand : {grands}")
    return err


def main():
    commun = COMMUN.read_text(encoding="utf-8")
    pal = palette(commun)
    page = A.PAGE.read_text(encoding="utf-8")
    comment = COMMENT.read_text(encoding="utf-8")

    # CH1
    rc = racine_charte(commun)
    charte = CHARTE.read_text(encoding="utf-8") if CHARTE.exists() else ""
    rf = racine_charte(charte)
    faux = racine_charte(charte.replace("--ink:#1e2022;", "--ink:#000000;", 1))
    verifie(f"CH1a le :root de commun.css est celui de la charte, {CHARTE.relative_to(RACINE)} ({len(rf)} variables, mêmes valeurs) ;"
            " cas faux (ink changé dans la charte) vu", bool(rf) and rc == rf and len(rf) >= 40 and faux != rc,
            "fichier de charte absent" if not rf else str({k: (rf.get(k), rc.get(k)) for k in set(rf) | set(rc) if rf.get(k) != rc.get(k)})[:300])
    regle = lambda s: next((d for sel, d in regles(commun) if sel == s), "")
    def fondations(c):
        r = dict(regles(c))
        return {"palette": len(racine_charte(c)) >= 40 and "--paper" in racine_charte(c),
                "police Arial, sans serif": racine_charte(c).get("--police", "").startswith("Arial") and "serif" not in racine_charte(c).get("--police", "").replace("sans-serif", "")
                    and "var(--police)" in r.get("body", ""),
                "focus 3 px, écart 2 px": "var(--focus-anneau) solid var(--focus)" in r.get(":focus-visible", "") and "outline-offset:2px" in r.get(":focus-visible", "")
                    and racine_charte(c).get("--focus-anneau") == "3px",
                "bouton": all(k in r.get(".bouton", "") for k in ("var(--bouton-fond)", "min-height:48px", "var(--radius-md)")),
                "secondaire": "var(--bouton-contour)" in r.get(".bouton.secondaire", ""),
                "grand 56 px": "var(--bouton-hauteur)" in r.get(".bouton.grand", "") and racine_charte(c).get("--bouton-hauteur") == "56px",
                "sélecteur compact (44 px, 15 px, choix en --accent par aria-pressed)": all(k in r.get(".selecteur>button", "") for k in ("min-height:calc(var(--cible-tactile) + 2px)", "15px", "margin:0 -2px -2px 0"))
                    and "background:var(--accent)" in r.get('.selecteur>button[aria-pressed="true"]', "") and all(k in r.get(".selecteur", "") for k in ("overflow:hidden", "var(--radius-md)")),
                "barre de navigation 44 px": "min-height:var(--cible-tactile)" in r.get(".topnav a", ""),
                "couleur par page": all(f"--bouton-{k}:" in c for k in ("fond", "fond-survol", "contour")),
                "sans thème sombre": "prefers-color-scheme" not in c and "data-theme" not in c}
    f = fondations(commun)
    verifie("CH1b commun.css : " + ", ".join(f), all(f.values()), ", ".join(k for k, v in f.items() if not v))

    # CH2
    textes = {"commun.css": commun, A.PAGE.name: propre_a_la_page(page), COMMENT.name: comment}
    if GABARIT.exists(): textes["gabarit (page.html)"] = GABARIT.read_text(encoding="utf-8")
    hors = couleurs_hors_charte(textes, pal)
    verifie(f"CH2 aucune couleur en dur hors de la charte ({len(pal)} valeurs, {len(EXCEPTIONS)} exceptions nommées) dans : " + ", ".join(textes),
            not hors, " ; ".join(f"{n} {c} ({x})" for n, c, x in hors[:6]))

    # CH3
    ia_local = A.VERSION_IA.read_text(encoding="utf-8") if A.VERSION_IA.exists() else None
    pages = {p.name: p.read_text(encoding="utf-8") for p in sorted(RACINE.glob("*.html")) if LIEN in p.read_text(encoding="utf-8")}
    pages["commun.css"] = commun
    pages["version avec assistant (reconstruite)"] = avec_style_commun(page)
    if ia_local: pages["version_ia.html"] = ia_local
    pages_sans_commun = {k: (propre_a_la_page(v) if k != "commun.css" else "") for k, v in pages.items()}
    red = boutons_redefinis(pages_sans_commun)
    verifie(f"CH3 aucune page ne redéfinit un bouton ({', '.join(k for k in pages if k != 'commun.css')})", not red, " ; ".join(f"{n} : {m}" for n, m in red[:6]))
    verifie("CH3b les pages du site lient commun.css (page, « Comment ça marche », accueil, Publications)",
            all(n in pages for n in (A.PAGE.name, COMMENT.name, "index.html", "publications.html")), ", ".join(pages))

    # CH4 (statique)
    reco = avec_style_commun(page)
    verifie("CH4a version avec assistant : commun.css entier dans un <style>, avant le <style> du gabarit, sans lien",
            A.style_commun() in reco and LIEN not in reco and reco.index(A.STYLE_COMMUN_DEBUT) < reco.index("<style>\n"))
    verifie("CH4b mêmes règles de bouton sur le site (commun.css lié) et dans la version avec assistant (<style> injecté)",
            [r for r in regles(commun) if ".bouton" in r[0]] == [r for r in regles(re.search(re.escape(A.STYLE_COMMUN_DEBUT) + "(.*?)" + re.escape(A.STYLE_COMMUN_FIN), reco, re.S)[1]) if ".bouton" in r[0]])
    if ia_local:
        verifie("CH4c version_ia.html (sur ce poste) porte la commun.css du dépôt, telle quelle", A.style_commun() in ia_local and LIEN not in ia_local)
    else:
        print("        CH4c version_ia.html absente (CI) : vérifiée sur le poste de l'éditeur")

    # CH6 statiques
    faux_coul = couleurs_hors_charte({"faux.css": ".x{color:#123456}\n.y{background:rgba(0,0,0,.4)}\n.z{border:1px solid black}"}, pal)
    verifie("CH6a cas faux : #123456, rgba(…) et « black » sont refusés ; un sélecteur #ff ou #fgo n'est pas une couleur",
            len(faux_coul) == 3 and not couleurs_hors_charte({"ok.css": "#ff .bouton{width:auto}\n#fgo{margin:0}\n#add{color:var(--ink)}"}, pal), str(faux_coul))
    faux_btn = boutons_redefinis({"faux.html": '<style>.btn{color:#fff}\n.carte .bouton{background:red}\n.x .bouton{width:100%}</style><a class="btn-lien">x</a>'})
    verifie("CH6b cas faux : .btn, une règle .bouton qui change le fond et un balisage btn-lien sont refusés ; la largeur seule passe",
            len(faux_btn) == 3 and not any("width" in m for _, m in faux_btn), str(faux_btn))
    f2 = fondations(commun + "\n@media (prefers-color-scheme: dark){:root{--bouton-contour:#93c5fd}}")
    verifie("CH6c cas faux : un thème sombre dans commun.css est refusé", not f2["sans thème sombre"])
    f3 = fondations(commun.replace("min-height:calc(var(--cible-tactile) + 2px);", "min-height:32px;", 1))
    f4 = fondations(commun.replace(".topnav a{display:inline-flex;align-items:center;min-height:var(--cible-tactile);", ".topnav a{", 1))
    faux_sel = boutons_redefinis({"faux.html": "<style>.selecteur>button{font-size:13px}\n.x .selecteur{margin:0}</style>"})
    verifie("CH6g cas faux : un sélecteur à 32 px dans commun.css, et une page qui change la police du sélecteur, sont refusés ; la marge seule passe",
            not f3["sélecteur compact (44 px, 15 px, choix en --accent par aria-pressed)"] and len(faux_sel) == 1, str(faux_sel))
    verifie("CH6h cas faux : une barre de navigation sans cible de 44 px dans commun.css est refusée", not f4["barre de navigation 44 px"])
    sans = avec_style_commun(page, [x for x in A.ADAPTATIONS_IA if x[0] != r"\n<style>"])
    verifie("CH6d cas faux : une version avec assistant sans le <style> commun est refusée par CH4a", A.style_commun() not in sans)

    # CH4 et CH5 rendus
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        verifie("CH4d/CH5 Playwright présent", False, "pip install playwright && playwright install chromium"); return

    class H(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    def serveur(d):
        s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(d)))
        threading.Thread(target=s.serve_forever, daemon=True).start(); return s, f"http://127.0.0.1:{s.server_address[1]}/"
    srv, base = serveur(RACINE)
    srv2, base2 = (serveur(A.ARTEFACT) if ia_local else (None, None))
    with sync_playwright() as p:
        nav = p.chromium.launch()
        def rendu(url, html=None, script=CALCULES, css_faux=None):
            pg = nav.new_page(viewport={"width": 1280, "height": 900}); erreurs = []
            pg.on("pageerror", lambda e: erreurs.append(str(e)))
            def route(r):
                u = r.request.url
                if not u.startswith("http://127.0.0.1"): return r.fulfill(status=200, content_type="application/json", body="[]")
                if html is not None and u.split("?")[0] == url: return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
                return r.continue_()
            pg.route("**/*", route)
            pg.goto(url); pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            if css_faux: pg.add_style_tag(content=css_faux)
            out = pg.evaluate(script); pg.close()
            return out, erreurs
        site, e1 = rendu(base + A.PAGE.name)
        art, e2 = rendu(base + "__version_ia.html", html=reco)
        ecarts = {i: {k: (site[i][k], (art[i] or {}).get(k)) for k in PROPS if (site[i] or {}).get(k) != (art[i] or {}).get(k)} for i in site}
        verifie("CH4d rendus : « Chercher », « Envoyer » et « Assistant IA (test) » ont les mêmes styles calculés sur le site et dans la version avec assistant",
                all(site.values()) and not any(ecarts.values()) and not e1 and not e2, str({k: v for k, v in ecarts.items() if v})[:400] + " ".join(e1 + e2)[:200])
        verifie("CH4e « Chercher » est un bouton grand (56 px), fond vert FORM, texte blanc ; « Essayer… » est secondaire (sans fond, contour vert)",
                site["chercher"]["min-height"] == "56px" and site["chercher"]["background-color"] == "rgb(11, 93, 82)" and site["chercher"]["color"] == "rgb(255, 255, 255)"
                and site["ia"]["background-color"] == "rgba(0, 0, 0, 0)" and site["ia"]["border-top-color"] == "rgb(11, 93, 82)", str(site)[:300])
        nu, _ = rendu(base + "__version_ia_sans.html", html=sans)
        verifie("CH6e cas faux : sans le <style> commun, les boutons de la version avec assistant diffèrent (refusé par CH4d)",
                any(site[i] != nu[i] for i in site), str(nu)[:200])
        if ia_local:
            vi, e3 = rendu(base2 + "version_ia.html")
            verifie("CH4f version_ia.html (sur ce poste) : mêmes styles calculés que le site", all(site[i] == vi[i] for i in site) and not e3,
                    str({i: vi[i] for i in site if site[i] != vi[i]})[:300])
        c, _ = rendu(base + A.PAGE.name, script=CONTOURS)
        verifie("CH5 contours seuls indices d'un champ ou d'un bouton : au moins 3:1 sur paper (" + ", ".join(f"{k} {v}" for k, v in c.items()) + ")",
                all(v >= 3 for v in c.values()), str(c))
        cf, _ = rendu(base + A.PAGE.name, script=CONTOURS, css_faux="select,.chip{border-color:var(--line2)!important}")
        verifie(f"CH6f cas faux : un contour line2 ({cf['select']}:1) est refusé par CH5", cf["select"] < 3 and cf[".chip"] < 3, str(cf))
        # CH8 séparateurs visibles, lus sur les pixels (PR finale, 25 décembre 2026) : entre deux cases de chiffres clés (.kpi,
        # fiches ministères) et entre deux segments non choisis d'un .selecteur. Cas faux : un fond opaque remis sur .kpi et sur
        # les segments couvre le séparateur, et le contrôle le voit.
        def separateurs(css_faux=None):
            pg = nav.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1); out = {}
            for page, quoi in (("fiches-ministeres/education.html", "kpi"), ("instances-ds.html", "selecteur")):
                pg.goto(base + page, wait_until="load", timeout=120000); pg.wait_for_timeout(600)
                if css_faux: pg.add_style_tag(content=css_faux)
                pt = pg.evaluate("""(q) => { const R = (e) => e.getBoundingClientRect();
                  if (q === "kpi") { const k = [...document.querySelectorAll('.kpis > .kpi')]; const a = R(k[0]), b = R(k[1]);
                    k[0].scrollIntoView({block: "center"}); const a2 = R(k[0]); return {x: a2.right - 0.5, y: a2.top + a2.height / 2, attendu: getComputedStyle(k[0]).borderRightColor}; }
                  const g = document.querySelector('.selecteur'); const b = [...g.children]; b.forEach((x) => x.setAttribute('aria-pressed', x === b[0]));
                  g.scrollIntoView({block: "center"}); const r = R(b[1]); return {x: r.right - 1, y: r.top + r.height / 2, attendu: getComputedStyle(b[1]).borderRightColor}; }""", quoi)
                img = pg.screenshot(clip={"x": int(pt["x"]) - 1, "y": int(pt["y"]) - 1, "width": 3, "height": 3})
                px = pg.evaluate("""async (b64) => { const r = await fetch('data:image/png;base64,' + b64); const bm = await createImageBitmap(await r.blob());
                  const c = new OffscreenCanvas(bm.width, bm.height), x = c.getContext('2d'); x.drawImage(bm, 0, 0); return [...x.getImageData(1, 1, 1, 1).data].slice(0, 3); }""",
                  __import__("base64").b64encode(img).decode())
                att = [int(v) for v in re.findall(r"\d+", pt["attendu"])[:3]]
                out[quoi] = (px, att, max(abs(a - b) for a, b in zip(px, att)) <= 12)
            pg.close(); return out
        sp = separateurs()
        verifie("CH8 séparateurs visibles (pixels) : entre deux cases de chiffres clés (fiche Éducation) et entre deux segments non choisis (instances)",
                all(v[2] for v in sp.values()), str(sp))
        sf = separateurs(".kpi{background:#fff!important}.selecteur>button{background:#fff!important}")
        verifie("CH8 cas faux : un fond opaque remis sur .kpi et sur les segments non choisis couvre le séparateur, et il est vu",
                not any(v[2] for v in sf.values()), str(sf))
        # CH9 .bouton sur deux lignes : au moins 8 px entre le texte et le bord intérieur, en haut et en bas ; sur une ligne,
        # 48 px comme avant (25 décembre 2026). Cas faux : sans remplissage vertical, le texte touche presque le bord.
        def bouton(css_faux=""):
            pg = nav.new_page(viewport={"width": 390, "height": 600})
            pg.set_content(f'<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="{base}commun.css"><style>{css_faux}</style><div style="width:260px">'
                           '<a class="bouton secondaire" id="b2" href="#">Télécharger le livre blanc DÉMAT\'IA (PDF, 27 pages)</a></div>'
                           '<a class="bouton" id="b1" href="#">Chercher</a>', wait_until="load")
            r = pg.evaluate("""() => { const m = (id) => { const b = document.getElementById(id), r = b.getBoundingClientRect(), c = getComputedStyle(b);
                const g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect(), bw = parseFloat(c.borderTopWidth);
                return {h: Math.round(r.height), lignes: Math.round(t.height / parseFloat(c.lineHeight || 20)), haut: Math.round(t.top - r.top - bw), bas: Math.round(r.bottom - t.bottom - bw)}; };
              return {deux: m('b2'), une: m('b1')}; }""")
            pg.close(); return r
        bt, bf = bouton(), bouton(".bouton{padding-top:0!important;padding-bottom:0!important}")
        verifie(f"CH9 .bouton sur deux lignes : {bt['deux']['haut']} et {bt['deux']['bas']} px entre le texte et le bord (au moins 8) ; sur une ligne : {bt['une']['h']} px ; "
                f"cas faux (sans remplissage) vu : {bf['deux']['haut']} et {bf['deux']['bas']} px",
                bt["deux"]["haut"] >= 8 and bt["deux"]["bas"] >= 8 and bt["une"]["h"] == 48 and min(bf["deux"]["haut"], bf["deux"]["bas"]) < 8, f"{bt} {bf}")
        # CH8b sélecteur : sur une ligne (1280 px, « Prudente / Centrale / Haute » de la matrice FTAP, dans une colonne flex), chaque
        # segment garde sa largeur naturelle ; sur deux lignes (390 px, « Indicateur affiché » de la matrice), les segments
        # remplissent chaque ligne, sans bande ni case vide (25 décembre 2026). Cas faux : groupe étiré sur une ligne ; segments
        # qui ne s'élargissent plus sur deux lignes.
        def selecteur(largeur, ident, css_faux=None):
            pg = nav.new_page(viewport={"width": largeur, "height": 900}); pg.goto(base + "matrice-gains-ftap.html", wait_until="load", timeout=120000)
            if css_faux: pg.add_style_tag(content=css_faux)
            r = pg.evaluate("""(id) => { const g = document.getElementById(id), b = [...g.children];
              const w = b.map((x) => x.getBoundingClientRect().width);
              const t = document.createElement('style'); t.textContent = '#' + id + '>button{flex:none!important}'; document.head.appendChild(t);
              const nat = b.map((x) => x.getBoundingClientRect().width); t.remove();
              const G = g.getBoundingClientRect(), rang = {};
              b.forEach((x) => { const r = x.getBoundingClientRect(), k = Math.round(r.top); rang[k] = Math.max(rang[k] || 0, r.right); });
              return { lignes: Object.keys(rang).length, elargi: Math.round(Math.max(...w.map((v, i) => v - nat[i]))),
                       bande: Math.round(Math.max(...Object.values(rang).map((d) => G.right - 2 - d))) }; }""", ident)
            pg.close(); return r
        une, une_faux = selecteur(1280, "scen"), selecteur(1280, "scen", ".selecteur{align-self:stretch!important}")
        deux, deux_faux = selecteur(390, "metric"), selecteur(390, "metric", ".selecteur>button{flex:none!important}")
        verifie(f"CH8b sélecteur sur une ligne : segments à leur largeur naturelle (élargis de {une['elargi']} px) ; sur deux lignes ({deux['lignes']}) : "
                f"chaque ligne remplie (bande de {deux['bande']} px au plus) ; cas faux vus (groupe étiré : {une_faux['elargi']} px ; segments figés : bande de {deux_faux['bande']} px)",
                une["lignes"] == 1 and une["elargi"] <= 1 and deux["lignes"] >= 2 and deux["bande"] <= 2 and une_faux["elargi"] > 10 and deux_faux["bande"] > 10,
                f"{une} {deux} | faux : {une_faux} {deux_faux}")
        nav.close()
    srv.shutdown()
    if srv2: srv2.shutdown()
    # CH7 boutons de mode
    e = boutons_modes(page)
    verifie("CH7 boutons de mode : « Recherche simple (sans IA) » (loupe) et « Assistant IA (test) » (étoile), même .bouton secondaire, "
            "icône décorative ; « Chercher » seul en .bouton grand", not e, " ; ".join(e))
    ancien = page.replace('class="bouton secondaire" id="simple"', 'class="lien" id="simple"').replace('class="bouton secondaire" id="vers-ia"', 'class="lien" id="vers-ia"')
    verifie("CH7 cas faux : un bouton de mode en .lien (balisage d'avant) est refusé", len(boutons_modes(ancien)) >= 2, str(boutons_modes(ancien)))


if __name__ == "__main__":
    main()
    print("Charte : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
