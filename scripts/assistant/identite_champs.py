#!/usr/bin/env python3
"""Étape d'identité et champs reliés à une source, pour l'explorateur (décembre 2026).

    python3 scripts/assistant/identite_champs.py [--carto <carto>] [--export <export.json.gz>]
    python3 scripts/assistant/identite_champs.py --check      dépôt seul, sans l'export (CI)

Écrit donnees/assistant/identite_champs.json, lu par explorer.html avec le catalogue, sans rien changer dans
app_demarches_*.json (nb_infos_api_isable et loc_siege_redondante gardent leur sens) :
- relies : champs reliés à une source, par type (TYPES_RELIES de codification_regles.py) ;
- siege : pistes, démarches qui demandent l'adresse du siège à part alors que le SIRET est donné, à l'étape d'identité ou dans un
  champ. Le SIRET donne l'adresse de l'établissement : celle du siège seulement si l'établissement est le siège
  (etablissement_payload.rb de la plateforme) ;
- for_individual : valeur relue dans l'export pour les démarches du catalogue où elle manque ;
- non_lues : formulaire introuvable (ni dans champs_shards/, ni dans l'export) : rien n'est affirmé.
Formulaires : champs_shards/ pour les démarches enrichies (ceux que la fiche affiche), l'export pour les nouvelles.
--check : recalcule les démarches enrichies et compare ; pour les nouvelles, chacune est présente ou « non lue », et
son champ Siret concorde avec a_siret.
"""
import argparse, glob, gzip, json, os, re, sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from codification_regles import TYPES_LISTES, TYPES_RELIES, aplatir, catalogue, champs_relies, siege_redemande
RACINE = ICI.parents[1]
SORTIE = RACINE / "donnees" / "assistant" / "identite_champs.json"


def formulaires_du_depot(form):
    """{numéro: [(type, libellé), …]} des démarches enrichies (champs_shards/, types numérotés par le manifeste d'explorer.html)."""
    html = (Path(form) / "explorer.html").read_text(encoding="utf-8")
    types = json.loads(re.search(r'id="data-champs-manifest">(.*?)</script>', html, re.S)[1])["types"]
    return {int(n): [(types[c[0]], c[1]) for c in ch] for f in sorted(glob.glob(str(Path(form) / "champs_shards" / "*.json")))
            for n, ch in json.load(open(f, encoding="utf-8")).items()}


def calculer(cat, formulaires, identites):
    """`identites` : for_individual relu, pour les démarches où le catalogue ne l'a pas."""
    relies, siege, non_lues = {}, [], []
    for d in cat:
        n = d["demarche"]; ch = formulaires.get(n)
        if ch is None: non_lues.append(n); continue
        r = champs_relies(t for t, _ in ch)
        if r: relies[str(n)] = r
        fi = d.get("for_individual")
        if siege_redemande(ch, identites.get(str(n)) if fi is None else fi): siege.append(n)
    return {"relies": relies, "siege": siege, "non_lues": non_lues}


def ecarts(cat, D, formulaires):
    """Contrôle sans l'export : liste des écarts."""
    out, ids = [], {d["demarche"] for d in cat}
    enr = [d for d in cat if not d.get("enrichissement_en_attente")]
    att = [d for d in cat if d.get("enrichissement_en_attente")]
    R = calculer(enr, formulaires, D["for_individual"]); siege, nl = set(D["siege"]), set(D["non_lues"]); n_enr = {d["demarche"] for d in enr}
    if {k: v for k, v in D["relies"].items() if int(k) in n_enr} != R["relies"]: out.append("champs reliés des démarches enrichies différents")
    if siege & n_enr != set(R["siege"]): out.append("adresse du siège redemandée : liste différente pour les démarches enrichies")
    if nl & n_enr != set(R["non_lues"]): out.append("démarches enrichies non lues différentes")
    x = [d["demarche"] for d in att if d["demarche"] not in nl and bool(d.get("a_siret")) != ("Siret" in D["relies"].get(str(d["demarche"]), {}))]
    if x: out.append(f"{len(x)} démarche(s) nouvelle(s) sans concordance avec a_siret : {x[:5]}")
    x = [k for k in [*map(int, D["relies"]), *D["siege"], *D["non_lues"], *map(int, D["for_individual"])] if k not in ids]
    if x: out.append(f"{len(x)} numéro(s) absent(s) du catalogue : {x[:5]}")
    x = {t for v in D["relies"].values() for t in v} - set(TYPES_RELIES)
    if x: out.append(f"types non prévus : {sorted(x)}")
    manque = {d["demarche"] for d in cat if d.get("for_individual") is None}
    if not set(map(int, D["for_individual"])) <= manque: out.append("for_individual relu pour une démarche qui l'a déjà")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--form", default=str(RACINE)); ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--export"); ap.add_argument("--sortie", default=str(SORTIE)); ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    cat, F = catalogue(a.form), formulaires_du_depot(a.form)
    if a.check:
        e = ecarts(cat, json.loads(Path(a.sortie).read_text(encoding="utf-8")), F)
        print("\n".join("ÉCHEC   " + x for x in e) or f"identite_champs.json : à jour ({len(cat)} démarches).")
        return 1 if e else 0
    import ijson
    exports = sorted(glob.glob(os.path.join(a.carto, "exports", "*-demarches.json.gz")))
    src = a.export or (exports[-1] if exports else sys.exit("aucun export dans <carto>/exports/ : passer --export"))
    m = re.search(r"(\d{4})(\d{2})(\d{2})", os.path.basename(src))
    sans_fi = {d["demarche"] for d in cat if d.get("for_individual") is None}
    a_lire, identites = {d["demarche"] for d in cat} - set(F), {}
    with gzip.open(src, "rb") as f:
        for it in ijson.items(f, "item"):
            n = it.get("number")
            if n in sans_fi and it.get("forIndividual") is not None: identites[str(n)] = bool(it["forIndividual"])
            if n in a_lire: F[n] = [(t, lib) for t, lib, _ in aplatir((it.get("revision") or {}).get("champDescriptors"))]
    D = {"_commentaire": "Produit par scripts/assistant/identite_champs.py ; lu par explorer.html. Ne pas modifier à la main.",
         "date_export": f"{m[1]}-{m[2]}-{m[3]}" if m else "", "types_relies": list(TYPES_RELIES), "types_listes": list(TYPES_LISTES),
         "for_individual": dict(sorted(identites.items(), key=lambda x: int(x[0]))), **calculer(cat, F, identites)}
    Path(a.sortie).write_text(json.dumps(D, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(cat)} démarches : {len(D['relies'])} avec un champ relié, {len(D['siege'])} redemandent l'adresse du siège, "
          f"{len(D['non_lues'])} non lues ; for_individual relu pour {len(identites)} sur {len(sans_fi)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
