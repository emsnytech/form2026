#!/usr/bin/env python3
"""Contrôles de propriété de l'index du répertoire et cas témoins (consigne du 1er décembre 2026, « jeux de test fiables »).

    python3 scripts/assistant/test_donnees.py                       # données du dépôt, comparées à origin/main
    python3 scripts/assistant/test_donnees.py --ref <rév. git>       # comparées à une autre révision
    python3 scripts/assistant/test_donnees.py --avant <dossier>      # comparées aux fichiers d'un dossier (index.json…)
    python3 scripts/assistant/test_donnees.py --index <fichier>      # contrôler un autre index (rejeu, mutation)

Règles vraies quelles que soient les données du jour, une phrase par ligne :
- identifiants uniques et conformes à ^(?:DN|SP)-[A-Z]?\\d+$ ; aucune entrée sans titre ni lien (adresse de la fiche, nom court
  de la démarche en ligne) ;
- organisme : aucune démarche Démarche Numérique nouvelle (absente de la version précédente) sans organisme ; le stock
  ancien sans organisme (champ vide dans le descriptif de la plateforme) est signalé en alerte, avec son nombre ;
- variation du nombre total d'entrées entre deux mises à jour : seuils de sources.json (« variation_totale_index_pct »),
  asymétriques (décision de l'éditeur du 1er décembre 2026) : alerte à 2 % dans les deux sens, blocage à 5 % pour une baisse
  nette et à 10 % pour une hausse nette (comme les ajouts de compare_maj.py, qui borne séparément retraits et ajouts) ;
- France services (france_services.json) : lat, lon, code postal à 5 chiffres, code INSEE ; sinon alerte ;
- cas témoins (donnees/assistant/cas_temoins.json) : champs clés de chaque cas, avec la raison du choix ;
- reformulations d'usager (reformulations.json, pilote du 3 décembre 2026) : chaque entrée existe dans l'index, chaque phrase
  respecte les règles de scripts/assistant/reformulations.py (10 au plus, 2 mots au moins, pas de mots génériques seuls, pas de
  reprise du titre, pas de sigle ni de nom propre absents de la fiche, pas de donnée personnelle) ; en alerte : les entrées dont
  le titre ou la description ont changé depuis la génération, et les entrées du périmètre sans reformulation (maj.py les
  rapporte à chaque mise à jour).

Sortie : « OK », « ALERTE » (n'échoue pas) ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. Lancé par maj.py
(étage contrôles) et en CI (controle-fiches.yml). Les sélections de l'accueil sont contrôlées par test_selections.py, qui
réutilise lire_avant().
"""
import argparse, glob, importlib.util, json, re, subprocess, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
MOTIF = re.compile(r"^(?:DN|SP)-[A-Z]?\d+$")
compte = {"OK": 0, "ALERTE": 0, "ÉCHEC": 0}


def dit(niveau, phrase, detail=""):
    compte[niveau] += 1
    print(f"{niveau:<8}{phrase}" + (f" — {detail}" if detail else ""))


def verifie(nom, ok, detail=""):
    dit("OK" if ok else "ÉCHEC", nom, "" if ok else detail)


