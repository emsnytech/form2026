#!/usr/bin/env python3
"""Produit donnees/assistant/contacts_dn/<nn>.json (le contact du service publié pour chaque démarche de Démarche Numérique)
et donnees/assistant/limites_dn.json (sa date limite de dépôt, et les démarches devenues introuvables).

Source : la page publique de chaque démarche publiée (demarche.numerique.gouv.fr/commencer/<slug>, données publiques sous
licence Etalab 2.0), encadré « Cette démarche est gérée par » : nom du service, adresse, page de contact, courriel,
téléphone, horaires ; et la ligne « Date limite : … » sous le bouton « Commencer la démarche » (date de clôture saisie par
l'administration). Le descriptif ouvert de la plateforme (data.gouv.fr) ne publie que le nom et le SIRET du service, et
pour la clôture seulement dateFermeture, remplie une fois la démarche close. Une page qui renvoie vers « /fermeture/ »
(démarche close depuis l'export, avec sa date de clôture) ou vers « /introuvable/ » (dépubliée) est notée comme telle.

Adresse du service : géocodée par l'API de géocodage de la Géoplateforme (IGN, licence ouverte), seulement quand elle
porte un code postal et que le résultat est sûr (score d'au moins 0,6, même code postal, ou même département pour une
adresse Cedex de métropole ; boîte postale et « Cedex » retirés de la requête) ; sinon, pas de point sur la carte.

Règles : un numéro de remplissage (huit derniers chiffres identiques, suite de chiffres ou de paires qui montent ou descendent d'un en un), un courriel d'un domaine d'exemple ou « ne-pas-repondre »
n'est pas gardé, ni une adresse sans code postal ni numéro de voie (« adresse », nom du service répété), ni un nom d'agent (civilité : le segment du nom est retiré, l'adresse ou les horaires ne sont pas gardés) ; un contact sans adresse, page de contact, courriel ni téléphone n'est pas gardé ; le nom « service, organisme » n'est pas répété quand les deux sont identiques. Rien n'est écrit à la main.

La page affiche le contact dans le bloc de chaque démarche, avant le guichet de l'Annuaire ; elle masque une démarche dont
la date limite est passée ou qui est introuvable, et affiche « Dépôt jusqu'au JJ/MM/AAAA ». Un fichier par reste du numéro divisé par 20,
chargé seulement quand il sert.

    python3 scripts/assistant/contacts_demarches.py [--cache <fichier.jsonl>] [--age 25] [--fils 2] [--pause 0.5] [--limite N]
Relançable : le cache (hors dépôt) garde ce qui a été lu ; une lecture interrompue reprend où elle s'est arrêtée, et une
page lue il y a plus de --age jours est relue. Débit modéré : --fils lectures en parallèle, --pause secondes après chacune
(par défaut 2 et 0,5 : environ une page par seconde, 3 h 30 pour l'ensemble ; mesuré le 29 novembre 2026 : --fils 4
--pause 0.3 lit l'ensemble en 1 h 15 environ). La date de relevé (la plus récente) est
écrite dans chaque fichier et reprise dans la note « Comment ça marche ».
"""
import argparse, concurrent.futures, datetime, html, json, os, re, sys, threading, time, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
INDEX = RACINE / "donnees" / "assistant" / "index.json"
DOSSIER = RACINE / "donnees" / "assistant" / "contacts_dn"
PAGE = "https://demarche.numerique.gouv.fr/commencer/"
UA = {"User-Agent": "form2026-repertoire"}
CHAMPS = ["nom", "adresse", "contact", "courriel", "tel", "horaires", "lat", "lon"]
VERSION = 6  # version du lecteur : le cache ne garde que les lectures de cette version (6 : + durée de remplissage, public visé)
LIMITES = RACINE / "donnees" / "assistant" / "limites_dn.json"
GEOCODAGE = "https://data.geopf.fr/geocodage/search/csv"
MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}


