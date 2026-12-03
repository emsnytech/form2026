#!/usr/bin/env python3
"""Reformulations d'usager (pilote, consigne du 3 décembre 2026, partie A) : 5 à 10 façons de demander chaque démarche ou fiche
en langage courant, indexées avec un poids faible par le moteur (Moteur.chargerReformulations), jamais affichées.

    python3 scripts/assistant/reformulations.py lots [--taille 150]   # lots à générer (titre et description seulement), hors dépôt
    python3 scripts/assistant/reformulations.py verifier               # contrôle les sorties, auto-contrôle, écrit reformulations.json
    python3 scripts/assistant/reformulations.py etat                   # entrées du périmètre sans reformulation ou modifiées depuis

Génération : par Claude Code, par lots, dans la session de mise à jour ; aucune clé d'API ni appel réseau dans ce script.
RÈGLE D'INDÉPENDANCE : la génération ne reçoit que le titre et la description de chaque entrée. Ni les questions de référence,
ni leurs mots, ni les cas de test ne lui sont donnés (sinon la mesure mesurerait la mémoire des questions). Les lots sont
générés par un agent qui ne connaît que ce fichier de règles et le lot.

Règles de génération (rappelées dans chaque lot) :
  1. langage courant, comme le dirait un usager ; pas de reprise du titre officiel ; pas de sigle inventé ;
  2. pas d'information fausse ou absente de la fiche : une reformulation ne promet rien ;
  3. pas de mot générique seul qui attirerait des démarches sans rapport (« feu » seul, « aide » seule) : 2 mots au moins,
     ou une expression complète ;
  4. pas de donnée personnelle ni de nom propre ;
  5. au plus 10 phrases par entrée (5 à 10 attendues).

Contrôles de « verifier » (chaque écart est écarté et compté, jamais corrigé à la main) : nombre de phrases, 2 mots au moins,
mot générique seul, reprise du titre, sigle absent du titre et de la description, chiffres ou adresse (donnée personnelle),
nom propre (mot capitalisé hors titre et description) ; puis AUTO-CONTRÔLE : chaque phrase doit ramener son entrée dans les
10 premiers résultats du moteur (Moteur.search, reformulations comprises), sinon elle est écartée.

Périmètre du pilote (perimetre()) : démarches Démarche Numérique d'au moins SEUIL_DOSSIERS dossiers ; fiches DILA de démarche
en ligne (Téléservice, selNG), de formulaire (formulaireNG, Formulaire) et d'information (Fiche d'information conditionnée),
pour particuliers ou professionnels ;
et, dans tous les cas, les entrées IMPOSEES (démarches pyrotechniques nationales et réponses attendues des questions de vocabulaire
désignées par l'éditeur le 3 décembre 2026 : les identifiants seuls, jamais les questions).
"""
import argparse, collections, glob, hashlib, json, re, subprocess, sys, unicodedata
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]; D = RACINE / "donnees" / "assistant"
SORTIE = D / "reformulations.json"
TRAVAIL = Path.home() / "Documents" / "cartographie" / "reformulations"
SEUIL_DOSSIERS = 20000
# Démarches en ligne et formulaires, et fiches d'information (décision de l'éditeur du 3 décembre 2026, après le blocage du
# premier pilote : reformuler les téléservices sans les fiches d'information faisait passer les premiers devant les secondes).
TYPES_SP = {"Téléservice", "selNG", "formulaireNG", "Formulaire", "Fiche d'information conditionnée"}
IMPOSEES = ["DN-116841", "SP-R14323", "DN-63347", "DN-104726", "SP-R46472", "SP-R64411", "SP-R34630", "SP-R41137", "SP-F1707", "SP-R42185",
            "SP-R69012", "SP-R68865", "SP-R46002", "SP-R14531", "SP-R47816", "SP-R48112", "SP-R20467", "SP-R13984", "DN-160412", "DN-103515",
            "DN-109340", "DN-127051", "DN-42964", "DN-42959", "SP-R59398", "SP-R62504"]
