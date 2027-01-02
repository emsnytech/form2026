#!/usr/bin/env python3
"""Extrait, en flux, les champs du formulaire de chaque démarche du descriptif ouvert de Démarche Numérique (data.gouv.fr).

    python3 scripts/assistant/extraire_champs.py <export>.json[.gz] <cartographie>/assistant/champs_export.jsonl [<details>.jsonl]

Une ligne par démarche : [numéro, [[type, libellé, obligatoire], …]], champs des blocs répétables compris, dans l'ordre du
formulaire. Le type est le nom court de la plateforme (« PieceJustificative », « Siret », « HeaderSection »…), celui du
manifeste des champs d'explorer.html.

build_index.py s'en sert pour les démarches que les champs du catalogue FORM (champs_shards/) ne couvrent pas encore,
c'est-à-dire celles publiées depuis la dernière extraction du catalogue : nombre de questions, pièces à joindre,
préremplissage et carte à manipuler de « Avant de commencer ». L'export peut être lu compressé (.gz).

Troisième argument (facultatif) : une ligne par démarche publiée, [numéro, {...}] avec la description complète, les liens
déclarés (cadre juridique, DPO, notice, site), la présence d'une notice jointe, l'identifiant JDMA, les mots-clés, les nombres de
champs conditionnés (conditions(), lus par formulaires_dn.py), et la durée de remplissage estimée selon
l'algorithme de la plateforme (code public de demarche.numerique.gouv.fr, EstimatedDurationConcern et
ProcedureRevision#compute_estimated_fill_duration, relu le 29 novembre 2026) : 10 s par champ ; 1 min pour SIRET, RNA,
IBAN, texte long, annuaire de l'Éducation, FranceConnect ; 3 min pour une pièce jointe ou une carte ; un bloc répétable
compte 2,5 lignes ; lecture des descriptions à 140 mots par minute ; un champ facultatif compte moitié. Sert quand la page
publique de la démarche ne donne pas la durée. Lu par details_demarches.py.
"""
import re
COURT, MOYEN, LONG = 10, 60, 180
MOYENS = {"Siret", "RNA", "Iban", "Textarea", "AnnuaireEducation", "FranceConnect"}
LONGS = {"PieceJustificative", "Carte"}
NON_REMPLIS = {"HeaderSection", "Explication"}


def lecture(c):
    t = re.sub(r"<[^>]+>", " ", c.get("description") or "")
    return round(len(t.split()) / (140 / 60)) if t.strip() else 0


def nom(c):
    return (c.get("__typename") or "").replace("ChampDescriptor", "")


def remplissage(c):
    t = nom(c)
    if t == "Repetition":
        enfants = c.get("champDescriptors") or []
        return sum(remplissage(e) for e in enfants if nom(e) not in NON_REMPLIS) * 2.5 + sum(lecture(e) for e in enfants)
    return LONG if t in LONGS else MOYEN if t in MOYENS else COURT


def duree_estimee(champs):
    """Secondes, comme ProcedureRevision#compute_estimated_fill_duration (champs de premier niveau)."""
    s = 0
    for c in champs or []:
        if nom(c) in NON_REMPLIS: s += lecture(c); continue
        d = lecture(c) + remplissage(c)
        s += d if c.get("required") else d / 2
    return round(s)
import gzip, json, sys


def conditions(champs):
    """[données conditionnées, données, pièces conditionnées, pièces, pièces obligatoires, pièces obligatoires et conditionnées], sans les
    titres ni les explications ; None si un champ n'a pas « conditional » (descriptif d'avant décembre 2026, ou champ retiré)."""
    n = [0] * 6
    for c in aplatir(champs):
        if nom(c) in NON_REMPLIS: continue
        if c.get("conditional") is None: return None
        k, o = bool(c["conditional"]), bool(c.get("required"))
        if nom(c) == "PieceJustificative": n[2] += k; n[3] += 1; n[4] += o; n[5] += k and o
        else: n[0] += k; n[1] += 1
    return n


def aplatir(ch):
    for c in ch or []:
        yield c
        yield from aplatir(c.get("champDescriptors"))


def main():
    if len(sys.argv) not in (3, 4): sys.exit(__doc__)
    try: import ijson   # ici seulement : test_chiffres_rida.py importe ce module dans la CI, sans ijson
    except ImportError: sys.exit("ijson est nécessaire (pip install ijson) : l'export complet pèse plus de 700 Mo décompressé")
    src, dst = sys.argv[1], sys.argv[2]
    det = open(sys.argv[3], "w", encoding="utf-8") if len(sys.argv) == 4 else None
    ouvrir = gzip.open if src.endswith(".gz") else open
    n = 0
    with ouvrir(src, "rb") as f, open(dst, "w", encoding="utf-8") as out:
        for it in ijson.items(f, "item"):
            ch = [[(c.get("__typename") or "").replace("ChampDescriptor", ""), c.get("label") or "", 1 if c.get("required") else 0]
                  for c in aplatir((it.get("revision") or {}).get("champDescriptors"))]
            out.write(json.dumps([it["number"], ch], ensure_ascii=False) + "\n"); n += 1
            if det is not None and it.get("state") == "publiee":
                racine = (it.get("revision") or {}).get("champDescriptors") or []
                det.write(json.dumps([it["number"], {"description": it.get("description") or "", "cadre": it.get("cadreJuridiqueURL") or "", "dpo": it.get("dpoURL") or "",
                    "notice_url": it.get("noticeURL") or "", "notice": bool(it.get("notice")), "site": it.get("siteWebURL") or "", "url": it.get("demarcheURL") or "",
                    "duree_s": duree_estimee(racine), **({"jdma": it["jdmaId"] or ""} if "jdmaId" in it else {}), "tags": it.get("tags"), "conditions": conditions(racine), "pieces": [c.get("label") or "" for c in aplatir(racine) if nom(c) == "PieceJustificative"]}], ensure_ascii=False) + "\n")
    if det is not None: det.close()
    print(f"{n} démarches, champs écrits dans {dst}" + (f" ; détails des démarches publiées dans {sys.argv[3]}" if det is not None else ""))


if __name__ == "__main__":
    main()