def date_limite(page):
    """« Date limite : 31 décembre 2026 à 23 h 59 (heure de Paris). » → « 2026-12-31T23:59 » ; « » si absente."""
    m = re.search(r"Date limite[\s\u00a0\u202f]*:[\s\u00a0]*(\d{1,2})(?:er)?[\s\u00a0]+([a-zéû]+)[\s\u00a0]+(\d{4})"
                  r"(?:[\s\u00a0]+à[\s\u00a0]+(\d{1,2})[\s\u00a0]*h[\s\u00a0]*(\d{2})?)?", html.unescape(page), re.I)
    if not m or m.group(2).lower() not in MOIS: return ""
    j, mo, an = int(m.group(1)), MOIS[m.group(2).lower()], int(m.group(3))
    h, mi = int(m.group(4) or 23), int(m.group(5) or (59 if not m.group(4) else 0))
    try: return datetime.datetime(an, mo, j, h, mi).strftime("%Y-%m-%dT%H:%M")
    except ValueError: return ""


def duree_page(page):
    """« Temps de remplissage estimé : 20 min (variable…) » → 20 (minutes) ; None si absent."""
    m = re.search(r"Temps de remplissage estimé[\s\u00a0]*:[\s\u00a0]*(?:(\d+)[\s\u00a0]*h)?[\s\u00a0]*(?:(\d+)[\s\u00a0]*min)?", html.unescape(page))
    if not m or not (m.group(1) or m.group(2)): return None
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


def cible_page(page):
    """Texte de l'accordéon « À qui s'adresse la démarche ? » ; « » si absent."""
    m = re.search(r"À qui s[’']adresse la démarche[\s\u00a0]*\?\s*</button>\s*</h\d>\s*<div[^>]*>(.*?)</div>", page, re.S)
    return texte(m.group(1))[:600] if m else ""


def date_close(page):
    """Page « /fermeture/ » : « La démarche … est close depuis le 24 novembre 2026 » → « 2026-11-24 » ; « » si absente."""
    m = re.search(r"est close depuis le[\s\u00a0]+(\d{1,2})(?:er)?[\s\u00a0]+([a-zéû]+)[\s\u00a0]+(\d{4})", html.unescape(page), re.I)
    if not m or m.group(2).lower() not in MOIS: return ""
    try: return datetime.date(int(m.group(3)), MOIS[m.group(2).lower()], int(m.group(1))).isoformat()
    except ValueError: return ""


