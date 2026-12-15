#!/usr/bin/env python3
"""Journal des publications (tableau de bord des statistiques, étage 1, consigne du 15 décembre 2026).

Un relevé d'indicateurs par export du descriptif des démarches (data.gouv.fr), lu dans le « slim » de l'export
(<carto>/assistant/slim_AAAAMMJJ.jsonl, et les plus anciens dans <carto>/assistant/_archives/). Produit
donnees/assistant/journal_publications.json, lu par l'onglet « Statistiques » d'explorer.html. Fichier PRODUIT, pas
éditorial : il se régénère.

    python3 scripts/assistant/journal_publications.py                   # ajoute (ou remplace) le relevé du slim le plus récent
    python3 scripts/assistant/journal_publications.py --slim <fichier>  # relevé d'un slim donné
    python3 scripts/assistant/journal_publications.py --reconstruire    # journal entier depuis tous les slims archivés
    python3 scripts/assistant/journal_publications.py --points          # recalcule seulement les points à retenir (seuils)

Un relevé : date ; colonnes présentes ; total ; publiées ; dépubliées ; closes ; dossiers (somme) ; organismes distincts
(SIRET) ; répartition par type d'organisme. Par rapport au relevé précédent : intervalle en jours, ajoutées, retirées, écart
de dossiers, ajouts par type d'organisme, cinq organismes ayant le plus ajouté, organismes entrants (SIRET absents du
précédent export) et démarches arrivées avec le plus de dossiers, puis le rythme ramené à la semaine. Une date déjà
relevée est remplacée, jamais doublée.

Le nombre de colonnes d'une ligne slim varie selon le relevé (9 jusqu'au 1er décembre 2026, 10 depuis le 8 décembre : nom
du service, que extraire_slim.py garde depuis le 9 décembre ; il existait déjà dans l'export) : chaque ligne est complétée à
la longueur de COLONNES, jamais indexée en aveugle. Une colonne inconnue donne une ALERTE, jamais un arrêt (le script est la
dernière étape de la préparation et ne bloque pas la mise à jour) : ses valeurs sont ignorées et la règle B la nomme.

Points à retenir : règles A à F, seuils dans donnees/assistant/sources.json (« seuils » → « journal_publications »). Chaque
point porte sa règle et ses chiffres ; aucun n'est rédigé à la main.
"""
import argparse, collections, glob, json, os, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "donnees" / "assistant" / "journal_publications.json"
SOURCES = RACINE / "donnees" / "assistant" / "sources.json"
CARTO = Path.home() / "Documents" / "cartographie"
COLONNES = ["numero", "etat", "date_publication", "dossiers", "siret", "organisme", "type_organisme", "departement", "titre", "service"]
NON_RENSEIGNE = "non renseigné"
INDICATEURS = {"total": "démarches", "publiees": "publiées", "dossiers": "dossiers", "organismes": "organismes"}
OBJET = ("Journal des publications : un relevé d'indicateurs par export du descriptif des démarches (data.gouv.fr), lu dans le "
         "slim de l'export. Écrit par scripts/assistant/journal_publications.py (préparation de maj.py), fichier produit : il se "
         "régénère (--reconstruire depuis les slims archivés). Lu par l'onglet « Statistiques » d'explorer.html. « points » : "
         "points à retenir produits par les règles A à F, seuils de sources.json.")


def date_slim(chemin):
    m = re.search(r"(\d{4})(\d{2})(\d{2})\D*$", Path(chemin).stem)
    if not m: sys.exit(f"ARRÊT : pas de date AAAAMMJJ dans le nom {chemin}")
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"


def slims(carto):
    """{date : chemin} de tous les slims, archivés compris ; une date en double garde le fichier hors archives."""
    out = {}
    for f in sorted(glob.glob(str(Path(carto) / "assistant" / "_archives" / "slim*.jsonl"))) + sorted(glob.glob(str(Path(carto) / "assistant" / "slim_*.jsonl"))):
        out[date_slim(f)] = f
    return dict(sorted(out.items()))


def lire(chemin):
    """Lignes du slim en dictionnaires, chacune complétée à la longueur de COLONNES ; rend (lignes, colonnes présentes).
    Une ligne plus longue que les colonnes connues ne bloque rien (le script tourne en fin de préparation, jamais de blocage) :
    ALERTE, les champs en trop sont ignorés (jamais lus en aveugle), et la colonne inconnue est nommée dans « colonnes »
    (« colonne 11 (inconnue) »), où la règle B la signale."""
    lignes, n_max = [], 0
    with open(chemin, encoding="utf-8") as f:
        for l in f:
            if not l.strip(): continue
            r = json.loads(l)
            n_max = max(n_max, len(r))
            lignes.append(dict(zip(COLONNES, list(r[:len(COLONNES)]) + [None] * (len(COLONNES) - len(r)))))
    inconnues = [f"colonne {k} (inconnue)" for k in range(len(COLONNES) + 1, n_max + 1)]
    if inconnues:
        print(f"ALERTE : {chemin} a des lignes de {n_max} colonnes, plus que les {len(COLONNES)} connues : {', '.join(inconnues)} ignorée(s) ; "
              "relevé écrit avec les colonnes connues (règle B) ; ajouter la colonne à COLONNES de journal_publications.py et à extraire_slim.py")
    return lignes, COLONNES[:n_max] + inconnues


