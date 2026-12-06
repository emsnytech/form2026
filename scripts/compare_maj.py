#!/usr/bin/env python3
"""Compare les données du répertoire à une version de référence, après une mise à jour, et applique les seuils validés.

    python3 scripts/compare_maj.py [--ref origin/main] [--sortie rapport.md] [--json] [--sans-mesure]

Lit les seuils et les sources dans donnees/assistant/sources.json. Contrôles, chacun « ok », « alerte » ou « blocage » :
  1. démarches retirées et ajoutées dans index.json, en part de l'index de référence ;
  2. démarches de Démarche Numérique dont le nombre de dossiers baisse (un compteur cumulé ne baisse pas) ;
  3. contacts perdus : entrées présentes dans la référence et absentes maintenant, pour chaque fichier de contacts ou de
     lieux (France services, préfectures, justice, sites, RDV, contacts des démarches et des fiches) ;
  4. questions de référence : même moteur (l'actuel), index de la référence puis index actuel (mesure.js --index-avant) ;
     bloquant à toute baisse ;
  5. fraîcheur : une source plus vieille que sa fréquence donne une alerte, plus de deux fois sa fréquence un blocage ; une
     date de source qui recule par rapport à la référence est un blocage.
Écrit un rapport Markdown (pour la PR) ; sort en erreur (1) s'il y a au moins un blocage. Ne modifie aucun fichier.
"""
import argparse, datetime, json, os, re, subprocess, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
D = RACINE / "donnees" / "assistant"
NIVEAU = {"ok": 0, "alerte": 1, "blocage": 2}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def git(*a):
    return subprocess.run(["git", *a], cwd=RACINE, capture_output=True, text=True)


def lire_ref(ref, chemin):
    r = git("show", f"{ref}:{chemin}")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def lire(chemin):
    p = RACINE / chemin
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def cle(d, chemin):
    for k in chemin.split("."):
        if not isinstance(d, dict): return None
        d = d.get(k)
    return d


def date_source(ptr, ref=None):
    """Date d'une source : champ du fichier produit, ou date du dernier commit du fichier (« git »)."""
    if "git" in ptr:
        r = git("log", "-1", "--format=%cs", ref or "HEAD", "--", ptr["git"]) if ref else git("log", "-1", "--format=%cs", "--", ptr["git"])
        return r.stdout.strip() or None
    d = lire_ref(ref, ptr["fichier"]) if ref else lire(ptr["fichier"])
    v = cle(d, ptr["cle"]) if d is not None else None
    if ptr.get("format") == "mois" and isinstance(v, str):
        # Libellé d'édition (« édition 15 (octobre 2026) ») : premier jour du mois indiqué.
        m = re.search(r"(" + "|".join(MOIS) + r")\s+(\d{4})", v.lower())
        return f"{m[2]}-{MOIS.index(m[1]) + 1:02d}-01" if m else None
    return v[:10] if isinstance(v, str) else None


def niveau(valeur, alerte, blocage):
    return "blocage" if valeur >= blocage else "alerte" if valeur >= alerte else "ok"


def pct(a, b):
    return 100.0 * a / b if b else 0.0


def entrees(d, cle_):
    """Ensemble des clés (dict) ou nombre d'éléments (liste) d'un champ de comptage."""
    v = d.get(cle_) if isinstance(d, dict) else None
    if isinstance(v, dict): return set(v)
    if isinstance(v, list): return len(v)
    return None


