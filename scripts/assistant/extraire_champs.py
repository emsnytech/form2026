#!/usr/bin/env python3
"""Extrait, en flux, les champs du formulaire de chaque démarche du descriptif ouvert de Démarche Numérique (data.gouv.fr).

    python3 scripts/assistant/extraire_champs.py <export>.json[.gz] <cartographie>/assistant/champs_export.jsonl

Une ligne par démarche : [numéro, [[type, libellé, obligatoire], …]], champs des blocs répétables compris, dans l'ordre du
formulaire. Le type est le nom court de la plateforme (« PieceJustificative », « Siret », « HeaderSection »…), celui du
manifeste des champs d'explorer.html.

build_index.py s'en sert pour les démarches que les champs du catalogue FORM (champs_shards/) ne couvrent pas encore,
c'est-à-dire celles publiées depuis la dernière extraction du catalogue : nombre de questions, pièces à joindre,
préremplissage et carte à manipuler de « Avant de commencer ». L'export peut être lu compressé (.gz).
"""
import gzip, json, sys

try:
    import ijson
except ImportError:
    sys.exit("ijson est nécessaire (pip install ijson) : l'export complet pèse plus de 700 Mo décompressé")


def aplatir(ch):
    for c in ch or []:
        yield c
        yield from aplatir(c.get("champDescriptors"))


def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    src, dst = sys.argv[1], sys.argv[2]
    ouvrir = gzip.open if src.endswith(".gz") else open
    n = 0
    with ouvrir(src, "rb") as f, open(dst, "w", encoding="utf-8") as out:
        for it in ijson.items(f, "item"):
            ch = [[(c.get("__typename") or "").replace("ChampDescriptor", ""), c.get("label") or "", 1 if c.get("required") else 0]
                  for c in aplatir((it.get("revision") or {}).get("champDescriptors"))]
            out.write(json.dumps([it["number"], ch], ensure_ascii=False) + "\n"); n += 1
    print(f"{n} démarches, champs écrits dans {dst}")


if __name__ == "__main__":
    main()