def nb(n):
    """Nombre à la française, espace fine insécable entre les milliers."""
    return f"{n:,}".replace(",", "\u202f")


def top(compte, n=5):
    """Les n plus grands, ex aequo départagés par ordre alphabétique (ordre stable d'un export à l'autre)."""
    return [[o, k] for o, k in sorted(compte.items(), key=lambda x: (-x[1], x[0]))[:n]]


def releve(date, lignes, colonnes, prec=None):
    """Relevé d'un export ; prec = (relevé précédent, lignes de l'export précédent) pour les écarts."""
    etats = collections.Counter(r["etat"] for r in lignes)
    typ = lambda r: r["type_organisme"] or NON_RENSEIGNE
    R = {"date": date, "colonnes": colonnes, "total": len(lignes), "publiees": etats["publiee"], "depubliees": etats["depubliee"],
         "closes": etats["close"], "dossiers": sum(r["dossiers"] or 0 for r in lignes),
         "organismes": len({r["siret"] for r in lignes if r["siret"]}),
         "par_type": dict(collections.Counter(typ(r) for r in lignes).most_common())}
    if prec:
        P, lp = prec
        avant = {r["numero"] for r in lp}; ici = {r["numero"] for r in lignes}
        aj = [r for r in lignes if r["numero"] not in avant]
        sir_avant = {r["siret"] for r in lp if r["siret"]}
        entrants = collections.Counter((r["siret"], r["organisme"] or "") for r in lignes if r["siret"] and r["siret"] not in sir_avant)
        from datetime import date as D
        jours = (D.fromisoformat(date) - D.fromisoformat(P["date"])).days
        R.update({"precedent": P["date"], "jours": jours, "ajoutees": len(aj), "retirees": len(avant - ici),
                  "dossiers_delta": R["dossiers"] - P["dossiers"],
                  "ajouts_par_type": dict(collections.Counter(typ(r) for r in aj).most_common()),
                  "ajouts_top_organismes": top(collections.Counter(r["organisme"] or "" for r in aj)),
                  "organismes_entrants": [[o, n] for (s, o), n in sorted(entrants.items(), key=lambda x: (-x[1], x[0][1], x[0][0]))[:5]],
                  "ajouts_plus_de_dossiers": [[f"DN-{r['numero']}", r["dossiers"] or 0, r["organisme"] or ""]
                                              for r in sorted(aj, key=lambda r: (-(r["dossiers"] or 0), r["numero"]))[:5]]})
        semaine = lambda x: round(x * 7 / jours, 1) if jours > 0 else None
        R["par_semaine"] = {"ajoutees": semaine(R["ajoutees"]), "retirees": semaine(R["retirees"]),
                            **{k: semaine(R[k] - P[k]) for k in INDICATEURS}}
    return R


def points(releves, seuils):
    """Points à retenir de chaque relevé (sauf le premier), par les règles A à F. Chaque point : règle, libellé, chiffres."""
    out, vus = {}, set()
    for i, R in enumerate(releves):
        if i == 0 or "precedent" not in R:
            vus |= set(R["par_type"]); continue
        P, L = releves[i - 1], []
        for k, nom in INDICATEURS.items():   # A : variation hebdomadaire au-delà du seuil
            d = R[k] - P[k]; pct = 100 * d * 7 / R["jours"] / P[k] if P[k] and R["jours"] else 0
            if abs(pct) > seuils["variation_hebdo_pct"][k]:
                fr = lambda x: str(x).replace(".", ",")
                L.append({"regle": "A", "libelle": f"{nom} : variation de {fr(f'{pct:+.2f}')} % par semaine, au-delà du seuil de {fr(seuils['variation_hebdo_pct'][k])} %",
                          "chiffres": {"avant": P[k], "apres": R[k], "ecart": d, "jours": R["jours"], "pct_semaine": round(pct, 2)}})
        apparus = [c for c in R["colonnes"] if c not in P["colonnes"]]; disparus = [c for c in P["colonnes"] if c not in R["colonnes"]]
        if apparus or disparus:   # B : champ apparu ou disparu
            L.append({"regle": "B", "libelle": " ; ".join(x for x in (f"colonne apparue dans le relevé : {', '.join(apparus)}" if apparus else "",
                                                                     f"colonne disparue du relevé : {', '.join(disparus)}" if disparus else "") if x),
                      "chiffres": {"colonnes_avant": len(P["colonnes"]), "colonnes_apres": len(R["colonnes"]), "apparus": apparus, "disparus": disparus}})
        for t in R["par_type"]:   # C : type d'organisme jamais vu
            if t not in vus:
                L.append({"regle": "C", "libelle": f"type d'organisme jamais vu : {t}", "chiffres": {"type": t, "demarches": R["par_type"][t]}})
        vus |= set(R["par_type"])
        for o, n in R.get("organismes_entrants", []):   # D : organisme entrant avec plus de N démarches
            if n > seuils["organisme_entrant_demarches"]:
                L.append({"regle": "D", "libelle": f"organisme nouveau avec {nb(n)} démarches d'un coup (seuil : plus de {nb(seuils['organisme_entrant_demarches'])})",
                          "chiffres": {"organisme": o, "demarches": n}})
        for i_d, n, o in R.get("ajouts_plus_de_dossiers", []):   # E : démarche arrivée avec plus de N dossiers
            if n > seuils["demarche_arrivee_dossiers"]:
                L.append({"regle": "E", "libelle": f"démarche arrivée avec {nb(n)} dossiers (seuil : plus de {nb(seuils['demarche_arrivee_dossiers'])})",
                          "chiffres": {"demarche": i_d, "dossiers": n, "organisme": o}})
        if R["publiees"] < P["publiees"] and R["total"] > P["total"]:   # F : publiées en baisse, total en hausse
            L.append({"regle": "F", "libelle": "publiées en baisse alors que le total monte : plus de fermetures que d'ouvertures",
                      "chiffres": {"publiees_avant": P["publiees"], "publiees_apres": R["publiees"], "total_avant": P["total"], "total_apres": R["total"],
                                   "closes_ecart": R["closes"] - P["closes"]}})
        out[R["date"]] = L
    return out


