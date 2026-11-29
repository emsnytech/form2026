#!/usr/bin/env python3
"""Produit donnees/assistant/contacts_sp.json : le « Où s'adresser » de chaque fiche service-public de l'index.

Source : les fichiers XML des fiches (DILA, service-public.gouv.fr, licence ouverte), balises <OuSAdresser>, lus dans le
dossier brut de l'export (exception prévue par la règle du README, comme build_index.py). Pour chaque lieu, dans l'ordre de
la fiche : son titre ; le type de guichet de l'Annuaire (« pivot »), qui sert à chercher le guichet de la commune ; le lien
de la fiche (outil officiel de recherche ou page de contact) ; les coordonnées publiées (chapitres « Par téléphone », « Par
courrier »…, texte de la fiche). Un service en ligne (R…) prend le « Où s'adresser » de la fiche la plus précise qui le cite.

    python3 scripts/assistant/contacts_fiches.py [--carto ~/Documents/cartographie]
"""
import argparse, glob, html, json, os, re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
INDEX = RACINE / "donnees" / "assistant" / "index.json"
SORTIE = RACINE / "donnees" / "assistant" / "contacts_sp.json"


def texte(s):
    s = re.sub(r"<LienExterne\b[^>]*>(.*?)</LienExterne>", r"\1", s or "", flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def chapitres(t):
    """[titre du chapitre, texte, lien] ; un texte sans chapitre donne un chapitre sans titre."""
    out = []
    for c in re.findall(r"<Chapitre>(.*?)</Chapitre>", t, re.S) or [t]:
        ti = re.search(r"^\s*<Titre>(.*?)</Titre>", c, re.S)
        corps = c[ti.end():] if ti else c
        lien = re.search(r'<LienExterne\b[^>]*URL="([^"]+)"', corps)
        x = texte(corps)
        if x: out.append([texte(ti.group(1)) if ti else "", x[:400], html.unescape(lien.group(1)) if lien else ""])
    return out


def lieux(x):
    l = []
    for o in re.findall(r"<OuSAdresser\b.*?</OuSAdresser>", x, re.S):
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
    out = {}
    for r in ix:
        if r["k"] == "sp" and r["id"].startswith("SP-F") and r["id"][3:] in xml:
            l = lieux(open(xml[r["id"][3:]][0], encoding="utf-8", errors="ignore").read())
            if l: out[r["id"]] = l
    citants = {}
    for r in ix:
        if r["id"] in out:
            for i in r.get("res", []): citants.setdefault(i, []).append(r)
    for i, l in citants.items():
        if i not in out: out[i] = out[sorted(l, key=lambda f: (len(f.get("res", [])), int(f["id"][4:])))[0]["id"]]
    date = json.load(open(a.carto + "/dila/export_dila.json", encoding="utf-8")).get("particuliers", {}).get("date", "") if os.path.exists(a.carto + "/dila/export_dila.json") else ""
    # Un lieu cité par plusieurs fiches n'est écrit qu'une fois : « lieux », puis, par fiche, les numéros de ses lieux.
    table, num = [], {}
    for l in out.values():
        for e in l:
            k = json.dumps(e, ensure_ascii=False, sort_keys=True)
            if k not in num: num[k] = len(table); table.append(e)
    fiches = {i: [num[json.dumps(e, ensure_ascii=False, sort_keys=True)] for e in l] for i, l in sorted(out.items())}
    SORTIE.write_text(json.dumps({"source": "Fiches service-public.gouv.fr (DILA), rubrique « Où s'adresser »", "date_export": date,
                                  "lieux": table, "fiches": fiches}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(out)} fiches ou services en ligne avec un « Où s'adresser » ; {SORTIE.stat().st_size // 1024} Ko")


if __name__ == "__main__":
    main()