MAX_PHRASES, TOP_AUTOCONTROLE = 10, 10
GENERIQUES = set("""aide aides demande demandes demander dossier dossiers formulaire formulaires document documents papier papiers service services
compte comptes faire avoir obtenir droit droits feu declaration declarer declarations info infos information informations site ligne internet en
le la les un une des de du d l a au aux et ou pour sur avec mon ma mes son sa ses je j veux voudrais comment quoi quel quelle ce cette""".split())
QUESTION = ("Pour chaque entrée (titre et description d'une démarche administrative), écrire 5 à 10 façons dont un usager la demanderait "
            "dans un moteur de recherche, en langage courant.")


def norm(s):
    s = unicodedata.normalize("NFD", s or ""); s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return " ".join(re.findall(r"[a-z0-9]+", s))


def signature(r):
    return hashlib.sha256(((r.get("t") or "") + "\n" + (r.get("d") or "")).encode("utf-8")).hexdigest()[:12]


def perimetre(ix):
    """Identifiants du pilote, dans l'ordre de l'index."""
    imp = set(IMPOSEES)
    return [r["id"] for r in ix if r["id"] in imp
            or (r["k"] == "dn" and (r.get("n") or 0) >= SEUIL_DOSSIERS)
            or (r["k"] == "sp" and r.get("ty") in TYPES_SP and re.search(r"Particuliers|Professionnels", r.get("aud") or ""))]


def lire_index():
    return json.loads((D / "index.json").read_text(encoding="utf-8"))


def lire_sortie():
    return json.loads(SORTIE.read_text(encoding="utf-8")) if SORTIE.exists() else {"entrees": {}}


def a_generer(ix, R):
    E = R.get("entrees", {}); par = {r["id"]: r for r in ix}
    return [i for i in perimetre(ix) if i not in E or E[i].get("sig") != signature(par[i])]


def motif_ecart(p, r):
    """Règle qui écarte une phrase, ou None."""
    m = norm(p).split()
    if len(m) < 2: return "moins de 2 mots"
    if all(w in GENERIQUES for w in m): return "mots génériques seuls"
    t = norm(r.get("t"))
    if norm(p) == t or (len(t.split()) >= 3 and t in norm(p)): return "reprise du titre"
    src = " " + norm((r.get("t") or "") + " " + (r.get("d") or "")) + " "
    for s in re.findall(r"\b[A-Z][A-Z0-9]{1,}\b", p):
        if " " + norm(s) + " " not in src: return "sigle absent de la fiche"
    if re.search(r"\d{5,}|@|\b0\d([ .]?\d\d){4}\b", p): return "donnée personnelle possible"
    for w in re.findall(r"(?<!^)(?<![.!?] )\b[A-ZÉÈÀ][a-zéèêàçîïôû]+\b", p.strip()):
        if " " + norm(w) + " " not in src: return "nom propre absent de la fiche"
    return None


