#!/usr/bin/env python3
"""Contrôles de la source unique des indicateurs des services en ligne (donnees/indicateurs/) et de ce qui en est produit.

    python3 scripts/test_indicateurs.py              # I1 à I6, avec leurs cas faux
    python3 scripts/test_indicateurs.py --i5 REV     # preuve I5 : blocs de données de la page à REV contre la page actuelle

I1  forme : onze cases par service dans g o r n, statut d'accessibilité dans TC PC NC ND, fraîcheur dans g o r, public connu.
I2  jointures : chaque note désigne un service et un indicateur existants ; chaque service a une fraîcheur ; pas de doublon.
I3  statut et taux d'accessibilité (TC = 100 %, NC < 50 % ou non audité, PC entre les deux) : alerte, jamais blocage ; la règle 2
    de CORRECTIONS_accessibilite.md fait foi (« le statut est celui que déclare l'opérateur »).
I4  aucun nombre de services, de cases, de verts, de rouges ou de statuts recopié en dur hors des zones produites (page, meta,
    ressources.json, titre et totaux de CORRECTIONS_accessibilite.md) : sync_indicateurs.py --check échoue.
I5  la page lue par le navigateur porte les valeurs de la source (blocs évalués par Node, pas relus comme du texte) ; avec
    --i5 REV, les blocs de la page à REV sont comparés à ceux de la page actuelle (preuve du premier temps : aucune valeur ne change).
I6  chaque contrôle voit son cas faux, ici plutôt que dans test_mutations.py : celui-ci couvre les règles de test_donnees.py et de
    test_selections.py, pas les générateurs sync_*.py.
"""
import contextlib
import copy
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "scripts"))
import sync_indicateurs as I  # noqa: E402

EXTRAIRE = r"""
const h=require("fs").readFileSync(0,"utf8");
const m=h.match(/<!-- indicateurs:début -->\s*<script>([\s\S]*?)<\/script>/);
const src=m?m[1]:[...h.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x=>x[1]).join("\n");
const g=n=>{const i=src.indexOf("const "+n+" =");if(i<0)return null;let j=src.indexOf("=",i)+1,d=0,k=j,q=null;
 for(;k<src.length;k++){const c=src[k];if(q){if(c==="\\"){k++;continue}if(c===q)q=null;continue}if(c==='"'||c==="'"||c==="`"){q=c;continue}
 if("[{".includes(c))d++;else if("]}".includes(c)){d--;if(!d)break;}}return eval("("+src.slice(j,k+1)+")")};
process.stdout.write(JSON.stringify(Object.fromEntries(["GRID","COLS","SVC","ACC","NOTE","FRESH"].map(n=>[n,g(n)]))));
"""
FICHIERS = [I.PAGE, I.CSV_PUBLIE, I.RESSOURCES, I.CORRECTIONS, I.SOURCE + "/services.csv", I.SOURCE + "/notes_cases.csv", I.SOURCE + "/grille.json"]
echecs = []


def dit(ok, quoi, detail=""):
    print(("ok    " if ok else "ÉCHEC ") + quoi + ("" if ok else f" — {detail}"))
    if not ok: echecs.append(quoi)


def blocs(html):
    r = subprocess.run(["node", "-e", EXTRAIRE], input=html, capture_output=True, text=True)
    if r.returncode: raise SystemExit("Node n'a pas pu évaluer les blocs de données : " + r.stderr[-400:])
    return json.loads(r.stdout)


