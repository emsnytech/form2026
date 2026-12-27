#!/usr/bin/env python3
"""« Votre démarche » pour les violences conjugales (consigne de recherche, PR R1, décision du 25 décembre 2026), dans Chromium.

    python3 scripts/assistant/test_votre_demarche.py

- VD1 « violences conjugales » : sous « Votre démarche », la fiche SP-F12544 (« Violences conjugales »), avec le 17, le 114,
  le 3919 et le 116 006 ;
- VD2 cas faux : la même page servie avec les contacts de SP-F12544 vidés (contacts_sp.json) perd les numéros, et VD1 le voit.
- VD3 brocante (déclaration supprimée le 26 novembre 2026) : la page affiche l'information en tête, l'accord de la mairie sauf
  sur un terrain privé, et aucun bouton « Faire la démarche » ; VD4 cas faux : sans la table des sujets, VD3 le voit.
- VD5 décès d'un proche : ni « Faire la démarche », ni « vous êtes… », ni « Démolisseurs de VHU » ; VD6 fausse couche : le texte
  et le lien de l'Assurance maladie, aucune carte ; VD7 cas faux : pour « mon chien est mort », bouton et choix sont vus.
- VD9 numéro de CERFA connu du registre, sans fiche : son titre officiel et le lien du formulaire, aucune carte ; cas faux : sans
  cerfa_titres.json, le titre n'est plus là ; VD10 « mairie de Limoges » : le contact de la mairie avant ses démarches, sans
  « Votre démarche » ni « Où aller » ; cas faux : pour « carte grise », les contacts restent après les cartes.
Contrôle permanent : il ne change pas avec le moteur ; s'il échoue, la réponse d'urgence ne s'affiche plus comme avant.
"""
import functools, http.server, json, re, sys, threading
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
NUMEROS = {"17": r"(?<!\d)17(?!\d)", "114": r"(?<!\d)114(?!\d)", "3919": r"(?<!\d)3\s?919(?!\d)", "116 006": r"(?<!\d)116\s?006(?!\d)"}
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def lecture(carte):
    """(fiche attendue, numéros présents) d'après le texte et les liens de la carte « Votre démarche »."""
    fiche = carte["titre"].strip().lower().startswith("votre démarche") and carte["ids"][:1] == ["SP-F12544"] and "Violences conjugales" in carte["texte"]
    return fiche, {k: bool(re.search(v, carte["texte"])) for k, v in NUMEROS.items()}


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
    sans = json.loads(json.dumps(contacts)); sans["fiches"]["SP-F12544"] = []

    with sync_playwright() as p:
        nav = p.chromium.launch()

        def carte(q, contacts_sp=None):
            pg = nav.new_page(viewport={"width": 1280, "height": 900}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:120]))
            def route(r):
                u = r.request.url
                if not u.startswith(base): return r.fulfill(status=200, content_type="application/json", body="[]")
                if contacts_sp is not None and u.split("?")[0].endswith("/contacts_sp.json"):
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps(contacts_sp, ensure_ascii=False))
                return r.continue_()
            pg.route("**/*", route)
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden && !document.getElementById('carte-demarche').hidden", timeout=60000)
            pg.wait_for_timeout(2500)
            c = pg.evaluate("""() => { const c = document.getElementById('carte-demarche');
              return {titre: (c.querySelector('h2, h3') || {}).textContent || '', texte: c.innerText, liens: [...c.querySelectorAll('a[href]')].map((a) => a.getAttribute('href')),
                       ids: [...c.querySelectorAll('[data-id]')].map((e) => e.dataset.id)}; }""")
            pg.close(); c["err"] = err; return c

        c = carte("violences conjugales")
        fiche, nums = lecture(c)
        verifie("VD1 « violences conjugales » : « Votre démarche » est la fiche SP-F12544, avec le 17, le 114, le 3919 et le 116 006",
                fiche and all(nums.values()) and not c["err"], f"fiche {fiche}, numéros {nums}, erreurs {c['err'][:2]}")
        f = carte("violences conjugales", sans)
        fiche_f, nums_f = lecture(f)
        verifie("VD2 cas faux : contacts de SP-F12544 vidés, les numéros disparaissent et VD1 le voit", fiche_f and not all(nums_f.values()), str(nums_f))

        def brocante(q, sans_sujets=False):
            pg = nav.new_page(viewport={"width": 390, "height": 844}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:120]))
            def route(r):
                u = r.request.url
                if not u.startswith(base): return r.fulfill(status=200, content_type="application/json", body="[]")
                if sans_sujets and u.split("?")[0].endswith("/besoins.json"):
                    b = json.loads((D / "besoins.json").read_text(encoding="utf-8")); b.pop("sujets", None)
                    return r.fulfill(status=200, content_type="application/json", body=json.dumps(b, ensure_ascii=False))
                return r.continue_()
            pg.route("**/*", route)
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden", timeout=60000)
            pg.wait_for_timeout(1500)
            c = pg.evaluate("() => ({texte: document.getElementById('carte-comprendre').innerText, bouton: !document.getElementById('carte-demarche').hidden})")
            pg.close()
            return ("ne se déclare plus en mairie" in c["texte"], "autorisation d'occupation du domaine public" in c["texte"], c["bouton"], len(err))

        lus = {q: brocante(q) for q in ("Je veux organiser une brocante dans ma rue", "cerfa 13939", "organiser une brocante sur un terrain privé")}
        attendus = dict(zip(lus, ((True, True, False, 0), (True, True, False, 0), (True, False, False, 0))))
        verifie("VD3 brocante, cerfa 13939 : « ne se déclare plus en mairie » en tête, accord de la mairie sauf terrain privé, pas de « Faire la démarche »", lus == attendus, str(lus))
        verifie("VD4 cas faux : sans la table des sujets, l'information n'est plus en tête et VD3 le voit", not brocante("cerfa 13939", True)[0])

        def page_deuil(q):
            pg = nav.new_page(viewport={"width": 390, "height": 844}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:120]))
            pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.fulfill(status=200, content_type="application/json", body="[]"))
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden", timeout=60000)
            pg.wait_for_timeout(1500)
            t = pg.evaluate("() => document.getElementById('vue-reponse').innerText"); pg.close()
            return {"bouton": "Faire la démarche" in t, "choix": "vous êtes" in t, "vhu": "VHU" in t, "fiche": "Un proche est décédé" in t,
                    "ameli": "page du 29 juillet 2026" in t, "carte": bool(re.search("votre démarche|démarches possibles|où aller|contacts utiles|autres pistes", t, re.I)), "erreurs": len(err)}

        lus = {q: page_deuil(q) for q in ("mon père est mort", "j'ai perdu ma mère")}
        verifie("VD5 décès d'un proche : la fiche, sans « Faire la démarche », « vous êtes… » ni « Démolisseurs de VHU »",
                all(x["fiche"] and not (x["bouton"] or x["choix"] or x["vhu"] or x["erreurs"]) for x in lus.values()), str(lus))
        lus = {q: page_deuil(q) for q in ("fausse couche", "perte de grossesse")}
        verifie("VD6 fausse couche : le texte et le lien de l'Assurance maladie, aucune carte",
                all(x["ameli"] and not (x["bouton"] or x["choix"] or x["carte"] or x["erreurs"]) for x in lus.values()), str(lus))
        def supprimee(q):
            pg = nav.new_page(viewport={"width": 390, "height": 844}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:120]))
            pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base) else r.fulfill(status=200, content_type="application/json", body="[]"))
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled", timeout=120000)
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden", timeout=60000)
            pg.wait_for_timeout(1500)
            t = pg.evaluate("() => document.getElementById('vue-reponse').innerText"); ou = pg.evaluate("() => !document.getElementById('carte-ou').hidden"); pg.close()
            return {"liquidation": "l'inventaire n'est plus obligatoire" in t, "bloctel": "plus nécessaire de s'inscrire sur Bloctel" in t, "signalconso": "utilisez SignalConso" in t,
                    "bouton": "Faire la démarche" in t, "ou": ou, "erreurs": len(err)}

        lus = {q: supprimee(q) for q in ("vente en liquidation", "s'inscrire sur bloctel", "spam sms")}
        l, b, s = lus.values()
        verifie("VD8 vente en liquidation : l'information, ni bouton ni « Où aller » ; Bloctel : l'information et SignalConso, sans bouton ; cas faux « spam sms » : bouton gardé, pas la phrase",
                l["liquidation"] and not (l["bouton"] or l["ou"]) and b["bloctel"] and b["signalconso"] and not b["bouton"] and s["bouton"] and not s["bloctel"]
                and not any(x["erreurs"] for x in lus.values()), str(lus))
        x = page_deuil("mon chien est mort")
        verifie("VD7 cas faux : « mon chien est mort » garde le bouton et le choix du public, et le contrôle les voit", x["bouton"] and x["choix"], str(x))
        def numero_mairie(q, sans_titres=False):
            pg = nav.new_page(viewport={"width": 390, "height": 844}); err = []
            pg.on("pageerror", lambda e: err.append(str(e)[:120]))
            def route(r):
                u = r.request.url
                if not u.startswith(base): return r.fulfill(status=200, content_type="application/json", body="[]")
                if sans_titres and u.split("?")[0].endswith("/cerfa_titres.json"): return r.fulfill(status=200, content_type="application/json", body='{"titres":{}}')
                return r.continue_()
            pg.route("**/*", route)
            pg.goto(base + "trouver-sa-demarche.html", timeout=120000)
            pg.wait_for_function("() => !document.getElementById('chercher').disabled && Moteur.lieux('Limoges').lieux.length", timeout=120000)
            pg.evaluate("(q) => { document.getElementById('q').value = q; document.getElementById('chercher').click(); }", q)
            pg.wait_for_function("() => !document.getElementById('vue-reponse').hidden", timeout=60000)
            pg.wait_for_timeout(1500)
            c = pg.evaluate("""() => { const v = (id) => !document.getElementById(id).hidden, c = document.getElementById('contacts');
              return {texte: document.getElementById('rep-texte').innerText, lien: [...document.querySelectorAll('#rep-texte a')].map((a) => a.href).join(' '),
                      cartes: ['carte-demarche', 'carte-possibles', 'carte-aussi', 'carte-ou', 'carte-comprendre'].filter(v), contacts: v('contacts') ? c.innerText : '',
                      avant: !!(c.compareDocumentPosition(document.getElementById('carte-demarche')) & Node.DOCUMENT_POSITION_FOLLOWING)}; }""")
            pg.close(); c["erreurs"] = err; return c

        x, f = numero_mairie("cerfa 10061"), numero_mairie("cerfa 10061", True)
        verifie("VD9 « cerfa 10061 », sans fiche : titre officiel et lien du formulaire, aucune carte ; cas faux : sans les titres, il n'est plus là",
                "dépôt légal" in x["texte"] and "formulaires.service-public.gouv.fr/cerfas/10061" in x["lien"] and not x["cartes"] and not x["erreurs"] and "dépôt légal" not in f["texte"] and "ne porte le numéro 10061. Cherchez plutôt par le nom du formulaire." in f["texte"], str((x, f)))
        x, f = numero_mairie("mairie de Limoges"), numero_mairie("carte grise")
        verifie("VD10 « mairie de Limoges » : contact de la mairie d'abord, puis ses démarches ; cas faux : « carte grise » garde les contacts après les cartes",
                x["avant"] and "Contact de la mairie" in x["contacts"].replace("CONTACT DE LA MAIRIE", "Contact de la mairie") and "Limoges" in x["contacts"] and x["cartes"] == ["carte-possibles"] and not x["erreurs"] and not f["avant"], str((x, f["avant"])))
        nav.close()
    srv.shutdown()


if __name__ == "__main__":
    main()
    print("« Votre démarche » (violences conjugales, brocante, décès, démarches supprimées) : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
