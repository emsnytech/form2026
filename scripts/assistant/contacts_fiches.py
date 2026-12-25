#!/usr/bin/env python3
"""Produit donnees/assistant/contacts_sp.json : le « Où s'adresser » de chaque fiche service-public de l'index.

Source : les fichiers XML des fiches (DILA, service-public.gouv.fr, licence ouverte), balises <OuSAdresser>, lus dans le
dossier brut de l'export (exception prévue par la règle du README, comme build_index.py). Pour chaque lieu, dans l'ordre de
la fiche : son titre ; le type de guichet de l'Annuaire (« pivot »), qui sert à chercher le guichet de la commune ; le lien
de la fiche (outil officiel de recherche ou page de contact) ; les coordonnées publiées (chapitres « Par téléphone », « Par
courrier »…, texte de la fiche) ; la description du lieu (« d » : paragraphes placés avant le premier chapitre, par exemple
« Écoute, informe et oriente les femmes victimes de violences, et les témoins de ces violences. »). Un service en ligne (R…)
prend le « Où s'adresser » de la fiche la plus précise qui le cite.
Les blocs « Qui peut m'aider » (<QuiPeutMAider>) de la fiche sont écrits à part, dans « aide » (mêmes champs ; « cplt » : le
complément propre à la fiche) : l'affichage « Où s'adresser » ne les lit pas ; les encarts d'urgence et leur contrôle s'en
servent (consigne violences, 25 décembre 2026).

    python3 scripts/assistant/contacts_fiches.py [--carto ~/Documents/cartographie]
"""
import argparse, glob, hashlib, html, json, os, re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
INDEX = RACINE / "donnees" / "assistant" / "index.json"
SORTIE = RACINE / "donnees" / "assistant" / "contacts_sp.json"


# Courriels de personnes nommées publiés par une fiche : retirés (aucune coordonnée personnelle publiée). Les autres
# adresses de forme « mot.mot@ » sont des boîtes de service, relues le 25 décembre 2026 ; toute nouvelle est signalée.
# Le script ne porte aucune adresse en clair (retirer_contacts.py --check) : empreintes SHA-256 (16 premiers caractères) de
# l'adresse en minuscules. Pour en ajouter une : python3 -c "import hashlib;print(hashlib.sha256(input().strip().lower().encode()).hexdigest()[:16])"
COURRIELS_NOMINATIFS = {"50091a877d760418", "3ff295fe0e8f1f87"}
COURRIELS_SERVICE = {"a3a3b61e45badff1", "5be869e724763602", "6fb50161b5e33cbd", "e685b009d9bdbdd1", "43613938728434bc", "0b1b2007854b9022", "54717aceac70ead6", "f778ba8fd7168272", "ab5e8534805420e6", "afdb6338c7dedf1e", "9ebbd6a08cd2951c", "756e17391d81d6a3"}
COURRIEL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
A_VERIFIER = set()


def empreinte(c): return hashlib.sha256(c.lower().encode()).hexdigest()[:16]


def sans_nominatif(x):
    def r(m):
        c = m.group(0).lower()
        e = empreinte(c)
        if e in COURRIELS_NOMINATIFS: return "[adresse électronique retirée]"
        if re.match(r"^[a-zà-ÿ-]+\.[a-zà-ÿ-]+@", c) and e not in COURRIELS_SERVICE: A_VERIFIER.add(c)
        return m.group(0)
    return COURRIEL.sub(r, x)


