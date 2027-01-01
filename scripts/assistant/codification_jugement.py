#!/usr/bin/env python3
"""Jugement du public (`categorie`) des démarches nouvelles, par lots (consigne du 6 décembre 2026, PR 2).

    python3 scripts/assistant/codification_jugement.py lots [--taille 100] [--dossier <carto>/assistant/codification_lots]
    python3 scripts/assistant/codification_jugement.py verser <verdicts.tsv> [--editeur]

`lots` : les démarches du fichier de codification sans public codé (ni par règle, ni jugé, ni relu), de la plus lourde à la
plus légère, en lots de 100, HORS dépôt (`lot_NN.jsonl`). Chaque ligne donne ce que les démarches en attente ont de fiable :
titre (passé par masquer_donnees), organisme, type d'organisme, a_siret, a_rna, forIndividual, dossiers, et l'INDICE des
règles (niveau 0 non appliqué : « a_siret = 1 : groupe professionnel », « a_rna = 1 : association »), donné sans l'imposer.
Claude Code juge chaque lot avec donnees/assistant/codification_conventions.md et classification/prompt_template.txt et écrit
une ligne par démarche : « DN-<n> <TAB> catégorie <TAB> motif en une ligne ».

`verser` : écrit les catégories dans codification_nouvelles.json, `source: "claude_code"` (ou `"editeur"` avec --editeur), date
du jour. Refuse une catégorie hors liste, une démarche absente du fichier (enrichie ou hors périmètre), et ne remplace jamais
un champ `editeur` par un jugement. Un jugement peut préciser une règle (par ex. personne_morale → entreprise) : il est écrit
en claude_code. Les motifs restent hors dépôt (journal `verses.tsv` à côté des lots), pour la relecture.
"""
import argparse, datetime, json, os, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI)); sys.path.insert(0, str(ICI.parent))
import codification_regles as R  # noqa: E402
from retirer_contacts import masquer_donnees  # noqa: E402

FICHIER = R.SORTIE
PUBLIC_JUGE = R.PUBLIC_PERMIS | {"agent_public"}


def indice(e):
    v = lambda k: (e.get(k) or {}).get("valeur")
    if v("a_siret") == 1: return "a_siret = 1 : groupe professionnel (personne_morale), sauf titre clair"
    if v("a_rna") == 1: return "a_rna = 1 : association, sauf titre clair"
    return ""


def lots(a):
    F = json.loads(FICHIER.read_text(encoding="utf-8"))
    cat = {r["demarche"]: r for r in R.catalogue(R.RACINE)}
    reste = sorted((i for i, e in F.items() if "categorie" not in e and "demarche_test" not in e), key=lambda i: (-(cat[int(i[3:])].get("nb_dossiers") or 0), int(i[3:])))
    d = Path(a.dossier); d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("lot_*.jsonl"): f.unlink()
    for k in range(0, len(reste), a.taille):
        with open(d / f"lot_{k // a.taille + 1:02d}.jsonl", "w", encoding="utf-8") as o:
            for i in reste[k:k + a.taille]:
                r, e = cat[int(i[3:])], F[i]
                o.write(json.dumps({"id": i, "titre": masquer_donnees(r.get("titre") or ""), "organisme": masquer_donnees(r.get("organisme") or ""),
                                    "type_organisme": r.get("type_organisme"), "a_siret": e["a_siret"]["valeur"], "a_rna": e["a_rna"]["valeur"],
                                    "for_individual": e["for_individual"]["valeur"], "dossiers": r.get("nb_dossiers") or 0, "indice": indice(e)},
                                   ensure_ascii=False) + "\n")
    n = -(-len(reste) // a.taille)
    print(f"{len(reste)} démarches sans public codé → {n} lot(s) de {a.taille} dans {d}" + (" ; rien à juger." if not reste else ""))


def verser(a):
    F = json.loads(FICHIER.read_text(encoding="utf-8"))
    src, date, ok, refus = ("editeur" if a.editeur else "claude_code"), datetime.date.today().isoformat(), 0, []
    journal = []
    for n, l in enumerate(open(a.fichier, encoding="utf-8"), 1):
        if not l.strip() or l.startswith("#"): continue
        p = l.rstrip("\n").split("\t")
        if len(p) < 2: refus.append(f"ligne {n} : format"); continue
        i, c, motif = p[0].strip(), p[1].strip(), (p[2].strip() if len(p) > 2 else "")
        if i not in F: refus.append(f"{i} : absente du fichier (enrichie ou hors périmètre)"); continue
        if c not in PUBLIC_JUGE: refus.append(f"{i} : catégorie {c} hors liste"); continue
        prec = F[i].get("categorie")
        if prec and prec["source"] == "editeur" and src != "editeur": refus.append(f"{i} : relue par l'éditeur, jamais rejugée"); continue
        F[i]["categorie"] = {"valeur": c, "source": src, "date": date}
        F[i] = dict(sorted(F[i].items())); ok += 1
        journal.append("\t".join([i, c, src, (prec or {}).get("valeur", "") + (f" ({prec['source']}{', ' + prec['regle'] if prec.get('regle') else ''})" if prec else ""), masquer_donnees(motif)]))
    if refus:
        print(f"REFUS ({len(refus)}) : rien n'est écrit.\n  " + "\n  ".join(refus[:20])); sys.exit(1)
    R.ecrire(FICHIER, F)
    with open(Path(a.fichier).with_name("verses.tsv"), "a", encoding="utf-8") as o: o.write("\n".join(journal) + "\n")
    print(f"{ok} catégorie(s) écrite(s) en {src} ; journal : {Path(a.fichier).with_name('verses.tsv')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    l = sp.add_parser("lots"); l.add_argument("--taille", type=int, default=100)
    l.add_argument("--dossier", default=os.path.expanduser("~/Documents/cartographie/assistant/codification_lots"))
    v = sp.add_parser("verser"); v.add_argument("fichier"); v.add_argument("--editeur", action="store_true")
    a = ap.parse_args()
    lots(a) if a.cmd == "lots" else verser(a)


if __name__ == "__main__":
    main()
