#!/usr/bin/env python3
"""France services et lieux d'accompagnement au numérique par département (carte par département, PR E2).

Les fichiers complets restent la source de vérité (france_services.json, mediation_numerique.json : page_comment.py, tests,
repli de « Où aller »). Ce script en tire, sans rien y changer :
- donnees/assistant/france_services/<dép>.json et mediation_numerique/<dép>.json : même structure (mêmes clés, mêmes
  champs, plus un dernier champ « rang », la place du point dans le fichier complet, qui garde l'ordre des ex aequo), avec
  les seuls points du département ;
- <jeu>/_sans_dep.json : les points dont le département n'est pas déterminable (jamais perdus : « Où aller » charge ce
  fichier avec ceux des départements, à chaque fois) ;
- donnees/assistant/voisins_departements.json : pour chaque département D (communes.json), les départements qui ont au
  moins un point (France services ou lieu d'accompagnement) à moins de R + marge d'une commune de D ; les totaux des deux
  jeux (window.NFS) ; pour chaque code postal qui a des France services, leurs départements (la liste « code postal
  saisi » de « Où aller » les prend toutes, où qu'elles soient).

Département d'un point : France services, celui de son code INSEE (2A, 2B, 971 à 976, 975, 977, 978, 98x), à défaut celui
de son code postal ; lieu d'accompagnement, celui de son code postal, avec les règles de services.dep_cp (Saint-Martin
97150 → 978, Saint-Barthélemy 97133 → 977, codes CEDEX de La Réunion 977xx et 978xx → 974, Corse 2A sous 20200, 2B
au-delà). Un code qui n'est pas un département de communes.json : point « sans département ».

R (décision du 10 décembre 2026, relevé de la PR E2) : 50 km. « Où aller » ne plafonne aucune distance ; la plus grande
qu'il utilise est celle de la 5e France services de la carte (médiane 17 km, 99 % des communes à 31 km au plus, 109
communes au-delà de 50 km, presque toutes outre-mer). R ne sert qu'à décider du repli sur les fichiers complets : dès
qu'une distance utilisée dépasse R, tout vient des fichiers complets. La table se calcule à R + 2 km (centre de la commune
de l'API Géo un peu différent de celui de communes.json).

    python3 scripts/assistant/lieux_departements.py           # écrit les fichiers par département et la table
    python3 scripts/assistant/lieux_departements.py --check   # n'écrit rien ; code 1 s'ils diffèrent de ce que donneraient les fichiers complets
"""
import json, math, sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from services import dep_cp, dep_insee  # noqa: E402

R_KM, MARGE_KM = 50, 2
JEUX = {"france_services": "structures", "mediation_numerique": "lieux"}
VOISINS = D / "voisins_departements.json"
SANS = "_sans_dep"


def charger(jeu):
    return json.loads((D / f"{jeu}.json").read_text(encoding="utf-8"))


def departements_communes():
    c = json.loads((D / "communes.json").read_text(encoding="utf-8"))
    k = {n: i for i, n in enumerate(c["champs"])}
    return [(r[k["departement"]], r[k["lat"]], r[k["lon"]]) for r in c["communes"]]


def dep_point(jeu, champs, rec, valides):
    k = {n: i for i, n in enumerate(champs)}
    v = (lambda n: str(rec[k[n]] or "").strip() if n in k else "")
    d = dep_insee(v("insee")) if jeu == "france_services" and v("insee") else None
    if not d:
        cp = v("code_postal")
        d = dep_cp(cp) if len(cp) == 5 and cp.isdigit() else None
    return d if d in valides else None


def decouper(jeu, valides):
    """{nom de fichier : contenu} pour un jeu ; nom = <dép> ou _sans_dep."""
    full, cle = charger(jeu), JEUX[jeu]
    par = defaultdict(list)
    for rang, rec in enumerate(full[cle]):
        par[dep_point(jeu, full["champs"], rec, valides) or SANS].append(rec + [rang])
    par.setdefault(SANS, [])
    meta = {k: v for k, v in full.items() if k not in ("champs", cle)}
    return {d: {**meta, "champs": full["champs"] + ["rang"], cle: l} for d, l in sorted(par.items())}


def km(a, b, c, d):
    r = math.pi / 180
    x = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