def texte(s):
    s = re.sub(r"<LienExterne\b[^>]*>(.*?)</LienExterne>", r"\1", s or "", flags=re.S)
    return sans_nominatif(" ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split()))


def chapitres(t):
    """[titre du chapitre, texte, lien] ; un texte sans chapitre donne un chapitre sans titre."""
    out = []
    for c in re.findall(r"<Chapitre>(.*?)</Chapitre>", t, re.S) or [t]:
        ti = re.search(r"^\s*<Titre>(.*?)</Titre>", c, re.S)
        corps = c[ti.end():] if ti else c
        lien = re.search(r'<LienExterne\b[^>]*URL="([^"]+)"', corps)
        x = texte(corps)
        if x: out.append([texte(ti.group(1)) if ti else "", x[:400], sans_nominatif(html.unescape(lien.group(1))) if lien else ""])
    return out


def description(t):
    """Paragraphes du texte d'un lieu placés avant son premier chapitre ; vide si le lieu n'a pas de chapitre (son texte
    entier est alors déjà le chapitre sans titre de « ch »)."""
    i = t.find("<Chapitre>")
    return texte(t[:i])[:400] if i > 0 else ""


def lieux(x, balise="OuSAdresser"):
    l = []
    for o in re.findall(rf"<{balise}\b.*?</{balise}>", x, re.S):
        ti = re.search(r"<Titre>(.*?)</Titre>", o, re.S)
        pv = re.findall(r"<PivotLocal>(.*?)</PivotLocal>", o)
        web = re.search(r'<RessourceWeb\b[^>]*URL="([^"]+)"', o)
        tx = re.search(r"<Texte>(.*?)</Texte>", o, re.S)
        e = {"t": texte(ti.group(1)) if ti else ""}
        if pv: e["pivot"] = pv
        # Le lien « navigation » de l'Annuaire ne fait que répéter le pivot.
        if web and not (pv and "lannuaire.service-public.gouv.fr/navigation/" in web.group(1)): e["url"] = html.unescape(web.group(1))
        if tx:
            ch = chapitres(tx.group(1))
            if ch: e["ch"] = ch
            d = description(tx.group(1))
            if d: e["d"] = d
        cp = re.search(r"<Complement>(.*?)</Complement>", o, re.S)
        if cp and balise == "QuiPeutMAider" and texte(cp.group(1)): e["cplt"] = texte(cp.group(1))[:300]
        if e["t"] and len(e) > 1 and e not in l: l.append(e)
    return l


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    a = ap.parse_args()
    ix = json.load(open(INDEX, encoding="utf-8"))
    xml = {}
    for d in ("extracted_part", "extracted_pro", "extracted_asso"):
        for f in glob.glob(a.carto + "/dila/raw/" + d + "/F*.xml"): xml.setdefault(os.path.basename(f)[:-4], []).append(f)
    out, aide = {}, {}
    for r in ix:
        if r["k"] == "sp" and r["id"].startswith("SP-F") and r["id"][3:] in xml:
            x = open(xml[r["id"][3:]][0], encoding="utf-8", errors="ignore").read()
            l = lieux(x)
            if l: out[r["id"]] = l
            q = lieux(x, "QuiPeutMAider")
            if q: aide[r["id"]] = q
    citants = {}
    for r in ix:
        if r["id"] in out:
            for i in r.get("res", []): citants.setdefault(i, []).append(r)
    for i, l in citants.items():
        if i not in out: out[i] = out[sorted(l, key=lambda f: (len(f.get("res", [])), int(f["id"][4:])))[0]["id"]]
    date = json.load(open(a.carto + "/dila/export_dila.json", encoding="utf-8")).get("particuliers", {}).get("date", "") if os.path.exists(a.carto + "/dila/export_dila.json") else ""
    # Un lieu cité par plusieurs fiches n'est écrit qu'une fois : « lieux », puis, par fiche, les numéros de ses lieux.
    table, num = [], {}
    for l in list(out.values()) + list(aide.values()):
        for e in l:
            k = json.dumps(e, ensure_ascii=False, sort_keys=True)
            if k not in num: num[k] = len(table); table.append(e)
    fiches = {i: [num[json.dumps(e, ensure_ascii=False, sort_keys=True)] for e in l] for i, l in sorted(out.items())}
    aides = {i: [num[json.dumps(e, ensure_ascii=False, sort_keys=True)] for e in l] for i, l in sorted(aide.items())}
    SORTIE.write_text(json.dumps({"source": "Fiches service-public.gouv.fr (DILA), rubrique « Où s'adresser »", "date_export": date,
                                  "lieux": table, "fiches": fiches, "aide": aides}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for c in sorted(A_VERIFIER): print(f"À vérifier : un courriel d'allure nominative, empreinte {empreinte(c)} (à ranger dans COURRIELS_NOMINATIFS ou COURRIELS_SERVICE)")
    print(f"{len(out)} fiches ou services en ligne avec un « Où s'adresser » ; {len(aide)} fiches avec un « Qui peut m'aider » ; {SORTIE.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    main()