def comptages(sources):
    l = [(s["id"], s["comptage"]) for s in sources["collecte"] + sources["preparation"] if s.get("comptage")]
    return l


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", default="origin/main", help="révision git de référence (défaut : origin/main)")
    ap.add_argument("--sortie", help="écrit le rapport Markdown dans ce fichier")
    ap.add_argument("--json", action="store_true", help="imprime le résultat en JSON")
    ap.add_argument("--sans-mesure", action="store_true", help="ne mesure pas les questions de référence (contrôle rapide)")
    a = ap.parse_args()
    S = json.loads((D / "sources.json").read_text(encoding="utf-8"))
    SE, FJ = S["seuils"], S["frequences_jours"]
    res = []   # (contrôle, niveau, détail)
    lignes = []

    # 1-2. Index : retirées, ajoutées, dossiers en baisse
    avant, apres = lire_ref(a.ref, "donnees/assistant/index.json"), lire("donnees/assistant/index.json")
    if avant is None:
        res.append(("index", "alerte", f"index absent de {a.ref} : pas de comparaison"))
    else:
        A, B = {r["id"]: r for r in avant}, {r["id"]: r for r in apres}
        ret, aj = sorted(set(A) - set(B)), sorted(set(B) - set(A))
        modif = [i for i in set(A) & set(B) if any(A[i].get(k) != B[i].get(k) for k in ("t", "po", "dep"))]
        pr, pa = pct(len(ret), len(A)), pct(len(aj), len(A))
        res.append(("démarches retirées", niveau(pr, SE["demarches_retirees_pct"]["alerte"], SE["demarches_retirees_pct"]["blocage"]),
                    f"{len(ret)} sur {len(A)} ({pr:.2f} %)"))
        res.append(("démarches ajoutées", niveau(pa, SE["demarches_ajoutees_pct"]["alerte"], SE["demarches_ajoutees_pct"]["blocage"]),
                    f"{len(aj)} ({pa:.2f} %)"))
        res.append(("démarches modifiées (titre, portée, département)", "ok", str(len(modif))))
        dn = [i for i in set(A) & set(B) if A[i]["k"] == "dn"]
        baisse = sorted((i for i in dn if (B[i].get("n") or 0) < (A[i].get("n") or 0)), key=lambda i: (B[i].get("n") or 0) - (A[i].get("n") or 0))
        pb = pct(len(baisse), len(dn))
        nb = "blocage" if pb >= SE["dossiers_en_baisse"]["blocage_pct"] else "alerte" if len(baisse) >= SE["dossiers_en_baisse"]["alerte_demarches"] else "ok"
        res.append(("dossiers en baisse", nb, f"{len(baisse)} démarches sur {len(dn)} ({pb:.2f} %)"
                    + ("" if not baisse else " : " + ", ".join(f"{i} {A[i].get('n')}→{B[i].get('n')}" for i in baisse[:10]))))
        if aj:
            recents = sorted(aj, key=lambda i: B[i].get("dp") or "", reverse=True)[:20]
            lignes.append("\n**20 ajouts les plus récents**\n\n" + "\n".join(f"- {i} ({B[i].get('dp') or 'sans date'}) {B[i]['t'][:100]}" for i in recents))
        if ret:
            lignes.append("\n**Retirées** (20 premières)\n\n" + "\n".join(f"- {i} {A[i]['t'][:100]}" for i in ret[:20]))

    # 3. Contacts perdus
    for sid, c in comptages(S):
        if "dossier" in c:
            r = git("ls-tree", "--name-only", f"{a.ref}:{c['dossier']}")
            noms = [n for n in r.stdout.split() if n.endswith(".json")] if r.returncode == 0 else []
            ea, eb = set(), set()
            for n in noms:
                x = lire_ref(a.ref, f"{c['dossier']}/{n}")
                if x and isinstance(entrees(x, c["cle"]), set): ea |= {f"{n}:{k}" for k in entrees(x, c["cle"])}
            for p in sorted((RACINE / c["dossier"]).glob("*.json")):
                x = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(entrees(x, c["cle"]), set): eb |= {f"{p.name}:{k}" for k in entrees(x, c["cle"])}
        else:
            xa, xb = lire_ref(a.ref, c["fichier"]), lire(c["fichier"])
            ea, eb = (entrees(xa, c["cle"]) if xa else None), (entrees(xb, c["cle"]) if xb else None)
        if not ea:
            res.append((f"contacts : {sid}", "ok", "nouveau fichier, pas de comparaison")); continue
        perdus = len(ea - eb) if isinstance(ea, set) else max(0, ea - (eb or 0))
        total = len(ea) if isinstance(ea, set) else ea
        p = pct(perdus, total)
        res.append((f"contacts : {sid}", niveau(p, SE["contacts_perdus_pct"]["alerte"], SE["contacts_perdus_pct"]["blocage"]),
                    f"{perdus} perdus sur {total} ({p:.2f} %)" + (" (nombre seulement)" if not isinstance(ea, set) else "")))

    # 4. Questions de référence
    if a.sans_mesure:
        res.append(("questions de référence", "alerte", "non mesurées (--sans-mesure)"))
    elif avant is not None:
        r = subprocess.run(["node", "scripts/assistant/mesure.js", "--index-avant", a.ref, "--json"], cwd=RACINE, capture_output=True, text=True)
        if r.returncode:
            res.append(("questions de référence", "blocage", "mesure.js en erreur : " + r.stderr.strip()[-300:]))
        else:
            for x in json.loads(r.stdout):
                # Par famille (consigne du 1er décembre 2026) : une baisse du noyau bloque, une baisse de la saison alerte.
                # Les questions « à revoir » (aucune réponse acceptable dans l'index) sont hors du score et listées en tête.
                if x.get("a_revoir"):
                    res.append((f"questions à revoir ({x['liste']})", "alerte", f"{len(x['a_revoir'])} : " + " ; ".join(
                        f"« {q['q']} » ({', '.join(q['ok'])} absente(s) de l'index)" for q in x["a_revoir"][:10])))
                for fam, niveau_baisse in (("noyau", "blocage"), ("saison", "alerte")):
                    va, vb = x["familles"]["avant"][fam], x["familles"]["apres"][fam]
                    if not vb["total"] and not va["total"]: continue
                    pertes = [c for c in x["changent"] if c.get("famille", "noyau") == fam and c["avant"] == "juste" and c["apres"] != "juste"]
                    baisse = vb["juste"] < va["juste"] or vb["juste"] + vb["proche"] < va["juste"] + va["proche"] or pertes
                    res.append((f"questions de référence, {fam} ({x['liste']})", niveau_baisse if baisse else "ok",
                                f"juste {va['juste']}→{vb['juste']}, juste ou proche {va['juste'] + va['proche']}→{vb['juste'] + vb['proche']} sur {vb['total']}"
                                + "".join(f" ; perdue : « {c['q']} »" for c in pertes[:10])))
                if x["changent"]:
                    lignes.append(f"\n**Questions qui changent ({x['liste']})**\n\n" + "\n".join(
                        f"- « {c['q']} » : {c['avant']} {c['p_avant'] or '—'} → {c['apres']} {c['p_apres'] or '—'}" for c in x["changent"]))

        # Historique des scores (6 dernières valeurs) et échantillon d'examen humain (liste fixe de 12 questions du noyau).
        h = lire("donnees/assistant/historique_mesure.json")
        if h and h.get("mesures"):
            for liste in sorted({m["liste"] for m in h["mesures"]}):
                lignes.append(f"\n**Historique des scores ({liste}, 6 dernières mesures)**\n\n| Date | Juste | Juste ou proche | Total | À revoir |\n|---|---|---|---|---|\n"
                              + "\n".join(f"| {m['date']} | {m['juste']} | {m['juste_ou_proche']} | {m['total']} | {m['a_revoir']} |" for m in [m for m in h["mesures"] if m["liste"] == liste][-6:]))
        r = subprocess.run(["node", "scripts/assistant/mesure.js", "--examen"], cwd=RACINE, capture_output=True, text=True)
        if not r.returncode and r.stdout.strip(): lignes.append("\n" + r.stdout.strip())

    # 5. Fraîcheur des sources
    auj = datetime.date.today()
    for s in S["collecte"]:
        d = date_source(s["date"])
        if not d:
            res.append((f"source : {s['id']}", "alerte", "date introuvable")); continue
        age = (auj - datetime.date.fromisoformat(d)).days
        f = FJ.get(s["frequence"]) if s.get("frequence") else None
        n = "ok" if not f else niveau(age, f * SE["source_non_rafraichie"]["alerte_fois_frequence"] + 1, f * SE["source_non_rafraichie"]["blocage_fois_frequence"] + 1)
        dr = date_source(s["date"], a.ref)
        if dr and d < dr: n = "blocage"
        res.append((f"source : {s['id']}", n, f"{d} ({age} j ; {s['frequence'] or 'à la demande'}, {s['mode']})" + (f" ; recule : {dr} → {d}" if dr and d < dr else "")))

    pire = max((NIVEAU[n] for _, n, _ in res), default=0)
    etat = {0: "ok", 1: "alerte", 2: "blocage"}[pire]
    md = [f"### Comparaison avec {a.ref} : {etat}", "", "| Contrôle | État | Détail |", "|---|---|---|"]
    md += [f"| {c} | {n} | {t.replace('|', '/')} |" for c, n, t in res]
    md += lignes
    texte = "\n".join(md) + "\n"
    if a.sortie: Path(a.sortie).write_text(texte, encoding="utf-8")
    print(json.dumps({"etat": etat, "controles": [{"controle": c, "etat": n, "detail": t} for c, n, t in res]}, ensure_ascii=False) if a.json else texte)
    sys.exit(1 if pire == 2 else 0)


if __name__ == "__main__":
    main()