def geocoder(adresses, cache):
    """{adresse: (lat, lon)} pour les adresses sûres, par lots, avec un cache hors dépôt (adresse → résultat)."""
    memo = json.loads(Path(cache).read_text(encoding="utf-8")) if os.path.exists(cache) else {}
    # Clé du cache : l'adresse publiée ; requête : sans boîte postale (BP, CS, TSA) ni « Cedex », qui égarent le géocodage.
    # Adresse Cedex : son code postal est propre au service ; la requête garde la ville, sans ce code.
    def requete(a):
        q = re.sub(r"(?i)\b(BP|CS|TSA)\s*\d+|\bcedex\b(\s*\d+)?", " ", a)
        if re.search(r"(?i)cedex", a) and not re.search(r"(?<!\d)9[78]\d{3}(?!\d)", a): q = re.sub(r"(?<!\d)\d{5}(?!\d)", " ", q)
        return re.sub(r"[\s,]*,[\s,]*", ", ", re.sub(r"\s+", " ", q)).strip(" ,-")
    a_faire = [a for a in sorted(set(adresses)) if (a not in memo or memo[a] is None) and re.search(r"(?<!\d)\d{5}(?!\d)", a)]
    for k in range(0, len(a_faire), 1000):
        lot = a_faire[k:k + 1000]
        corps = "adresse,origine\n" + "".join('"' + requete(x).replace('"', "'") + '","' + x.replace('"', "'") + '"\n' for x in lot)
        b = "----form2026" + str(k)
        donnees = (f"--{b}\r\nContent-Disposition: form-data; name=\"data\"; filename=\"a.csv\"\r\nContent-Type: text/csv\r\n\r\n{corps}\r\n"
                   f"--{b}\r\nContent-Disposition: form-data; name=\"columns\"\r\n\r\nadresse\r\n--{b}--\r\n").encode("utf-8")
        try:
            rep = urllib.request.urlopen(urllib.request.Request(GEOCODAGE, data=donnees, headers={**UA, "Content-Type": f"multipart/form-data; boundary={b}"}), timeout=300).read().decode("utf-8")
        except Exception as e:
            print(f"géocodage : lot {k} en échec ({e})", file=sys.stderr); continue
        import csv, io
        for l in csv.DictReader(io.StringIO(rep)):
            # Code postal : le nombre à cinq chiffres qui n'est pas un numéro de boîte postale (« CS 71046 »).
            cp = re.search(r"(?<!\d)(\d{5})(?!\d)", re.sub(r"(?i)\b(BP|CS|TSA)\s*\d+", " ", l["origine"])); rp = l.get("result_postcode") or ""
            # Même code postal ; pour une adresse Cedex (code propre au service), même département.
            # Outre-mer (97…, 98…) : code postal exact seulement (les deux premiers chiffres ne désignent pas un territoire).
            meme = cp and (rp == cp.group(1) or (re.search(r"(?i)cedex", l["origine"]) and not cp.group(1).startswith(("97", "98")) and rp[:2] == cp.group(1)[:2]))
            ok = l.get("result_score") and float(l["result_score"]) >= 0.6 and meme and l.get("latitude")
            memo[l["origine"]] = [round(float(l["latitude"]), 5), round(float(l["longitude"]), 5)] if ok else None
        time.sleep(1)
    Path(cache).write_text(json.dumps(memo, ensure_ascii=False), encoding="utf-8")
    return {a: v for a, v in memo.items() if v}


def texte(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s or "")).split())


VOIE = re.compile(r"\b(rue|avenue|av\.|boulevard|bd|place|quai|chemin|all[ée]e|route|impasse|cours|square|esplanade|parvis|rond-point|"
                  r"voie|promenade|passage|cit[ée]|lieu-dit|BP|CS|TSA)\b", re.I)


def adresse_valide(a):
    """Une adresse : un code postal, ou un numéro et une voie ; pas « adresse » ni le seul nom d'un service."""
    a = (a or "").strip()
    return a if re.search(r"(?<!\d)\d{5}(?!\d)", a) or (VOIE.search(a) and re.search(r"\d", a)) else ""


def tel_valide(t):
    d = re.sub(r"\D", "", t or "")
    if d.startswith("33"): d = "0" + d[2:]
    if len(d) < 4: return ""
    q = d[-8:]
    if len(d) == 10:
        chiffres = "".join(map(str, range(10)))
        if len(set(q)) == 1 or q in chiffres or q in chiffres[::-1]: return ""
        # Suite de paires qui montent ou descendent d'un en un : numéro de remplissage.
        p = [int(d[i:i + 2]) for i in range(0, 10, 2)]
        if len({b - a for a, b in zip(p, p[1:])}) == 1 and abs(p[1] - p[0]) == 1: return ""
    return t.strip()


def courriel_valide(c):
    c = (c or "").strip()
    # Une adresse qui demande de ne pas répondre n'est pas un contact.
    return "" if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", c, re.I) or re.search(r"@(exemple|example|test|domaine|mail)\.", c, re.I) \
        or re.search(r"^(ne[._-]?pas[._-]?repondre|no[._-]?reply|do[._-]?not[._-]?reply|nepasrepondre)", c, re.I) else c


CIVILITE = re.compile(r"(?<![\w])(M\.|Mr\.?|Mme|Mlle|Madame|Monsieur|Mademoiselle)(?![\w])|attention de", re.I)