def copie():
    t = Path(tempfile.mkdtemp(prefix="indicateurs_"))
    for rel in FICHIERS:
        (t / rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy(R / rel, t / rel)
    return t


def check(racine):
    with contextlib.redirect_stdout(io.StringIO()) as o:
        code = I.main(["--check"], racine=racine)
    return code, o.getvalue()


def i5(rev):
    avant = subprocess.run(["git", "show", f"{rev}:{I.PAGE}"], cwd=R, capture_output=True, text=True, check=True).stdout
    a, b = blocs(avant), blocs((R / I.PAGE).read_text(encoding="utf-8"))
    for k in a:
        if a[k] == b[k]: print(f"identique  {k}"); continue
        print(f"DIFFÉRENT  {k}")
        if isinstance(a[k], dict):
            for n in sorted(set(a[k]) | set(b[k])):
                if a[k].get(n) != b[k].get(n): print(f"   {n} : {a[k].get(n)} → {b[k].get(n)}")
        else:
            for x in a[k]:
                if x not in b[k]: print(f"   retiré : {x}")
            for x in b[k]:
                if x not in a[k]: print(f"   ajouté : {x}")
    return 0


def main():
    if "--i5" in sys.argv: return i5(sys.argv[sys.argv.index("--i5") + 1])
    D = I.lire()
    K = I.cles(D)

    # I1
    def faux(f):
        d = copy.deepcopy(D); f(d); return I.valider(d)
    cas = {
        "case hors de g o r n": faux(lambda d: d["services"][0].__setitem__("S1", "x")),
        "statut d'accessibilité inconnu": faux(lambda d: d["services"][0].__setitem__("accessibilite_statut", "OK")),
        "fraîcheur n": faux(lambda d: d["services"][0].__setitem__("fraicheur", "n")),
        "public inconnu": faux(lambda d: d["services"][0].__setitem__("public", "entreprise")),
        "colonne de case manquante": faux(lambda d: [s.pop("D3") for s in d["services"]]),
        "rang de fraîcheur en double": faux(lambda d: d["services"][1].__setitem__("fraicheur_rang", d["services"][0]["fraicheur_rang"])),
    }
    ok = not I.valider(D) and all(cas.values()) and len(K) == 11
    dit(ok, f"I1 forme : {len(D['services'])} services, {len(K)} cases chacun ; cas faux vus : " + " ; ".join(f"{k} ({v[0][:70]})" for k, v in cas.items() if v),
        f"source {I.valider(D)[:3]}, cas faux non vus : {[k for k, v in cas.items() if not v]}")

    # I2
    cas = {
        "note d'un service inexistant": faux(lambda d: d["notes"].append({"service": "Service fantôme", "indicateur": "S1", "note": "x"})),
        "note d'un indicateur inconnu": faux(lambda d: d["notes"].append({"service": D["services"][0]["service"], "indicateur": "Z9", "note": "x"})),
        "service en double": faux(lambda d: d["services"].append(copy.deepcopy(d["services"][0]))),
        "service sans fraîcheur": faux(lambda d: d["services"][0].__setitem__("fraicheur", "")),
    }
    dit(all(cas.values()), "I2 jointures ; cas faux vus : " + " ; ".join(f"{k} ({v[0][:60]})" for k, v in cas.items() if v),
        f"non vus : {[k for k, v in cas.items() if not v]}")

    # I3 : alerte seulement
    a = I.alertes_i3(D)
    d = copy.deepcopy(D); d["services"][0].update(accessibilite_statut="TC", accessibilite_taux="90 %")
    d2 = copy.deepcopy(D); d2["services"][0].update(accessibilite_statut="NC", accessibilite_taux="76,56 %")
    tmp = copie(); s = (tmp / I.SOURCE / "services.csv").read_text(encoding="utf-8").split("\n")
    s[1] = s[1].replace(f";{D['services'][0]['accessibilite_statut']};{D['services'][0]['accessibilite_taux']};", ";TC;90 %;", 1)
    (tmp / I.SOURCE / "services.csv").write_text("\n".join(s), encoding="utf-8")
    code, out = check(tmp)
    vu = I.alertes_i3(d) and I.alertes_i3(d2) and "ALERTE I3" in out
    bloque = "I4" not in out and "à mettre à jour : " + I.PAGE in out   # la page diffère, mais aucune règle I3 ne bloque
    dit(vu and bloque, f"I3 alerte, sans bloquer : {len(a)} alerte(s) sur la source ({'; '.join(a) or 'aucune'}) ; cas faux vus : TC à 90 %, NC à 76,56 %",
        f"alertes {I.alertes_i3(d)}, {I.alertes_i3(d2)} ; sortie {out[-300:]}")
    shutil.rmtree(tmp)

    # I4 : un chiffre remis à la main fait échouer --check
    code, out = check(R)
    dit(code == 0, "I4 sync_indicateurs.py --check : sorties à jour, aucun chiffre en dur hors des zones produites", out[-400:])
    c = I.comptes(D)
    retouches = {
        "« 40 services » remis à la main dans la page": (I.PAGE, f"<!--i:services-->{c['services']}<!--/i--> services</b>", f"{c['services']} services</b>"),
        "chiffre changé à la main entre marqueurs": (I.PAGE, f"<!--i:verts-->{c['verts']}<!--/i-->", f"<!--i:verts-->{c['verts'] + 1}<!--/i-->"),
        "meta description changée à la main": (I.PAGE, f"confrontée à {c['services']} services :", f"confrontée à {c['services'] + 1} services :"),
        "ressources.json changé à la main": (I.RESSOURCES, f"confrontée à {c['services']} services", f"confrontée à {c['services'] + 1} services"),
        "totaux de CORRECTIONS changés à la main": (I.CORRECTIONS, f"{c['acc_tc']} conformes,", f"{c['acc_tc'] + 1} conformes,"),
        "jeu publié changé à la main": (I.CSV_PUBLIE, ";TC;", ";PC;"),
        "bloc de données changé à la main": (I.PAGE, '"g g r n n n n n n n g"', '"g g g n n n n n n n g"'),
    }
    vus, manques = [], []
    for nom, (rel, a_, b_) in retouches.items():
        tmp = copie(); p = tmp / rel; t = p.read_bytes().decode("utf-8")
        if a_ not in t: manques.append(f"{nom} (motif absent : {a_})"); shutil.rmtree(tmp); continue
        p.write_bytes(t.replace(a_, b_, 1).encode("utf-8"))
        code, out = check(tmp)
        (vus if code else manques).append(nom); shutil.rmtree(tmp)
    page = (R / I.PAGE).read_text(encoding="utf-8")
    hors = I.residus(page.replace(f"<!--i:services-->{c['services']}<!--/i--> services</b>", f"{c['services']} services</b>"))
    dit(not manques and hors, f"I4 cas faux vus par --check : {', '.join(vus)} ; repérage : {hors}", f"non vus : {manques}")

    # I5 : ce que lit le navigateur est la source
    b = blocs(page)
    svc = [[s["service"], s["operateur"] + I.SUFFIXE_PUBLIC.get(s["public"], ""), s["public"], int(s["methode_beta"]), " ".join(s[k] for k in K)] for s in D["services"]]
    acc = {s["service"]: [s["accessibilite_statut"], s["accessibilite_taux"], s["perimetre"], s["date"], s["source"]] for s in D["services"]}
    notes = {(x["service"], K.index(x["indicateur"])): x["note"] for x in D["notes"]}
    lues = {(n, int(i)): v for n, o in b["NOTE"].items() for i, v in o.items()}
    rangs = sorted(D["services"], key=lambda s: int(s["fraicheur_rang"]))
    fresh = [[s["fraicheur"], s["fraicheur_nom"] or s["service"], s["fraicheur_libelle"]] for s in rangs]
    egal = b["SVC"] == svc and b["ACC"] == acc and lues == notes and b["FRESH"] == fresh and b["GRID"] == D["grille"] and b["COLS"] == D["colonnes"]
    dit(egal, f"I5 blocs évalués par Node égaux à la source : {len(b['SVC'])} services, {len(lues)} notes, {len(b['FRESH'])} fraîcheurs",
        "écart entre la page et la source")

    # Nombres en lettres (table du générateur)
    attendus = {1: "un", 11: "onze", 17: "dix-sept", 21: "vingt et un", 22: "vingt-deux", 32: "trente-deux", 37: "trente-sept",
                40: "quarante", 45: "quarante-cinq", 71: "soixante et onze", 80: "quatre-vingts", 81: "quatre-vingt-un", 99: "quatre-vingt-dix-neuf"}
    faux_ = {n: I.lettres(n) for n, w in attendus.items() if I.lettres(n) != w}
    dit(not faux_, "L1 table des nombres en lettres (21, 71, 80, 81, 99…)", f"{faux_}")

    print("tous les tests passent" if not echecs else f"{len(echecs)} échec(s)")
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(main())
