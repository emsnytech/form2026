#!/usr/bin/env python3
"""Produit donnees/assistant/contacts_dn/<nn>.json : le contact du service publié pour chaque démarche de Démarche Numérique.

Source : la page publique de chaque démarche publiée (demarche.numerique.gouv.fr/commencer/<slug>, données publiques sous
licence Etalab 2.0), encadré « Cette démarche est gérée par » : nom du service, adresse, page de contact, courriel,
téléphone, horaires. Le descriptif ouvert de la plateforme (data.gouv.fr) ne publie que le nom et le SIRET du service.

Règles : un numéro de remplissage (huit derniers chiffres identiques, suite de chiffres ou de paires qui montent ou descendent d'un en un), un courriel d'un domaine d'exemple ou « ne-pas-repondre »
n'est pas gardé, ni une adresse sans code postal ni numéro de voie (« adresse », nom du service répété), ni un nom d'agent (civilité : le segment du nom est retiré, l'adresse ou les horaires ne sont pas gardés) ; un contact sans adresse, page de contact, courriel ni téléphone n'est pas gardé ; le nom « service, organisme » n'est pas répété quand les deux sont identiques. Rien n'est écrit à la main.

« Contacts utiles » s'en sert en premier, avant le guichet de l'Annuaire. Un fichier par reste du numéro divisé par 20,
chargé seulement quand il sert.

    python3 scripts/assistant/contacts_demarches.py [--cache <fichier.jsonl>] [--age 25] [--fils 2] [--pause 0.5] [--limite N]
Relançable : le cache (hors dépôt) garde ce qui a été lu ; une lecture interrompue reprend où elle s'est arrêtée, et une
page lue il y a plus de --age jours est relue. Débit modéré : --fils lectures en parallèle, --pause secondes après chacune
(par défaut 2 et 0,5 : environ 4 pages par seconde, une heure pour l'ensemble). La date de relevé (la plus récente) est
écrite dans chaque fichier et reprise dans la note « Comment ça marche ».
"""
import argparse, concurrent.futures, datetime, html, json, os, re, sys, threading, time, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
INDEX = RACINE / "donnees" / "assistant" / "index.json"
DOSSIER = RACINE / "donnees" / "assistant" / "contacts_dn"
PAGE = "https://demarche.numerique.gouv.fr/commencer/"
UA = {"User-Agent": "form2026-repertoire"}
CHAMPS = ["nom", "adresse", "contact", "courriel", "tel", "horaires"]
VERSION = 2  # version du lecteur : le cache ne garde que les lectures de cette version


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
        a = re.search(r"<p[^>]*>(.*?)</p>", t, re.S)
        adr = texte(a.group(1)) if a else ""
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
                p = urllib.request.urlopen(urllib.request.Request(PAGE + u, headers=UA), timeout=60).read().decode("utf-8", "ignore")
                x = {"id": i, "c": lire(p), "date": datetime.date.today().isoformat(), "v": VERSION}; break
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
    for i, x in lus.items():
        if i not in ids or not x.get("c"): continue
        c = x["c"]; c["tel"] = tel_valide(c.get("tel")); c["courriel"] = courriel_valide(c.get("courriel"))
        c = sans_personne(c)
        if not adresse_valide(c.get("adresse")): c["adresse"] = ""
        # Un nom seul (ou des horaires seuls) ne permet pas de joindre le service : pas de contact, l'Annuaire prend le relais.
        if not any(c.get(k) for k in ("adresse", "contact", "courriel", "tel")): continue
        parts.setdefault(f"{int(i[3:]) % 20:02d}", {})[i] = [c.get(k, "") for k in CHAMPS]; dates.add(x["date"])
    DOSSIER.mkdir(exist_ok=True)
    for k in range(20):
        n = f"{k:02d}"
        (DOSSIER / f"{n}.json").write_text(json.dumps({"source": "Démarche Numérique, page publique de chaque démarche (encadré « Cette démarche est gérée par »), licence Etalab 2.0",
            "date_extraction": max(dates) if dates else "", "champs": CHAMPS, "demarches": dict(sorted(parts.get(n, {}).items()))},
            ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    n = sum(len(v) for v in parts.values())
    print(f"{n} démarches avec un contact publié sur {len(dn)} ; lues du {min(dates) if dates else ''} au {max(dates) if dates else ''}")


if __name__ == "__main__":
    main()