def sans_personne(c):
    """Aucun nom d'agent : le segment du nom qui porte une civilité est retiré ; une adresse ou des horaires qui en portent une
    ne sont pas gardés (ils mêlent souvent nom et téléphone direct)."""
    if CIVILITE.search(c.get("nom") or ""):
        c["nom"] = ", ".join(x for x in re.split(r"\s+-\s+|,\s*", c["nom"]) if x.strip() and not CIVILITE.search(x))
    for k in ("adresse", "horaires"):
        if CIVILITE.search(c.get(k) or ""): c[k] = ""
    return c


def lire(page):
    """Contact de l'encadré « Cette démarche est gérée par », ou None."""
    m = re.search(r"id='contact_information'>(.*?)</dl>\s*</div>|id='contact_information'>(.*?)(?=<div class='fr-col-12)", page, re.S)
    if not m: return None
    b = m.group(1) or m.group(2)
    tete = re.search(r"Cette démarche est gérée par</h3>\s*<div lang='fr'>(.*?)</div>", b, re.S)
    nom = adr = ""
    if tete:
        t = tete.group(1)
        # Adresse : tous les paragraphes (« 35 rue de la Vallée » puis « 80 000 AMIENS ») ; code postal écrit « 80 000 » → « 80000 ».
        adr = ", ".join(x for x in (texte(a) for a in re.findall(r"<p[^>]*>(.*?)</p>", t, re.S)) if x)
        adr = re.sub(r"(?<!\d)(\d{2})[\s\u00a0](\d{3})(?!\d)", r"\1\2", adr)
        nom = texte(re.sub(r"<p[^>]*>.*?</p>", "", t, flags=re.S))
        p = [x.strip() for x in nom.split(",")]
        if len(p) == 2 and p[0].lower() == p[1].lower(): nom = p[0]
    contact = re.search(r'<a title="Consultez la page de contact[^"]*"[^>]*href="([^"]+)"', b)
    mail = re.search(r'href="mailto:([^"]+)"', b)
    tel = re.search(r'href="tel:[^"]*">([^<]+)</a>', b)
    # Libellés suivis d'une espace insécable (« Horaires\u00a0: »).
    hor = re.search(r"Horaires[\s\u00a0\u202f]*:</span>\s*</dt>\s*<dd>(.*?)</dd>", b, re.S)
    r = {"nom": nom, "adresse": adr, "contact": html.unescape(contact.group(1)) if contact else "",
         "courriel": courriel_valide(html.unescape(mail.group(1)) if mail else ""), "tel": tel_valide(texte(tel.group(1)) if tel else ""),
         "horaires": texte(hor.group(1)) if hor else ""}
    if not r["contact"].startswith(("http://", "https://")): r["contact"] = ""
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache", default=os.path.expanduser("~/Documents/cartographie/assistant/contacts_dn_cache.jsonl"))
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--age", type=int, default=25, help="relire les pages lues il y a plus de N jours")
    ap.add_argument("--fils", type=int, default=2, help="lectures en parallèle")
    ap.add_argument("--pause", type=float, default=0.5, help="pause après chaque lecture, en secondes")
    a = ap.parse_args()
    dn = [(x["id"], x["u"]) for x in json.load(open(INDEX, encoding="utf-8")) if x["k"] == "dn" and x.get("u")]
    if a.limite: dn = dn[: a.limite]
    lus = {}
    limite = (datetime.date.today() - datetime.timedelta(days=a.age)).isoformat()
    if os.path.exists(a.cache):
        for l in open(a.cache, encoding="utf-8"):
            x = json.loads(l)
            if x.get("v") == VERSION and x.get("date", "") >= limite: lus[x["id"]] = x
    verrou = threading.Lock(); f = open(a.cache, "a", encoding="utf-8")

    def une(i, u):
        for essai in range(3):
            try:
                r = urllib.request.urlopen(urllib.request.Request(PAGE + u, headers=UA), timeout=60)
                p = r.read().decode("utf-8", "ignore")
                if "/introuvable/" in r.geturl(): x = {"id": i, "c": None, "introuvable": True}
                elif "/fermeture/" in r.geturl(): x = {"id": i, "c": None, "close": date_close(p) or True}
                else: x = {"id": i, "c": lire(p), "lim": date_limite(p), "duree": duree_page(p), "cible": cible_page(p)}
                x.update({"date": datetime.date.today().isoformat(), "v": VERSION}); break
            except urllib.error.HTTPError as e:
                x = {"id": i, "c": None, "erreur": e.code, "date": datetime.date.today().isoformat(), "v": VERSION}; break
            except Exception as e:
                x = None; time.sleep(5)
        if x:
            with verrou: f.write(json.dumps(x, ensure_ascii=False) + "\n"); f.flush(); lus[i] = x
        time.sleep(a.pause)

    reste = [(i, u) for i, u in dn if i not in lus]
    print(f"{len(dn)} démarches, {len(reste)} à lire", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max(1, a.fils)) as ex:
        for k, _ in enumerate(ex.map(lambda t: une(*t), reste)):
            if k % 500 == 0: print(k, file=sys.stderr)
    f.close()
    ids = {i for i, _ in dn}
    parts, dates = {}, set()
    lim = {i: x["lim"] for i, x in lus.items() if i in ids and x.get("lim")}
    introuvables = sorted(i for i, x in lus.items() if i in ids and x.get("introuvable"))
    closes = {i: (x["close"] if isinstance(x["close"], str) else "") for i, x in lus.items() if i in ids and x.get("close")}
    geo = geocoder([adresse_valide((x.get("c") or {}).get("adresse")) for i, x in lus.items() if i in ids and x.get("c")], a.cache + ".geo.json")
    for i, x in lus.items():
        if i not in ids or not x.get("c"): continue
        c = x["c"]; c["tel"] = tel_valide(c.get("tel")); c["courriel"] = courriel_valide(c.get("courriel"))
        c = sans_personne(c)
        if not adresse_valide(c.get("adresse")): c["adresse"] = ""
        # Un nom seul (ou des horaires seuls) ne permet pas de joindre le service : pas de contact, l'Annuaire prend le relais.
        if not any(c.get(k) for k in ("adresse", "contact", "courriel", "tel")): continue
        c["lat"], c["lon"] = geo.get(c.get("adresse"), ["", ""])
        parts.setdefault(f"{int(i[3:]) % 20:02d}", {})[i] = [c.get(k, "") for k in CHAMPS]; dates.add(x["date"])
    DOSSIER.mkdir(exist_ok=True)
    for k in range(20):
        n = f"{k:02d}"
        (DOSSIER / f"{n}.json").write_text(json.dumps({"source": "Démarche Numérique, page publique de chaque démarche (encadré « Cette démarche est gérée par »), licence Etalab 2.0",
            "date_extraction": max(dates) if dates else "", "champs": CHAMPS, "demarches": dict(sorted(parts.get(n, {}).items()))},
            ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    LIMITES.write_text(json.dumps({"source": "Démarche Numérique, page publique de chaque démarche (« Date limite : … » ; renvoi vers « introuvable »), licence Etalab 2.0",
        "date_extraction": max(dates) if dates else "", "limites": dict(sorted(lim.items())), "closes": dict(sorted(closes.items())), "introuvables": introuvables},
        ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    n = sum(len(v) for v in parts.values()); ng = sum(1 for v in parts.values() for c in v.values() if c[CHAMPS.index("lat")] != "")
    print(f"{n} démarches avec un contact publié sur {len(dn)} (dont {ng} avec un point sur la carte) ; {len(lim)} dates limites, {len(closes)} closes, {len(introuvables)} introuvables ; lues du {min(dates) if dates else ''} au {max(dates) if dates else ''}")


if __name__ == "__main__":
    main()