def voisins(decoupes, communes):
    """D → départements (hors D) qui ont au moins un point à moins de R + marge d'une commune de D. Grille de 0,5° :
    une commune ne regarde que les cases qui peuvent contenir un point à cette distance."""
    rayon, pas = R_KM + MARGE_KM, 0.5
    grille = defaultdict(list)
    for jeu, dec in decoupes.items():
        cle = JEUX[jeu]
        for d, contenu in dec.items():
            if d == SANS: continue
            k = {n: i for i, n in enumerate(contenu["champs"])}
            for rec in contenu[cle]:
                la, lo = float(rec[k["lat"]]), float(rec[k["lon"]])
                grille[(math.floor(la / pas), math.floor(lo / pas))].append((la, lo, d))
    V = defaultdict(set)
    for d, la, lo in communes:
        V[d]
        dla = rayon / 111.0
        dlo = rayon / (111.32 * max(math.cos(math.radians(abs(la) + dla)), 0.05))
        for i in range(math.floor((la - dla) / pas), math.floor((la + dla) / pas) + 1):
            for j in range(math.floor((lo - dlo) / pas), math.floor((lo + dlo) / pas) + 1):
                for pla, plo, e in grille.get((i, j), ()):
                    if e != d and e not in V[d] and km(la, lo, pla, plo) < rayon:
                        V[d].add(e)
    return {d: sorted(v) for d, v in sorted(V.items())}


def produire():
    communes = departements_communes()
    valides = {d for d, _, _ in communes}
    decoupes = {jeu: decouper(jeu, valides) for jeu in JEUX}
    fs = charger("france_services"); k = {n: i for i, n in enumerate(fs["champs"])}
    cp_fs = defaultdict(set)
    for d, contenu in decoupes["france_services"].items():
        for rec in contenu["structures"]:
            cp_fs[str(rec[k["code_postal"]]).strip()].add(d)
    table = {
        "objet": "Voisinage des départements pour « Où aller » (carte par département, PR E2) : fichiers par département à charger "
                 "pour une commune de D (D, ses voisins, _sans_dep.json), repli sur les fichiers complets dès qu'une distance utilisée dépasse R.",
        "methode": f"voisins(D) = départements qui ont au moins une France services ou un lieu d'accompagnement au numérique à moins de "
                   f"R + marge = {R_KM + MARGE_KM} km (distance à vol d'oiseau, haversine, rayon 6 371 km) d'au moins une commune de D "
                   "(centre, communes.json). Département d'un point : code INSEE (France services), sinon code postal (services.dep_cp). "
                   "Une île sans voisin à cette distance (Corse, outre-mer) n'a pas de voisin : c'est attendu.",
        "R_km": R_KM, "marge_km": MARGE_KM,
        "date": {jeu: charger(jeu).get("date", "") for jeu in JEUX},
        "totaux": {jeu: len(charger(jeu)[JEUX[jeu]]) for jeu in JEUX},
        "fichiers": {jeu: [d for d in dec if d != SANS] for jeu, dec in decoupes.items()},
        "sans_dep": {jeu: len(dec[SANS][JEUX[jeu]]) for jeu, dec in decoupes.items()},
        "voisins": voisins(decoupes, communes),
        "cp_fs": {cp: (sorted(v)[0] if len(v) == 1 else sorted(v)) for cp, v in sorted(cp_fs.items()) if cp},
    }
    sorties = {D / jeu / f"{d}.json": c for jeu, dec in decoupes.items() for d, c in dec.items()}
    sorties[VOISINS] = table
    return sorties, decoupes


def texte(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n"


def main():
    sorties, decoupes = produire()
    attendus = {p: texte(c) for p, c in sorties.items()}
    en_trop = sorted(p for jeu in JEUX for p in (D / jeu).glob("*.json") if p not in attendus) if all((D / j).is_dir() for j in JEUX) else []
    if "--check" in sys.argv:
        faux = [p for p, t in attendus.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        for p in faux[:10] + en_trop[:10]: print("diffère :" if p in faux else "en trop :", p.relative_to(RACINE))
        if faux or en_trop:
            print(f"Lieux par département : {len(faux)} fichier(s) à refaire, {len(en_trop)} en trop (lancer scripts/assistant/lieux_departements.py)"); return 1
        print(f"Lieux par département : à jour ({len(attendus)} fichiers, dont voisins_departements.json).")
        return 0
    for jeu in JEUX: (D / jeu).mkdir(exist_ok=True)
    for p in en_trop: p.unlink()
    for p, t in attendus.items():
        if not p.exists() or p.read_text(encoding="utf-8") != t: p.write_text(t, encoding="utf-8")
    for jeu, dec in decoupes.items():
        n = len(dec[SANS][JEUX[jeu]])
        print(f"{jeu} : {len(dec) - 1} départements, {n} point(s) sans département" + (" : " + " ; ".join(str(r[0]) + " " + str(r[1])[:40] for r in dec[SANS][JEUX[jeu]][:10]) if n else ""))
    v = sorties[VOISINS]["voisins"]
    print(f"écrit : voisins_departements.json ({len(v)} départements, voisins par département : min {min(map(len, v.values()))}, max {max(map(len, v.values()))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