def lire_avant(nom, avant=None, ref="origin/main"):
    """Version précédente de donnees/assistant/<nom> : fichier du dossier --avant, sinon la révision git ; None si absente."""
    if avant:
        p = Path(avant).expanduser() / nom
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    r = subprocess.run(["git", "show", f"{ref}:donnees/assistant/{nom}"], cwd=RACINE, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def nom_dem(r):
    return f"{r['id']} « {(r.get('t') or '')[:70]} »"


def organisme(r):
    return (r.get("on") or r.get("oa") or r.get("o") or "").strip()


def titres_identite(ids, index):
    """Moteur.titreIdentite (la règle de la page), sur les entrées données."""
    code = """const M=require(process.argv[1]); M.chargerTitres(require(process.argv[2])); const ix=require(process.argv[3]);
const v=new Set(JSON.parse(process.argv[4])); const o={}; for (const r of ix) if (v.has(r.id)) o[r.id]=M.titreIdentite(r); console.log(JSON.stringify(o));"""
    r = subprocess.run(["node", "-e", code, str(Path(__file__).with_name("moteur.js")), str(D / "titres_identite.json"), str(index), json.dumps(ids)],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def contacts_dn():
    ids = set()
    for f in glob.glob(str(D / "contacts_dn" / "*.json")):
        ids |= set((json.loads(Path(f).read_text(encoding="utf-8")).get("demarches") or {}).keys())
    return ids


def reformulations(a, ix, par_id):
    """Reformulations d'usager : règles de génération (échec), fraîcheur et couverture du périmètre (alertes)."""
    p = Path(a.reformulations)
    if not p.exists(): dit("ALERTE", "F0 reformulations.json absent : le moteur fonctionne sans reformulations d'usager"); return
    spec = importlib.util.spec_from_file_location("reformulations_teste", Path(__file__).with_name("reformulations.py"))
    RF = importlib.util.module_from_spec(spec); spec.loader.exec_module(RF)
    E = json.loads(p.read_text(encoding="utf-8")).get("entrees", {})
    inconnues = [i for i in E if i not in par_id]
    verifie(f"F1 chaque entrée de reformulations.json existe dans l'index ({len(E)} entrées)", not inconnues, ", ".join(inconnues[:10]))
    mauvaises = [f"{i} : « {ph[:60]} » ({m})" for i, e in E.items() if i in par_id
                 for ph, m in [(ph, RF.motif_ecart(ph, par_id[i])) for ph in e.get("p", [])] + ([("", "plus de 10 phrases")] if len(e.get("p", [])) > RF.MAX_PHRASES else []) if m]
    verifie("F2 chaque phrase respecte les règles de génération (10 au plus par entrée, 2 mots au moins, pas de mots génériques seuls, pas de "
            "reprise du titre, pas de sigle ni de nom propre absents de la fiche, pas de donnée personnelle)", not mauvaises, " ; ".join(mauvaises[:5]))
    perimees = [i for i, e in E.items() if i in par_id and e.get("sig") != RF.signature(par_id[i])]
    if perimees: dit("ALERTE", f"F3 {len(perimees)} entrée(s) dont le titre ou la description ont changé depuis la génération : à régénérer "
                              f"(reformulations.py lots), ex. {nom_dem(par_id[perimees[0]])}")
    else: dit("OK", "F3 reformulations à jour du titre et de la description de chaque entrée")
    manque = [i for i in RF.perimetre(ix) if i not in E]
    if manque: dit("ALERTE", f"F4 {len(manque)} entrée(s) du périmètre du pilote sans reformulation (nouvelles, ou phrases toutes écartées), "
                            f"ex. {nom_dem(par_id[manque[0]])}")
    else: dit("OK", "F4 chaque entrée du périmètre du pilote a des reformulations")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", default="origin/main"); ap.add_argument("--avant"); ap.add_argument("--index", default=str(D / "index.json"))
    ap.add_argument("--reformulations", default=str(D / "reformulations.json"))
    a = ap.parse_args()
    ix = json.loads(Path(a.index).read_text(encoding="utf-8")); par_id = {r["id"]: r for r in ix}
    avant = lire_avant("index.json", a.avant, a.ref)
    seuils = json.loads((D / "sources.json").read_text(encoding="utf-8"))["seuils"]["variation_totale_index_pct"]
    print(f"Index : {len(ix)} entrées" + (f" (version précédente : {len(avant)})" if avant else " (pas de version précédente lisible : comparaisons sautées)"))

    # ---------- Index
    vus, doubles = set(), []
    for r in ix:
        (doubles.append(r["id"]) if r["id"] in vus else vus.add(r["id"]))
    verifie("I1 chaque identifiant n'apparaît qu'une fois dans l'index", not doubles, f"{len(doubles)} doublons : " + ", ".join(doubles[:10]))
    mauvais = [r["id"] for r in ix if not MOTIF.match(r["id"])]
    verifie("I2 chaque identifiant suit le motif DN-<n°> ou SP-<lettre><n°> (celui du lien profond)", not mauvais, ", ".join(mauvais[:10]))
    sans_t = [r["id"] for r in ix if not (r.get("t") or "").strip()]
    verifie("I3 chaque entrée a un titre", not sans_t, ", ".join(sans_t[:10]))
    # Lien : adresse complète pour une fiche service-public ; pour Démarche Numérique, le nom court de la démarche (/commencer/<u>).
    sans_u = [nom_dem(r) for r in ix if not (re.match(r"^https?://", r.get("u") or "") if r["k"] == "sp" else re.match(r"^[^\s/]+$", r.get("u") or ""))]
    verifie("I4 chaque entrée a un lien (adresse https pour une fiche, nom court /commencer/<…> pour une démarche en ligne)", not sans_u, " ; ".join(sans_u[:5]))
    sans_o = [r for r in ix if r["k"] == "dn" and not organisme(r)]
    anciens = {r["id"] for r in avant if r["k"] == "dn" and not organisme(r)} if avant else None
    nouveaux = [r for r in sans_o if anciens is not None and r["id"] not in anciens]
    verifie("I5 aucune démarche nouvelle de Démarche Numérique sans organisme", not nouveaux, " ; ".join(map(nom_dem, nouveaux[:5])))
    if sans_o:
        dit("ALERTE", f"I6 {len(sans_o)} démarches anciennes sans organisme (champ vide dans le descriptif de la plateforme), ex. {nom_dem(sans_o[0])}")
    if avant:
        v = 100 * (len(ix) - len(avant)) / len(avant)
        bloc = seuils["blocage_baisse"] if v < 0 else seuils["blocage_hausse"]
        n = "ÉCHEC" if abs(v) > bloc else "ALERTE" if abs(v) > seuils["alerte"] else "OK"
        dit(n, f"I7 variation du nombre total d'entrées : {len(avant)} → {len(ix)} ({v:+.2f} % ; alerte au-delà de {seuils['alerte']} % dans les deux sens, "
               f"blocage au-delà de {seuils['blocage_baisse']} % en baisse et de {seuils['blocage_hausse']} % en hausse)")

    # ---------- France services (france_services.json, ANCT) : point, code postal et commune de chaque structure (classement
    # par code postal saisi, carte). Un manque est une alerte : la structure reste dans la liste, sans carte ni tri par code.
    FS = json.loads((D / "france_services.json").read_text(encoding="utf-8")); CF = {k: i for i, k in enumerate(FS["champs"])}
    nombre = lambda v: isinstance(v, (int, float)) or (isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", v or "") is not None)
    manques = [f for f in FS["structures"] if not (nombre(f[CF["lat"]]) and nombre(f[CF["lon"]]) and re.fullmatch(r"\d{5}", f[CF["code_postal"]] or "")
                                                 and re.fullmatch(r"\d[\dAB]\d{3}", f[CF["insee"]] or ""))]
    dit("ALERTE" if manques else "OK", f"I8 France services : chaque structure a lat, lon, code postal à 5 chiffres et code INSEE ({len(FS['structures'])} structures)"
        + (f" — {len(manques)} incomplète(s), ex. « {manques[0][CF['nom']]} » ({manques[0][CF['commune']]})" if manques else ""))

    # ---------- Cas témoins
    cas = json.loads((D / "cas_temoins.json").read_text(encoding="utf-8"))["cas"]
    ident = titres_identite([c["id"] for c in cas if c["attendu"].get("titre_identite")], a.index)
    cdn = contacts_dn()
    for c in cas:
        r, at, ecarts = par_id.get(c["id"]), c["attendu"], []
        if at.get("present") is False:
            if r: ecarts.append("présente dans l'index alors qu'elle devrait en être sortie")
        elif not r:
            ecarts.append("absente de l'index (cas témoin disparu : le remplacer par un cas de même particularité)")
        else:
            for k in ("po", "po_declaree", "dep", "dep_declare", "on"):
                if k in at and r.get(k) != at[k]: ecarts.append(f"{k} = {r.get(k)!r}, attendu {at[k]!r}")
            if "z_min" in at and len(r.get("z") or []) < at["z_min"]: ecarts.append(f"{len(r.get('z') or [])} ministère(s) déclaré(s), au moins {at['z_min']} attendus")
            if "o_contient" in at and at["o_contient"] not in (r.get("o") or ""): ecarts.append(f"organisme « {r.get('o')} » sans « {at['o_contient']} »")
            if "docs_min" in at and len(r.get("docs") or []) < at["docs_min"]: ecarts.append(f"{len(r.get('docs') or [])} pièce(s), au moins {at['docs_min']} attendues")
            if at.get("titre_identite") and not ident.get(c["id"]): ecarts.append("la règle « identité » ne s'applique plus")
            if at.get("sans_contact_dn") and c["id"] in cdn: ecarts.append("un contact est maintenant publié : le cas ne témoigne plus de l'absence de contact")
            if "variante_de" in at:
                pd = json.loads((D / "plus_demandees.json").read_text(encoding="utf-8"))
                lignes = [x for x in pd.get("candidates_demarche_numerique", []) + pd.get("demarche_numerique", []) if at["variante_de"] in x.get("ids", [])]
                if lignes and not any(c["id"] in x.get("ids", []) for x in lignes): ecarts.append(f"n'est plus regroupée avec {at['variante_de']}")
        titre = nom_dem(r) if r else c["id"]
        verifie(f"T {titre} ({c['particularite']})", not ecarts, "; ".join(ecarts) + f". Pourquoi ce cas : {c['pourquoi']}")

    reformulations(a, ix, par_id)

    print(f"\nDonnées de l'index : {compte['OK']} règle(s) passée(s), {compte['ALERTE']} alerte(s), {compte['ÉCHEC']} échec(s).")
    sys.exit(1 if compte["ÉCHEC"] else 0)


if __name__ == "__main__":
    main()