AUTO_JS = r"""const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2],E=JSON.parse(fs.readFileSync(process.argv[3])),K=+process.argv[4];
M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));M.chargerReformulations({entrees:E});
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));const out={};
for(const [id,e] of Object.entries(E)) out[id]=e.p.map(p=>M.search(ix,p,{k:K}).some(x=>x.r.id===id));
console.log(JSON.stringify(out));"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["lots", "verifier", "etat"]); ap.add_argument("--taille", type=int, default=150)
    A = ap.parse_args(); ix = lire_index(); par = {r["id"]: r for r in ix}; R = lire_sortie()
    if A.action == "etat":
        p = perimetre(ix); todo = a_generer(ix, R)
        print(f"Périmètre : {len(p)} entrées ({collections.Counter(par[i]['k'] for i in p)}) ; reformulées : {len(R.get('entrees', {}))} ; à (re)générer : {len(todo)}")
        return
    if A.action == "lots":
        todo = a_generer(ix, R); dl = TRAVAIL / "lots"; dl.mkdir(parents=True, exist_ok=True)
        for f in dl.glob("lot_*.json"): f.unlink()
        for n in range(0, len(todo), A.taille):
            lot = [{"id": i, "titre": par[i]["t"], "description": (par[i].get("d") or "")[:600]} for i in todo[n:n + A.taille]]
            (dl / f"lot_{n // A.taille + 1:02d}.json").write_text(json.dumps({"consigne": QUESTION, "regles": __doc__.split("Règles de génération")[1].split("Contrôles")[0].strip(),
                                                                              "entrees": lot}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(todo)} entrées à générer, en {-(-len(todo) // A.taille)} lot(s) dans {dl} (sorties attendues dans {TRAVAIL / 'sorties'}/lot_NN.json : {{id: [phrases]}})")
        return
    # verifier
    brut = {}
    for f in sorted(glob.glob(str(TRAVAIL / "sorties" / "lot_*.json"))): brut.update(json.loads(Path(f).read_text(encoding="utf-8")))
    ecarts, E = collections.Counter(), {}
    for i, ps in brut.items():
        if i not in par: ecarts["identifiant inconnu"] += len(ps); continue
        vus, ok = set(), []
        for p in ps:
            p = " ".join(str(p).split()); m = motif_ecart(p, par[i])
            if not m and norm(p) in vus: m = "doublon"
            if not m and len(ok) >= MAX_PHRASES: m = "au-delà de 10 phrases"
            if m: ecarts[m] += 1; continue
            vus.add(norm(p)); ok.append(p)
        if ok: E[i] = {"sig": signature(par[i]), "p": ok}
    # Auto-contrôle sur l'index complet : les entrées déjà validées (titre et description inchangés) et les nouvelles ensemble,
    # pour que chaque phrase soit jugée face à toutes les reformulations qui seront publiées.
    for k, v in R.get("entrees", {}).items():
        if k in par and k not in E and v.get("sig") == signature(par[k]): E[k] = v
    tmp = TRAVAIL / "candidates.json"; tmp.write_text(json.dumps(E, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run(["node", "-e", AUTO_JS, str(Path(__file__).with_name("moteur.js")), str(D), str(tmp), str(TOP_AUTOCONTROLE)],
                       capture_output=True, text=True, timeout=3600)
    res = json.loads(r.stdout)
    for i, flags in res.items():
        garde = [p for p, f in zip(E[i]["p"], flags) if f]; ecarts["auto-contrôle (hors des 10 premiers)"] += len(flags) - len(garde)
        if garde: E[i]["p"] = garde
        else: del E[i]
    anciens = {k: v for k, v in R.get("entrees", {}).items() if k in par and v.get("sig") == signature(par[k]) and k not in E}
    E = dict(sorted({**anciens, **E}.items()))
    doc = {"objet": "Reformulations d'usager (pilote, consigne du 3 décembre 2026) : pour chaque entrée, des façons de la demander en langage "
                    "courant, générées par Claude Code à partir du titre et de la description seulement, contrôlées par "
                    "scripts/assistant/reformulations.py (règles et auto-contrôle). Indexées avec un poids faible par Moteur.build, jamais "
                    "affichées. « sig » : signature du titre et de la description au moment de la génération (régénérer si elle change).",
           "date": date.today().isoformat(), "poids": "voir POIDS_REFORMULATION dans moteur.js", "perimetre": {"seuil_dossiers_dn": SEUIL_DOSSIERS, "types_sp": sorted(TYPES_SP), "imposees": IMPOSEES},
           "entrees": E}
    SORTIE.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    n = sum(len(v["p"]) for v in E.values())
    print(f"reformulations.json : {len(E)} entrées, {n} phrases ; écartées : {dict(ecarts)} ; périmètre restant à générer : {len(a_generer(ix, lire_sortie()))}")


if __name__ == "__main__":
    main()