REGLES = {"A": "variation d'un indicateur, ramenée à la semaine, au-delà de son seuil",
          "B": "colonne qui apparaît ou disparaît dans le relevé (le slim lu, produit par extraire_slim.py : la cause peut être notre extraction autant que l'export de data.gouv.fr)",
          "C": "type d'organisme jamais vu",
          "D": "organisme qui entre avec plus de N démarches d'un coup",
          "E": "démarche qui arrive avec plus de N dossiers",
          "F": "publiées en baisse alors que le total monte (fermetures plus nombreuses que les ouvertures)"}


def seuils_sources():
    return json.loads(SOURCES.read_text(encoding="utf-8"))["seuils"]["journal_publications"]


def ecrire(releves, chemin=SORTIE):
    s = seuils_sources(); P = points(releves, s)
    for R in releves: R["points"] = P.get(R["date"], [])
    J = {"objet": OBJET, "regles": REGLES, "seuils": {k: v for k, v in s.items() if k != "note"}, "releves": releves}
    Path(chemin).write_text(json.dumps(J, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return J


def reconstruire(carto):
    out, prec = [], None
    for d, f in slims(carto).items():
        lignes, col = lire(f); R = releve(d, lignes, col, prec); out.append(R); prec = (R, lignes)
    return out


def ajouter(journal, chemin, carto):
    """Relevé du slim `chemin`, comparé au slim de la date précédente du journal ; une date déjà relevée est remplacée."""
    d = date_slim(chemin); lignes, col = lire(chemin)
    garde = [R for R in journal if R["date"] != d]
    avant = [R for R in garde if R["date"] < d]; apres = [R for R in garde if R["date"] > d]
    if apres: sys.exit(f"ARRÊT : le journal a déjà des relevés après le {d} ({apres[0]['date']}) : --reconstruire")
    prec = None
    if avant:
        f = slims(carto).get(avant[-1]["date"])
        if f: prec = (avant[-1], lire(f)[0])
        else: print(f"ALERTE : slim du {avant[-1]['date']} introuvable : relevé du {d} sans écarts")
    R = releve(d, lignes, col, prec)
    return avant + [R]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carto", default=str(CARTO)); ap.add_argument("--slim"); ap.add_argument("--sortie", default=str(SORTIE))
    g = ap.add_mutually_exclusive_group(); g.add_argument("--reconstruire", action="store_true"); g.add_argument("--points", action="store_true")
    a = ap.parse_args()
    actuel = json.loads(Path(a.sortie).read_text(encoding="utf-8"))["releves"] if Path(a.sortie).exists() else []
    for R in actuel: R.pop("points", None)
    if a.reconstruire: rel = reconstruire(a.carto)
    elif a.points: rel = actuel
    else:
        f = a.slim or (list(slims(a.carto).values()) or [None])[-1]
        if not f: sys.exit(f"ARRÊT : aucun slim dans {a.carto}/assistant/")
        rel = ajouter(actuel, f, a.carto)
    J = ecrire(rel, a.sortie)
    D = J["releves"][-1]
    print(f"journal des publications : {len(J['releves'])} relevés ({J['releves'][0]['date']} → {D['date']}) ; dernier : {D['total']} démarches, "
          f"{D['publiees']} publiées, {D['dossiers']} dossiers, {D['organismes']} organismes"
          + (f", +{D['ajoutees']} −{D['retirees']} en {D['jours']} jours" if "ajoutees" in D else "")
          + f" ; points à retenir : {sum(len(R['points']) for R in J['releves'])}")


if __name__ == "__main__":
    main()
