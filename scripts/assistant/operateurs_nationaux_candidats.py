#!/usr/bin/env python3
"""Proposition d'opérateurs nationaux pour la liste éditoriale operateurs_nationaux.json (consigne « carte des démarches par
département, la suite », PR C, C1). N'écrit jamais dans operateurs_nationaux.json : la liste est relue et tranchée par
l'éditeur ; ce script ne fait que la proposition, en CSV.

Candidats : services de services_dn.json d'échelon indéterminé (`ind`) ou d'établissement (`etab`), dont le siège est dans un
département mais dont les démarches paraissent ouvertes à tous. Signaux, chacun noté dans la colonne « signaux » :
  - nom : le nom du service ou l'intitulé d'origine dit un organisme national (agence, institut, centre, conservatoire, école,
    office… « national(e) », « de France », « France … », Health Data Hub, GIP national…) ;
  - nature : nature juridique de l'unité légale (Sirene) d'organisme national ou d'intérêt général : groupement d'intérêt
    public (7410), établissement public national à caractère administratif, industriel et commercial ou scientifique (41xx,
    73xx hors établissements locaux : EPLE 7331, CCAS 7361, caisses des écoles 7362…), association reconnue d'utilité
    publique (9230), fondation (9300) ;
  - sans lieu : aucun titre de démarche ne nomme un département, une région, une commune ou un établissement local ;
  - volume : au moins 10 démarches ou 1 000 dossiers déposés.
Le nombre de départements des dossiers n'est pas publié par Démarche Numérique (ni dans l'export, ni dans les statistiques) :
il n'est pas un signal ici.

Proposition : « oui » avec les signaux « nom » et « sans lieu », et « nature » ou « volume » ; « à voir » avec deux signaux
dont « nom » ou « nature » ; les autres ne sont pas listés. Les établissements scolaires ne sont jamais candidats.

    python3 scripts/assistant/operateurs_nationaux_candidats.py [--sortie <csv>]
"""
import argparse, csv, json, os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import services as S  # noqa: E402

D = S.D
NOM_NATIONAL = re.compile(r"\bnationa(?:l|le|ux|les)\b|\bde france\b|^france\b|\bfrance (?:travail|compet|agrimer|services|education)|"
                          r"health data hub|\bintec\b|\bgip\b|\bagence (?:du|de la|des|pour)\b(?! r[ée]gional)|\binstitut (?:fran|nation)|"
                          r"\bcentre national\b|\bcnam\b|\bcned\b|\bonisep\b|\bademe\b|\bbpifrance\b|\banah\b|\bfranceagrimer\b|\bofii\b|\bofb\b|\bcnc\b", re.I)
LOCAL = re.compile(r"\b(?:r[ée]gional|r[ée]gion|d[ée]partement(?:al)?|commune|ville|mairie|lyc[ée]e|coll[èe]ge|[ée]cole (?:primaire|maternelle|[ée]l[ée]mentaire)|"
                   r"acad[ée]mi|universit[ée] (?:de|d')|chu\b|centre hospitalier|cpam de|caf de|ccas)\b", re.I)
# « Éducation nationale » ou « Marine nationale » dans l'intitulé d'un lycée ou d'une unité ne disent pas un opérateur
SANS_NATIONAL = re.compile(r"[ée]ducation nationale|enseignement sup[ée]rieur|marine nationale|minist[eè]re", re.I)
NJ_LOCAL = {"7331", "7361", "7362", "7363", "7364", "7366", "7367", "7371", "7372", "7373", "7378", "7379"}


def nature_nationale(nj):
    if not nj: return False
    return nj == "7410" or nj.startswith("41") or (nj.startswith("73") and nj not in NJ_LOCAL) or nj in ("9230", "9300")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sortie", default=os.path.expanduser("~/Documents/cartographie/assistant/rapports/carte_departements/operateurs_nationaux_candidats.csv"))
    a = ap.parse_args()
    sv = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
    ix = {r["id"]: r for r in json.loads((D / "index.json").read_text(encoding="utf-8")) if r.get("k") == "dn"}
    se = json.loads((D / "organismes_sirene.json").read_text(encoding="utf-8"))["services"]["siren"]
    deja = {o["cle"] for o in json.loads((D / "operateurs_nationaux.json").read_text(encoding="utf-8"))["operateurs"]} if (D / "operateurs_nationaux.json").exists() else set()
    F = sv["familles"]; out = []
    for i, x in enumerate(sv["services"]):
        if x[4] not in ("ind", "etab") or F[x[3]] == "établissement scolaire": continue
        dem = [ix["DN-%d" % d[0]] for d in x[7] if "DN-%d" % d[0] in ix]
        if not dem: continue
        titres = [r.get("t") or "" for r in dem]; intitules = sorted({r.get("o") or "" for r in dem} - {""})
        nj = se.get(x[5][:9]) if x[5] else None
        dossiers = sum(r.get("n") or 0 for r in dem)
        sig = []
        if any(NOM_NATIONAL.search(SANS_NATIONAL.sub(" ", n)) for n in [x[1]] + intitules): sig.append("nom")
        if nature_nationale(nj): sig.append("nature")
        if not any(S.deps_nommes(S.nrm(t)) or LOCAL.search(t) for t in titres) and not LOCAL.search(x[1]): sig.append("sans lieu")
        if len(dem) >= 10 or dossiers >= 1000: sig.append("volume")
        prop = "oui" if "nom" in sig and "sans lieu" in sig and ("nature" in sig or "volume" in sig) else "à voir" if len(sig) >= 2 and ("nature" in sig or "nom" in sig) else None
        if not prop: continue
        out.append({"proposition": prop, "dans_la_liste": "oui" if x[5] and (x[5] in deja or x[5][:9] in deja) else "", "departement": x[0], "nom": x[1],
                    "famille": F[x[3]], "echelon": x[4], "siret": x[5], "nature_juridique": nj or "", "demarches": len(dem), "dossiers": dossiers,
                    "signaux": " + ".join(sig), "intitules": " | ".join(intitules[:3]), "exemple_titre": max(dem, key=lambda r: r.get("n") or 0).get("t") or ""})
    out.sort(key=lambda r: (r["proposition"] != "oui", -r["demarches"]))
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    with open(a.sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]) if out else ["proposition"]); w.writeheader(); w.writerows(out)
    print(f"candidats : {sum(r['proposition'] == 'oui' for r in out)} « oui », {sum(r['proposition'] == 'à voir' for r in out)} « à voir » → {a.sortie}")


if __name__ == "__main__":
    main()
