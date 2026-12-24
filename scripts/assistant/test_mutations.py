#!/usr/bin/env python3
"""Cas faux : chaque règle de test_donnees.py et des contrôles de propriété de test_selections.py doit les voir.

    python3 scripts/assistant/test_mutations.py

Pour chaque règle, une copie des données du dépôt est faussée exprès (entrée dupliquée, titre vidé, démarche close
réintroduite, fiche proposée deux fois…) dans un dossier temporaire, puis le test est relancé dessus. La règle doit répondre
ÉCHEC (ALERTE pour une baisse expliquée par des variantes sorties). Une règle qui ne voit pas son cas faux fait échouer ce
script : elle ne protège plus rien. À compléter à chaque règle ajoutée (consigne du 1er décembre 2026, « jeux de test fiables »).
"""
import copy, json, re, subprocess, sys, tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[2]; D = R / "donnees" / "assistant"
BASE = {f: json.loads((D / f).read_text(encoding="utf-8")) for f in ("index.json", "plus_demandees.json", "a_la_une.json", "actualite_nationales.json", "retours_spp.json", "retours_spp_revue.json")}
TEMOINS = {c["id"] for c in json.loads((D / "cas_temoins.json").read_text(encoding="utf-8"))["cas"]}
ix = lambda d: d["index.json"]


def baisse(d):   # 6 % d'entrées en moins, cas témoins gardés
    d["index.json"] = ix(d)[:int(len(ix(d)) * 0.94)] + [r for r in ix(d)[int(len(ix(d)) * 0.94):] if r["id"] in TEMOINS]


def hausse(pct):   # pct % d'entrées en plus (copies renumérotées)
    return lambda d: ix(d).extend({**r, "id": f"DN-{9000000 + i}"} for i, r in enumerate([r for r in ix(d) if r["k"] == "dn"][:int(len(ix(d)) * pct / 100)]))


def epure(d, champ, ids):  # retire des variantes d'une ligne et divise ses dossiers par 3
    # champ None : la première ligne qui a plus de `ids` variantes (le cas « variantes sorties » ne dépend pas de la place
    # d'une ligne, qui change chaque semaine : le 8 décembre 2026, la 2e ligne était nouvelle et n'avait qu'une variante).
    L = d["a_la_une.json"]["retenues"]
    if champ is None:   # aucune ligne assez fournie : le cas faux est impossible, le script échoue (il ne saute jamais le cas)
        champ = next((i for i, x in enumerate(L) if len(x["ids"]) > ids), None)
        if champ is None: raise SystemExit(f"aucune ligne de « À la une » avec plus de {ids} variantes : cas faux P3 (alerte) impossible")
    r = L[champ]; r["ids"] = r["ids"][:ids] if ids else r["ids"]; r["dossiers"] //= 3


def ligne_fabriquee(d):
    """Cas faux P3 (alerte), indépendant des données de la semaine (décision de l'éditeur du 24 décembre 2026) : une ligne de
    « À la une » fabriquée dans la copie de test, avec cinq variantes (démarches DN réelles de l'index) et 3 000 dossiers, est
    posée dans la version précédente (« avant ») ; la version courante garde la même ligne avec trois variantes et 1 000
    dossiers. P3 doit répondre ALERTE (baisse expliquée par des variantes sorties)."""
    ids = [r["id"] for r in ix(d) if r["k"] == "dn"][:5]
    if len(ids) < 5: raise SystemExit("moins de 5 démarches DN dans l'index : cas faux P3 (alerte) impossible")
    L = d["a_la_une.json"]["retenues"]
    ligne = {**copy.deepcopy(L[0]), "cle": "ligne fabriquee cas faux p3", "titre": "Ligne fabriquée (cas faux P3)", "ids": ids, "dossiers": 3000, "variantes": 5}
    av = copy.deepcopy(d["a_la_une.json"]); av["retenues"] = av["retenues"] + [copy.deepcopy(ligne)]
    d["__avant__"] = {"a_la_une.json": av}
    L.append({**ligne, "ids": ids[:3], "dossiers": 1000, "variantes": 3})


def premier_extrait(d):
    c = next(v for v in d["retours_spp.json"]["cibles"].values() if v["extraits"]); return c, c["extraits"][0]


def b_avec_trois_a(d):   # un B choisi alors que la cible a trois A : le premier extrait remplacé par un B revu du même réservoir
    V = d["retours_spp_revue.json"]["verdicts"]
    for c in d["retours_spp.json"]["cibles"].values():
        res = c["reservoir"]; b = [x for x in res if V.get(x, {}).get("v") == "B"]
        if sum(V.get(x, {}).get("v") == "A" for x in res) >= 3 and b: c["extraits"][0]["empreinte"] = b[0]; return
    raise SystemExit("aucune cible avec trois A et un B : cas faux R12 impossible")


def b_avant_a(d):   # ordre d'affichage : le B d'une cible qui a des A et un B passe en tête
    for c in d["retours_spp.json"]["cibles"].values():
        v = [e["v"] for e in c["extraits"]]
        if "A" in v and "B" in v: c["extraits"].insert(0, c["extraits"].pop(v.index("B"))); return
    raise SystemExit("aucune cible avec un A et un B : cas faux R5 impossible")


CAS = [  # (règle attendue, niveau attendu, script, mutation)
    ("I1", "ÉCHEC", "test_donnees.py", lambda d: ix(d).append(dict(ix(d)[0]))),
    ("I2", "ÉCHEC", "test_donnees.py", lambda d: ix(d)[0].update(id="DN-12a")),
    ("I3", "ÉCHEC", "test_donnees.py", lambda d: ix(d)[5].update(t="")),
    ("I4", "ÉCHEC", "test_donnees.py", lambda d: next(r for r in ix(d) if r["k"] == "sp").update(u="")),
    ("I5", "ÉCHEC", "test_donnees.py", lambda d: ix(d).append({**next(r for r in ix(d) if r["k"] == "dn"), "id": "DN-9999999", "o": "", "on": "", "oa": ""})),
    ("I7", "ÉCHEC", "test_donnees.py", baisse),
    ("I7", "ÉCHEC", "test_donnees.py", hausse(11)),
    ("I7", "ALERTE", "test_donnees.py", hausse(7)),   # seuil asymétrique : une hausse de 7 % alerte sans bloquer
    ("T DN-161645", "ÉCHEC", "test_donnees.py", lambda d: d.update({"index.json": [r for r in ix(d) if r["id"] != "DN-161645"]})),
    ("T DN-138339", "ÉCHEC", "test_donnees.py", lambda d: ix(d).append({"k": "dn", "id": "DN-138339", "t": "Bourse départementale d'études 2026-2027", "o": "CD Aube", "u": "bourse", "dep": "10", "po": "dep"})),
    # Extraits Services Publics+ (retours_spp.json) : un courriel dans un extrait, quatre extraits pour une cible, une fiche qui
    # n'affiche plus de vigilance mais garde son repli.
    ("R3", "ÉCHEC", "test_donnees.py", lambda d: next(iter(d["retours_spp.json"]["cibles"].values()))["extraits"][0].update(texte="Écrivez-moi à usager.test" + "@" + "exemple.fr pour la suite du dossier, merci.")),
    ("R4", "ÉCHEC", "test_donnees.py", lambda d: (lambda c: c["extraits"].extend([dict(c["extraits"][0])] * (4 - len(c["extraits"]))))(next(iter(d["retours_spp.json"]["cibles"].values())))),
    ("R7", "ÉCHEC", "test_donnees.py", lambda d: next(r for r in ix(d) if r["id"] == next(iter(d["retours_spp.json"]["fiches"]))).pop("spp")),
    # Revue d'identifiabilité : un texte non revu, un texte jugé C, un retour absent de l'export (hors du réservoir), un B
    # choisi alors que la cible a trois A.
    ("R9", "ÉCHEC", "test_donnees.py", lambda d: d["retours_spp_revue.json"]["verdicts"].pop(premier_extrait(d)[1]["empreinte"])),
    ("R9", "ÉCHEC", "test_donnees.py", lambda d: d["retours_spp_revue.json"]["verdicts"][premier_extrait(d)[1]["empreinte"]].update(v="C")),
    ("R11", "ÉCHEC", "test_donnees.py", lambda d: (lambda c, e: c["reservoir"].remove(e["empreinte"]))(*premier_extrait(d))),
    ("R12", "ÉCHEC", "test_donnees.py", b_avec_trois_a),
    ("R5", "ÉCHEC", "test_donnees.py", b_avant_a),
    ("R10", "ÉCHEC", "test_donnees.py", lambda d: d["retours_spp_revue.json"]["verdicts"][premier_extrait(d)[1]["empreinte"]].update(texte=premier_extrait(d)[1]["texte"])),
    ("P1", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["suivantes"].append(copy.deepcopy(d["a_la_une.json"]["retenues"][1]))),
    ("P1", "ÉCHEC", "test_selections.py", lambda d: d["plus_demandees.json"]["candidates_nationales"][9].update(fiche_proposee=d["plus_demandees.json"]["candidates_nationales"][4]["fiche_proposee"])),
    ("P2", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["retenues"][2]["ids"].append("DN-138339")),
    ("P3", "ÉCHEC", "test_selections.py", lambda d: epure(d, 4, 0)),
    ("P3", "ALERTE", "test_selections.py", ligne_fabriquee),
    ("P6", "ÉCHEC", "test_selections.py", lambda d: d["plus_demandees.json"].update(candidates_nationales=[])),
    ("P4", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["editeur"]["epingle"].append("demarche inexistante")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: next(iter(d["plus_demandees.json"]["editeur"]["fiche_imposee"].values())).update(fiche="SP-R0")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: next(iter(d["plus_demandees.json"]["editeur"]["fiche_imposee"].values())).update(raison="")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: [v.update(fiche="SP-R46083") for v in d["plus_demandees.json"]["editeur"]["fiche_imposee"].values()]),
]

rates = 0
with tempfile.TemporaryDirectory() as tmp:
    for n, (regle, niveau, script, muter) in enumerate(CAS):
        d = Path(tmp) / str(n); d.mkdir(); data = copy.deepcopy(BASE); muter(data)
        avant = D
        if "__avant__" in data:   # version précédente fabriquée : les fichiers du dépôt, sauf ceux que la mutation remplace
            avant = Path(tmp) / f"{n}_avant"; avant.mkdir()
            for f, v in {**BASE, **data.pop("__avant__")}.items(): (avant / f).write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        for f, v in data.items(): (d / f).write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        opt = ["--index", str(d / "index.json"), "--retours", str(d / "retours_spp.json"), "--revue", str(d / "retours_spp_revue.json")] if script == "test_donnees.py" else ["--donnees", str(d)]
        out = subprocess.run([sys.executable, str(Path(__file__).with_name(script)), *opt, "--avant", str(avant)], cwd=R, capture_output=True, text=True).stdout
        vu = next((l for l in out.splitlines() if l.startswith(niveau) and l[8:].startswith(regle)), None)
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({niveau})" + (f" — {vu[8:150]}" if vu else " : la règle ne protège plus rien"))
        rates += not vu
# National avant local (moteur.js) : règle coupée, NL1 de test_moteur.js (même calcul) voit la démarche du Maine-et-Loire repasser devant.
MOTEUR = Path(__file__).with_name("moteur.js").read_text(encoding="utf-8")
with tempfile.TemporaryDirectory() as tmp:
    m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace("NATIONAL_AVANT_LOCAL: true", "NATIONAL_AVANT_LOCAL: false", 1), encoding="utf-8")
    code = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const l=M.choisir(ix,"je souhaite déclarer un feu d'artifice",{k:20}).liste,a=l.findIndex(r=>r.id==='DN-116841'),b=l.findIndex(r=>r.id==='DN-88142');console.log(a>=0&&a<b?'nationale avant':'locale avant');"""
    p = subprocess.run(["node", "-e", code, str(m), str(D)], capture_output=True, text=True).stdout.strip()
    vu = "NATIONAL_AVANT_LOCAL: true" in MOTEUR and p == "locale avant"
    print(("OK      " if vu else "RATÉ    ") + f"NL1 voit son cas faux (règle « national avant local » coupée : {p})")
    rates += not vu; CAS.append(None)

# DL (PR G) : moteur qui ne lit plus dl (depEffectif réduit à dep) ; DL de test_moteur.js (même calcul) voit les démarches
# du sous-ensemble « local » rester dans leur ancien département et manquer dans celui du lieu.
with tempfile.TemporaryDirectory() as tmp:
    m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace("const depEffectif = (r) => (r && (r.dl || r.dep)) || \"\";", "const depEffectif = (r) => (r && r.dep) || \"\";", 1), encoding="utf-8")
    code = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const DL=ix.recs.filter(r=>r.dl),l=(r,d)=>M.search(ix,r.t,{dep:d,k:20}).some(y=>y.r.id===r.id);
console.log(DL.filter(r=>!l(r,r.dl)||l(r,r.dep)).length+'/'+DL.length);"""
    p = subprocess.run(["node", "-e", code, str(m), str(D)], capture_output=True, text=True).stdout.strip()
    vu = "(r.dl || r.dep)" in MOTEUR and p.split("/")[0] not in ("", "0")
    print(("OK      " if vu else "RATÉ    ") + f"DL voit son cas faux (moteur qui ne lit plus dl : {p} démarches hors de leur département du lieu)")
    rates += not vu; CAS.append(None)

# France services (ou_aller.js) : chaque règle de FS1, FS5 et FS6 (test_moteur.js, même calcul) voit son cas faux.
OU = Path(__file__).with_name("ou_aller.js").read_text(encoding="utf-8")
FS_JS = """const vm=require('vm'),fs=require('fs'),ou=fs.readFileSync(process.argv[1],'utf8'),D=process.argv[2];
const src=ou.slice(ou.indexOf('const LISTE_FS'),ou.indexOf('\\n',ou.indexOf('const inviterFS')));const cx={};vm.runInNewContext(src+';this.F={choisirFS,plafonner,inviterFS};',cx);const F=cx.F;
const S=JSON.parse(fs.readFileSync(D+'/france_services.json')),C=Object.fromEntries(S.champs.map((k,i)=>[k,i]));
const km=(a,b,c,d)=>{const R=6371,r=Math.PI/180,x=Math.sin((c-a)*r/2)**2+Math.cos(a*r)*Math.cos(c*r)*Math.sin((d-b)*r/2)**2;return 2*R*Math.asin(Math.sqrt(x));};
const ch=F.choisirFS(S.structures,C,{code:'06088',lat:43.7031,lon:7.2661},'06000',km);
const pts=[{nom:'s',lat:1,lon:1},{nom:'c',lat:1,lon:1},...ch.carte.map(([d,f],i)=>({nom:f[C.nom],lat:1,lon:1,fs:true,liste:i<3,d}))];
console.log(JSON.stringify({FS1:ch.liste.every(x=>x[1][C.code_postal]==='06000'),FS5:F.plafonner(pts).length===6,FS6:!F.inviterFS({pub:'association'})}));"""
MUT_FS = [("FS5", "plafond de la carte porté à 7 points", "CARTE_POINTS = 6", "CARTE_POINTS = 7"),
          ("FS1", "code postal ignoré dans l'ordre de la liste", "const liste = cp ? tous", "const liste = false ? tous"),
          ("FS6", "invitation affichée pour une association", 'pub === "association" || identite', 'pub === "associationX" || identite')]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_FS:
        m = Path(tmp) / "ou_aller.js"; m.write_text(OU.replace(avant, apres, 1), encoding="utf-8")
        r = json.loads(subprocess.run(["node", "-e", FS_JS, str(m), str(D)], capture_output=True, text=True).stdout or "{}")
        vu = avant in OU and r.get(regle) is False
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
# Moteur : « obtenir » retiré de GENERAUX, la règle VF1 de test_moteur.js (même calcul) doit voir « Votre démarche » disparaître.
MOTEUR = Path(__file__).with_name("moteur.js").read_text(encoding="utf-8")
with tempfile.TemporaryDirectory() as tmp:
    m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace('+ "obtenir toucher', '+ "toucher', 1), encoding="utf-8")
    code = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const C=M.choisir(ix,"comment obtenir la prime d'activité",{k:20});console.log(C.principal?C.principal.id:'aucune');"""
    p = subprocess.run(["node", "-e", code, str(m), str(D)], capture_output=True, text=True).stdout.strip()
    vu = m.read_text(encoding="utf-8") != MOTEUR and p != "SP-R42726"
    print(("OK      " if vu else "RATÉ    ") + f"VF1 voit son cas faux (« obtenir » retiré de GENERAUX : « comment obtenir la prime d'activité » → {p}, SP-R42726 attendu)")
    rates += not vu; CAS.append(None)
# Moteur : règle de clôture coupée (motif de titre qui ne trouve plus rien), CT1 de test_moteur.js (même calcul) doit voir
# « Clôturer Mon espace santé » repasser devant « Activer Mon espace santé ».
with tempfile.TemporaryDirectory() as tmp:
    m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace("CLOTURE_TITRE = /^ (cloturer|", "CLOTURE_TITRE = /^ (?!x)x(cloturer|", 1), encoding="utf-8")
    code = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const C=M.choisir(ix,"mon espace santé",{k:20});console.log(C.principal?C.principal.id:'aucune');"""
    p = subprocess.run(["node", "-e", code, str(m), str(D)], capture_output=True, text=True).stdout.strip()
    vu = m.read_text(encoding="utf-8") != MOTEUR and p != "SP-R60692"
    print(("OK      " if vu else "RATÉ    ") + f"CT1 voit son cas faux (règle de clôture coupée : « mon espace santé » → {p}, SP-R60692 attendu)")
    rates += not vu; CAS.append(None)
# Moteur : condition « même objet » retirée (permutation trop large, première version du 8 décembre 2026), CT3 de
# test_moteur.js (même calcul) doit voir une des cinq formulations changer.
with tempfile.TemporaryDirectory() as tmp:
    m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace(" && sansVerbe(out[j]) === sansVerbe(out[j + 1])", "", 1), encoding="utf-8")
    code = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const P=(q)=>{const C=M.choisir(ix,q,{k:20});return (C.principal?C.principal.id:'-')+' | '+M.search(ix,q,{k:5}).map(y=>y.r.id).join(' ');};
const Q=['fin de bail commercial','assurance habitation déménagement','mettre fin à mon contrat de téléphone','arrêter mon abonnement internet',"contrat d'assurance"];
const a=Q.map(P);M.CLOTURE_VOISINS=false;const s=Q.map(P);console.log(Q.filter((q,i)=>a[i]!==s[i]).join(' ; ')||'aucune');"""
    p = subprocess.run(["node", "-e", code, str(m), str(D)], capture_output=True, text=True).stdout.strip()
    vu = m.read_text(encoding="utf-8") != MOTEUR and p not in ("", "aucune")
    print(("OK      " if vu else "RATÉ    ") + f"CT3 voit son cas faux (condition « même objet » retirée : formulations changées : {p})")
    rates += not vu; CAS.append(None)
# Filtre des extraits (qualite.py, texte_publiable) : chaque règle coupée, R1 de test_donnees.py voit le texte faux gardé ;
# la limite de 600 caractères réintroduite, R2 (volume) voit le texte long propre écarté.
QUAL = Path(__file__).with_name("qualite.py").read_text(encoding="utf-8")
MUT_Q = [("R1", "règle du courriel coupée", r'("courriel", re.compile(r"[\w.+-]+@', r'("courriel", re.compile(r"(?!x)x[\w.+-]+@'),
         ("R1", "règle des 6 chiffres coupée", r're.compile(r"\d(?:[ .-]?\d){5,}")', r're.compile(r"\d(?:[ .-]?\d){50,}")'),
         ("R1", "règle des deux mots capitalisés coupée", 'return "deux mots capitalisés (nom de personne possible)"', 'pass'),
         ("R1", "liste santé sans « maladie »", '"santé": r"maladies?|', '"santé": r"'),
         ("R2", "limite de 600 caractères réintroduite", '    if len(t) > TEXTE_BORNE:', '    if len(t) > 600: return "plus de 600 caractères"\n    if len(t) > TEXTE_BORNE:')]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_Q:
        m = Path(tmp) / "qualite.py"; m.write_text(QUAL.replace(avant, apres, 1), encoding="utf-8")
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("test_donnees.py")), "--qualite", str(m)], cwd=R, capture_output=True, text=True).stdout
        vu = avant in QUAL and any(l.startswith("ÉCHEC") and l[8:].startswith(regle) for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
# Catalogue (update_demarches_catalog.py) : a_siret relu sur le SIRET de l'organisme (service.siret), comme avant la consigne
# du 6 décembre 2026 ; C2 de test_catalogue.py doit voir une démarche sans champ SIRET marquée a_siret = 1. Puis le RNA ignoré
# (toujours 0, comme avant) : C1 doit le voir.
CATA = (R / "scripts" / "update_demarches_catalog.py").read_text(encoding="utf-8")
MUT_C = [("C2", "SIRET de l'organisme lu pour a_siret", '"a_siret": a_siret,', '"a_siret": 1 if svc.get("siret") else 0,'),
         ("C1", "a_rna toujours 0", '"a_rna": a_rna,', '"a_rna": 0,'),
         # Partie A (valeurs codifiées) : la fusion mensuelle efface un public codé et son marqueur ; le garde-fou aveugle ;
         # --corriger-siret-rna recalcule un champ codifié.
         ("C4", "valeur codifiée effacée par la fusion mensuelle", '        x["etat"] = f["state"]', '        x.pop("codification", None); x["categorie"] = None\n        x["etat"] = f["state"]'),
         ("C4", "garde-fou des valeurs codifiées aveugle", "and apres.get(d) != v)", "and False)"),
         ("C5", "a_siret codifié recalculé par --corriger-siret-rna", 'if "a_siret" in cod or "a_rna" in cod:', "if False:")]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_C:
        m = Path(tmp) / "update_demarches_catalog.py"; m.write_text(CATA.replace(avant, apres, 1), encoding="utf-8")
        out = subprocess.run([sys.executable, str(R / "scripts" / "test_catalogue.py"), "--script", str(m)], cwd=R, capture_output=True, text=True).stdout
        vu = avant in CATA and any(l.startswith("ÉCHEC") and l[8:].startswith(regle) for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
# Codification des démarches nouvelles (consigne du 6 décembre 2026, phase 1) : règles de codification_regles.py faussées
# (K2, K3), secours de build_index.py lu aussi pour les démarches enrichies (K4), fichier et index faussés (K1, K5) ;
# test_codification.py doit voir chacun.
CODIF = Path(__file__).with_name("codification_regles.py").read_text(encoding="utf-8")
BIDX = Path(__file__).with_name("build_index.py").read_text(encoding="utf-8")
MUT_K = [("K2", "pièce Kbis, statuts, RCS plus récupérables par API", "codification_regles.py", "return bool(_PJ_SIMPLE(libelle) or", "return bool(False or"),
         ("K2", "champs des blocs répétables ignorés (RNA d'un bloc perdu)", "codification_regles.py", 'yield from aplatir(c.get("champDescriptors"))', "pass"),
         ("K2", "numéro CERFA lu seulement collé au mot", "codification_regles.py", "cerfa[^0-9]{0,10}", "cerfa[^0-9]{0,1}"),
         ("K3", "champ jugé remplacé par la règle", "codification_regles.py", "if v is None or k in e: continue", "if v is None: continue"),
         ("K4", "secours lu aussi pour une démarche enrichie", "build_index.py", "if fr.get('enrichissement_en_attente') else None", "if True else None"),
         ("K6", "seuil de précision des règles du public abaissé à 90 %", "codification_regles.py", 'r.get("precision_stricte", 0) >= 0.95', 'r.get("precision_stricte", 0) >= 0.90'),
         ("K6", "règle produisant agent_public admise", "codification_regles.py", 'r.get("categorie") in PUBLIC_PERMIS and r.get("categorie") != "agent_public"', "True"),
         ("K6", "règle du public appliquée à une démarche enrichie", "codification_regles.py", 'if not fiche.get("enrichissement_en_attente"): return None', "pass"),
         ("K8", "« [Qualif …] » soumis au seuil de dossiers", "demarches_test.json", '"revue_au_dela_du_seuil": false', '"revue_au_dela_du_seuil": true'),
         ("K14", "motif retiré : « test » en tête de titre", "demarches_test.json", '"motif": "^[\\\\W_]*tests?\\\\b"', '"motif": "^$jamais"'),
         ("K14", "faux positif : protection des objets d'évaluation retirée (« test de connaissance du français » écarté)", "demarches_test.json", '"motif": "\\\\btests?\\\\s+(?:d', '"motif": "^$jamais(?:d'),
         ("K14", "test certain écarté au-dessus du seuil de dossiers", "demarches_test.py", 'if (dossiers or 0) >= D["seuil"]:', "if False:"),
         ("K14", "décisions de l'éditeur ignorées", "demarches_test.py", 'if i in D["confirmes"]:', "if False:"),
         ("K14", "protection gardée malgré un marqueur fort", "demarches_test.py", "if forts: return", "if False: return"),
         ("K15", "démarche de test gardée dans la codification", "codification_regles.py", "        if ident in tests:", "        if False:"),
         ("K15", "champs codés laissés sur une démarche de test", "codification_catalogue.py", "else: x[k] = None", "else: pass"),
         ("K15", "marque de test gardée sur une démarche qui n'en est plus une", "codification_catalogue.py", "for k in CHAMPS_TEST: x.pop(k, None)", "pass"),
         ("K16", "build_index.py n'écarte plus les démarches de test", "build_index.py", "if vt['test']: skipped['test']+=1;", "if False: skipped['test']+=1;"),
         ("K16", "motif propre réintroduit dans build_index.py", "build_index.py", "    vt=est_demarche_test(titre,org,nd,state,num)", "    if re.search(r'\\b(test|essai|brouillon)\\b',titre or '',re.I): pass\n    vt=est_demarche_test(titre,org,nd,state,num)"),
         ("K13", "M1 avec un support de 2 démarches", "codification_regles.py", "MINISTERE_SUPPORT_MIN = 3", "MINISTERE_SUPPORT_MIN = 2"),
         ("K13", "M1 sur un organisme à deux ministères (majorité)", "codification_regles.py", "if len(c) == 1 and next(iter(c))", "if next(iter(c))"),
         ("K13", "M1 appliqué à une démarche enrichie", "codification_regles.py", 'if fiche.get("enrichissement_en_attente") is not True:', "if False:"),
         ("K13", "M1 appris aussi sur les démarches en attente", "codification_regles.py", 'if r.get("enrichissement_en_attente") or not r.get("organisme"): continue', 'if not r.get("organisme"): continue'),
         ("K13", "E1 sans filtre des identifiants vides", "codification_regles.py", 'for x in liste if x.get("demarche_numerique_id") is not None}', "for x in liste if 'demarche_numerique_id' in x}"),
         ("K11", "démarche enrichie écrite par le report dans le catalogue", "codification_catalogue.py",
          'if not x.get("enrichissement_en_attente"): err.append(f"{ident} est enrichie : jamais écrite"); continue', "pass"),
         ("K11", "marqueur de codification non posé", "codification_catalogue.py", "x.pop(MARQUEUR, None); x[MARQUEUR] = m;", "pass;"),
         # Niveau estimé et gains (consigne « niveau estimé et gains », décembre 2026)
         ("K18", "seuil de précision abaissé à 90 %", "niveau_estime.json", '"precision_min": 0.95', '"precision_min": 0.9'),
         ("K18", "règle R1 élargie (5 pièces au lieu de 8)", "niveau_estime.json", '"nb_pj_min": 8', '"nb_pj_min": 5'),
         ("K18", "valeur centrale du gain administration changée", "niveau_estime.json", '"admin_central": 8.96', '"admin_central": 9.05'),
         ("K18", "précision vérifiée sur les seules démarches enrichies (échantillon de 500 ignoré)", "niveau_estime.py", "for k in m)", 'for k in ["enrichies"])'),
         ("K18", "règle appliquée sans être admise", "niveau_estime.py", 'if r["id"] in admises and couvre(', "if couvre("),
         ("K18", "arrondi différent de celui du CSV v8", "niveau_estime.py", "return round(x * 100) / 100", "return round(x, 2)"),
         ("K18", "valeur de l'heure inversée (particulier / personne morale)", "niveau_estime.py", 'D["_gains"]["taux"][bool(for_individual)]', 'D["_gains"]["taux"][not for_individual]'),
         ("K19", "niveau estimé écrit dans le champ d'origine niveau_brut_v7", "codification_regles.py", 'out["niveau_estime"] = {"valeur": niv, "regle": rid}', 'out["niveau_brut_v7"] = {"valeur": niv, "regle": rid}'),
         ("K19", "niveau et gain de dématérialisation estimés sans règle sûre (« modéré » par défaut)", "codification_regles.py",
          '    if niv:\n        out["niveau_estime"]', '    niv = niv or "modere"\n    if niv:\n        out["niveau_estime"]'),
         ("K19", "niveau estimé périmé laissé dans le catalogue", "codification_catalogue.py", 'if k in x and not e.get(k): x.pop(k); c["modifiees"] += 1', "pass"),
         ("K19", "niveau estimé reporté dans niveau_brut_v7 (entrerait dans le mix)", "codification_catalogue.py", 'x[k] = v["valeur"]; m[k] = marque(k, v)',
          'x[{"niveau_estime": "niveau_brut_v7", "gain_admin_central_calcule": "gain_admin_central_v7"}.get(k, k)] = v["valeur"]; m[k] = marque(k, v)'),
         ("K20", "mise à jour mensuelle qui efface le niveau estimé", "update_demarches_catalog.py", '        x["etat"] = f["state"]\n', '        x["etat"] = f["state"]; x.pop("niveau_estime", None)\n'),
         ("K20", "total qui bouge : mix du compteur compté avec les gains calculés", "update_demarches_catalog.py",
          'enrichis = [x for x in kept if x.get("gain_admin_central_v7") is not None]', 'enrichis = [x for x in kept if x.get("gain_admin_central_v7") is not None or x.get("gain_admin_central_calcule") is not None]')]
CCAT = Path(__file__).with_name("codification_catalogue.py").read_text(encoding="utf-8")
DEFT = (D / "demarches_test.json").read_text(encoding="utf-8")
MODT = Path(__file__).with_name("demarches_test.py").read_text(encoding="utf-8")
DEFN = (D / "niveau_estime.json").read_text(encoding="utf-8")
MODN = Path(__file__).with_name("niveau_estime.py").read_text(encoding="utf-8")
UPD = (R / "scripts" / "update_demarches_catalog.py").read_text(encoding="utf-8")
SRC_K = {"codification_regles.py": (CODIF, "--script"), "build_index.py": (BIDX, "--build-index"), "codification_catalogue.py": (CCAT, "--catalogue-script"),
         "demarches_test.json": (DEFT, "--definition"), "demarches_test.py": (MODT, "--module"),
         "niveau_estime.json": (DEFN, "--niveau-def"), "niveau_estime.py": (MODN, "--niveau-module"), "update_demarches_catalog.py": (UPD, "--update-script")}
with tempfile.TemporaryDirectory() as tmp:
    def k(regle, quoi, args, vu_avant=True):
        global rates
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("test_codification.py")), *args], cwd=R, capture_output=True, text=True).stdout
        vu = vu_avant and any(l.startswith("ÉCHEC") and l[8:].startswith(regle) for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
    for regle, quoi, fichier, avant, apres in MUT_K:
        src, opt = SRC_K[fichier]
        m = Path(tmp) / fichier; m.write_text(src.replace(avant, apres, 1), encoding="utf-8")
        k(regle, quoi, [opt, str(m)], avant in src)
    cn = json.loads((D / "codification_nouvelles.json").read_text(encoding="utf-8"))
    cat = {r["demarche"]: r for f in sorted(R.glob("app_demarches_*.json")) for r in json.loads(f.read_text(encoding="utf-8"))}
    enrichie = next(n for n, r in cat.items() if not r.get("enrichissement_en_attente"))
    for quoi, faux in (("démarche enrichie dans le fichier", {**cn, f"DN-{enrichie}": next(iter(cn.values()))}),
                       ("source inconnue", {i: {c: dict(v, source="inconnue") for c, v in e.items()} for i, e in cn.items()})):
        m = Path(tmp) / "codif.json"; m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
        k("K1", quoi, ["--fichier", str(m)], bool(cn))
    i0 = next(iter(cn)); faux = copy.deepcopy(cn); faux[i0]["categorie"] = {"valeur": "agent publique", "source": "claude_code", "date": "2026-12-06"}
    m = Path(tmp) / "codif.json"; m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K1", "valeur du public hors liste", ["--fichier", str(m)])
    faux = copy.deepcopy(cn); faux[i0]["categorie"] = {"valeur": "agent_public", "source": "regle", "date": "2026-12-06", "regle": "P1"}
    m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K1", "agent_public écrit par une règle", ["--fichier", str(m)])
    rp = json.loads((D / "codification_regles_public.json").read_text(encoding="utf-8")); rp["niveau_1"][0]["categorie"] = "agent_public"
    m = Path(tmp) / "regles.json"; m.write_text(json.dumps(rp, ensure_ascii=False), encoding="utf-8")
    k("K7", "règle du fichier produisant agent_public", ["--regles", str(m)])
    faux = json.loads((D / "index.json").read_text(encoding="utf-8")); e = next(x for x in faux if x["id"].startswith("DN-") and int(x["id"][3:]) in cat and not cat[int(x["id"][3:])].get("enrichissement_en_attente"))
    e["fd"] = ["F0"]; m = Path(tmp) / "index.json"; m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K5", "fiche service-public d'une démarche enrichie remplacée", ["--index", str(m)])
    faux = json.loads((D / "index.json").read_text(encoding="utf-8")); faux.append(dict(faux[0], id="DN-155071", n=116, t="[Qualif sept 2026] Demande d'identifiant RNF"))
    m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K8", "démarche « [Qualif sept 2026] » de 116 dossiers dans l'index", ["--index", str(m)])
    # Partie A : catalogue faussé (démarche enrichie écrasée, total qui bouge), compteur faussé, explorateur sans personne_morale.
    parts = [json.loads((R / f"app_demarches_{i}.json").read_text(encoding="utf-8")) for i in range(4)]
    def faux_catalogue(modif):
        d = Path(tmp) / "form"; d.mkdir(exist_ok=True); pp = copy.deepcopy(parts); modif(pp)
        for i, p in enumerate(pp): (d / f"app_demarches_{i}.json").write_text(json.dumps(p, ensure_ascii=False), encoding="utf-8")
        return ["--form", str(d)]
    def ecrase_enrichie(pp):
        x = next(x for p in pp for x in p if not x.get("enrichissement_en_attente"))
        x["categorie"] = "personne_morale"; x["codification"] = {"categorie": "claude_code"}
    k("K9", "démarche enrichie écrasée dans le catalogue", faux_catalogue(ecrase_enrichie))
    def niveau_en_attente(pp):
        x = next(x for p in pp for x in p if x.get("enrichissement_en_attente") and x.get("nb_dossiers"))
        x["niveau_brut_v7"] = "simple"; x["gain_admin_central_v7"] = 5.0
    k("K10", "total qui bouge : niveau et gain posés sur une démarche en attente", faux_catalogue(niveau_en_attente))
    cr = (R / "compteur-roi.html").read_text(encoding="utf-8")
    m = Path(tmp) / "compteur-roi.html"; m.write_text(re.sub(r"mix_demarches:\{simple:(\d+)", lambda g: f"mix_demarches:{{simple:{int(g.group(1)) + 53}", cr, count=1), encoding="utf-8")
    k("K10", "total qui bouge : mix du compteur différent du catalogue", ["--compteur", str(m)], "mix_demarches:{simple:" in cr)
    ex = (R / "explorer.html").read_text(encoding="utf-8")
    m = Path(tmp) / "explorer.html"; m.write_text(ex.replace('    personne_morale: {label:"Personne morale"},\n', "", 1), encoding="utf-8")
    k("K12", "personne_morale retirée des catégories de l'explorateur", ["--explorer", str(m)], 'personne_morale: {label:"Personne morale"}' in ex)
    # Démarches de test (consigne du 7 décembre 2026) : démarche enrichie marquée, index et explorateur faussés.
    def enrichie_marquee(pp):
        x = next(x for p in pp for x in p if not x.get("enrichissement_en_attente") and str(x.get("titre", "")).upper().startswith("TEST"))
        x["demarche_test"] = True; x["test_motif"] = "mot_tete"
    k("K15", "démarche enrichie marquée test (un motif qui écarte une démarche enrichie)", faux_catalogue(enrichie_marquee))
    faux = json.loads((D / "index.json").read_text(encoding="utf-8")); faux.append(dict(faux[0], id="DN-72334", n=19, t="TEST - Déclaration CENTRE des contrôles techniques"))
    m = Path(tmp) / "index.json"; m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K16", "démarche de test dans l'index", ["--index", str(m)])
    for quoi, avant, apres in (("tests affichés par défaut dans la liste", "let rows = demBase().filter(", "let rows = DEMARCHES.filter("),
                               ("tests dans la vue générale", "if(estTest(d)) return false;", ""),
                               ("total qui bouge : corpus compté sans les tests", '${fmtInt(DEMARCHES.length)}</div><div class="l">démarches démarche numérique chargées', '${fmtInt(demBase().length)}</div><div class="l">démarches démarche numérique chargées')):
        m = Path(tmp) / "explorer.html"; m.write_text(ex.replace(avant, apres, 1), encoding="utf-8")
        k("K17", quoi, ["--explorer", str(m)], avant in ex)
    # Niveau estimé et gains : un total qui bouge (gain calculé écrit dans le champ d'origine), un gain faux d'un centime dans
    # le fichier, l'explorateur qui compte ou montre les valeurs estimées sans repère.
    def gain_dans_le_total(pp):
        x = next(x for p in pp for x in p if x.get("gain_admin_central_calcule"))
        for b in ("bas", "central", "haut"): x[f"gain_admin_{b}_v7"] = x[f"gain_admin_{b}_calcule"]
    k("K20", "total qui bouge : gain administration calculé écrit dans gain_admin_*_v7", faux_catalogue(gain_dans_le_total))
    faux = copy.deepcopy(cn); i1 = next(i for i, e in faux.items() if "gain_admin_central_calcule" in e)
    faux[i1]["gain_admin_central_calcule"]["valeur"] = round(faux[i1]["gain_admin_central_calcule"]["valeur"] + 0.01, 2)
    m = Path(tmp) / "codif.json"; m.write_text(json.dumps(faux, ensure_ascii=False), encoding="utf-8")
    k("K19", "gain administration faux d'un centime dans le fichier", ["--fichier", str(m)])
    for quoi, avant, apres in (("total qui bouge : bloc D des statistiques compté avec les gains calculés", "const dnAvecGains = DEMARCHES.filter(d=>d.gain_admin_central_v7!=null);",
                                "const dnAvecGains = DEMARCHES.filter(d=>d.gain_admin_central_v7!=null || d.gain_admin_central_calcule!=null);"),
                               ("niveau estimé affiché sans repère", "badge(d.niveau_estime, true)", "badge(d.niveau_estime, false)"),
                               ("gain de dématérialisation estimé dans la colonne « Gain usagers »", "fmtInt(d.gain_usagers_realise_30)+' €' : '—'",
                                "fmtInt(d.gain_usagers_realise_30)+' €' : (d.gain_demat_bas_estime!=null ? fmtInt(d.gain_demat_bas_estime)+' €' : '—')")):
        m = Path(tmp) / "explorer.html"; m.write_text(ex.replace(avant, apres, 1), encoding="utf-8")
        k("K21", quoi, ["--explorer", str(m)], avant in ex)
# Classement CERFA (consigne « cerfa doublés », phase 2, 8 décembre 2026) : un formulaire retiré pour « en_ligne » sans lien
# d'équivalent, puis sans motif ; CE1 de classement_cerfa.py doit voir chacun.
STAT = json.loads((R / "donnees" / "gains" / "classement_cerfa_statuts.json").read_text(encoding="utf-8"))
def en_ligne(s): return next(v for v in s["statuts"].values() if v.get("statut") == "retire" and v.get("categorie") == "en_ligne")
MUT_CE = [("CE1", "retrait « en_ligne » sans lien d'équivalent", lambda s: en_ligne(s).pop("equivalent")),
          ("CE1", "retrait « en_ligne » sans motif", lambda s: en_ligne(s).update(motif=""))]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, muter in MUT_CE:
        s = copy.deepcopy(STAT); muter(s); f = Path(tmp) / "statuts.json"; f.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
        out = subprocess.run([sys.executable, str(R / "scripts" / "classement_cerfa.py"), "--check", "--statuts", str(f)], cwd=R, capture_output=True, text=True).stdout
        vu = any(l.startswith("ÉCHEC") and l[8:].startswith(regle) for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
# Formulaires jumeaux (consigne « cerfa doublés », phase 2, 8 décembre 2026) : FJ6 de test_moteur.js (même calcul) doit voir
# un cerfa de la liste qui disparaît alors que son équivalent n'est pas affiché, puis un cerfa resté à part (règle coupée).
MOTEUR = Path(__file__).with_name("moteur.js").read_text(encoding="utf-8")
FJ_JS = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const pb=[];
for(const q of ['permis de visite prison','aide au logement','carte grise','complémentaire santé solidaire','casier judiciaire','dpae']){M.TRACE_FORMULAIRES=[];const avec=M.search(ix,q,{k:8}),tr=M.TRACE_FORMULAIRES;M.TRACE_FORMULAIRES=null;
 for(const y of avec) if(ix.formulaires.has(ix.byId.get(y.r.id))) pb.push(q+' : '+y.r.id+' à part');
 for(const t of tr){if(t.rang>=8)continue;const z=avec.find(z=>z.r.id===t.eq);if(!z||!(z.formulaires||[]).some(r=>r.id===t.cerfa))pb.push(q+' : '+t.cerfa+' disparu sans '+t.eq);}}
console.log(pb.length?pb.slice(0,2).join(' | '):'aucun');"""
MUT_FJ = [("FJ6", "cerfa retiré sans que son équivalent soit affiché", "        out[j] = [s, e];\n", "        out.splice(j, 1); j--;\n"),
          ("FJ6", "règle coupée : cerfa de la liste affiché à part", "if (api.FORMULAIRES_JUMEAUX && !sansFormulairesJumeaux", "if (false && !sansFormulairesJumeaux")]
# FJ7 (même calcul que test_moteur.js) : le titre du cerfa ne vaut plus pour l'équivalent dans les règles de titre de choisir,
# puis dans la règle « cas particulier » de sure ; « Votre démarche » ne passe plus à l'équivalent.
FJ7_JS = """const M=require(process.argv[1]),fs=require('fs'),D=process.argv[2];M.chargerSigles(JSON.parse(fs.readFileSync(D+'/sigles.json')));
const ix=M.build(JSON.parse(fs.readFileSync(D+'/index.json')));M.chargerCommunes(JSON.parse(fs.readFileSync(D+'/communes.json')));
const C=[['aide à la personne âgée','SP-R66317'],["Déclaration d'accident du travail des salariés agricoles",'SP-R17840']];
console.log(C.filter(([q,e])=>(M.choisir(ix,q,{k:20}).principal||{}).id!==e).map(([q])=>q).join(' ; ')||'aucun');"""
MUT_FJ7 = [("FJ7", "titre du cerfa ignoré par les règles de titre de choisir", "const T = (r) => { const L = api.FORMULAIRES_JUMEAUX", "const T = (r) => r; const T0 = (r) => { const L = api.FORMULAIRES_JUMEAUX"),
           ("FJ7", "titre du cerfa ignoré par la règle « cas particulier » de sure", "      .some((i) => titreOk(opt.ix.recs[i]));", "      .some((i) => titreOk(opt.ix.recs[i]) && !casParticulierTitre(r, q));")]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_FJ7:
        m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace(avant, apres, 1), encoding="utf-8")
        p = subprocess.run(["node", "-e", FJ7_JS, str(m), str(D)], capture_output=True, text=True).stdout.strip()
        vu = avant in MOTEUR and p not in ("", "aucun")
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi} : {p[:150]})")
        rates += not vu; CAS.append(None)
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_FJ:
        m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace(avant, apres, 1), encoding="utf-8")
        p = subprocess.run(["node", "-e", FJ_JS, str(m), str(D)], capture_output=True, text=True).stdout.strip()
        vu = avant in MOTEUR and p not in ("", "aucun")
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi} : {p[:150]})")
        rates += not vu; CAS.append(None)
# Référentiel des services (services_dn.py, consigne « carte des démarches par département », phase 2) : règles coupées dans une
# copie du script, recalcul sur le jeu figé du Loiret (sans slim) ; données publiées faussées. test_services.py doit voir chacun.
SVDN = Path(__file__).with_name("services_dn.py").read_text(encoding="utf-8")
MUT_SV = [("SV7", "règle NOMMES coupée (établissement nommé rangé sous le SIRET du rectorat)", 'if r["fam"] in S.NOMMES and S.grp(r["fam"]) != S.grp(fs):', "if False:"),
          ("SV2", "lieu sans département dans la clé du service", 'for r in P: SV[(r["ident"], r["d4"])].append(r)', 'for r in P: SV[(r["ident"], "")].append(r)'),
          ("SV2", "lieu tiré de service.departement", 'r["d4"] = dcp or r["dep"]', 'r["d4"] = r["departement_siret"] or dcp or r["dep"]'),
          ("SV5", "critère « premier département ≥ 80 % » retiré (la DRAC de la Culture, 11004601800013, repasse)", "PART_DOMINANTE, PART_DEPARTEMENT = 0.5, 0.8", "PART_DOMINANTE, PART_DEPARTEMENT = 0.5, 0.0"),
          ("SV6", "nom pris d'une fiche de l'Annuaire d'un autre département", 'c = [a for a in ann.siret[s] if a["dep"] == dep]', "c = list(ann.siret[s])"),
          ("SV8b", "deux signaux contre le SIRET ignorés (le SGAR reste au Conseil régional)", "        if votes >= 2:", "        if votes >= 9:"),
          ("SV11", "vocabulaire de préfecture du nom du service ignoré (légalité, citoyenneté, migrations…)", 'S.famille_nom_service(r["service_nom"])', 'S.famille(r["service_nom"])'),
          ("SV12", "codes postaux lus sur leurs trois premiers chiffres (Saint-Martin dans le 971, CEDEX de La Réunion dans le 977 et le 978)",
           "import services as S  # noqa: E402", "import services as S  # noqa: E402\nS.CP_COM.clear(); S.CEDEX_REUNION = ()"),
          ("SV15", "démarches de portée inconnue jamais admises par une correction « portee_inconnue » (ENSM hors du Jura)",
           'if not r["perim"] and r["po"] == "inc"', 'if not r["perim"] and r["po"] == "aucune"')]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_SV:
        m = Path(tmp) / "services_dn.py"; m.write_text(SVDN.replace(avant, apres, 1), encoding="utf-8")
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("test_services.py")), "--jeu", "--script", str(m)], cwd=R, capture_output=True, text=True).stdout
        vu = avant in SVDN and any(l.startswith("ÉCHEC") and l[8:].startswith(regle) for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
SVF = {f: (D / f).read_text(encoding="utf-8") for f in ("services_dn.json", "index.json", "services_corrections.json", "operateurs_nationaux.json", "ministeres.json") if (D / f).exists()}
def sv_tel(f):   # numéro construit ici, pour qu'aucun ne figure en clair dans ce script (retirer_contacts.py --check)
    x = json.loads(f["services_dn.json"]); x["services"][0][1] += " 0" + "2 38" + " 00" * 3; f["services_dn.json"] = json.dumps(x, ensure_ascii=False)
def sv_perdu(f): f["index.json"] = f["index.json"].replace(',"sv":0}', "}", 1).replace(',"sv":0,', ",", 1)
def sv_sans_corr(f): x = json.loads(f["services_corrections.json"]); x["corrections"] = []; f["services_corrections.json"] = json.dumps(x, ensure_ascii=False)
def sv_sans_ddt95(f): x = json.loads(f["services_corrections.json"]); x["corrections"] = [c for c in x["corrections"] if c["intitule"] != "DDT95"]; f["services_corrections.json"] = json.dumps(x, ensure_ascii=False)
def sv_corr_vide(f): x = json.loads(f["services_corrections.json"]); x["corrections"][0]["remarque"] = ""; f["services_corrections.json"] = json.dumps(x, ensure_ascii=False)
# SV14 (champ dl, PR F) : index faussé, une règle par cas faux
def _ix(f, g): x = json.loads(f["index.json"]); g(x); f["index.json"] = json.dumps(x, ensure_ascii=False)
def _premier_dl(x): return next(r for r in x if r.get("dl"))
def dl_egal(f): _ix(f, lambda x: _premier_dl(x).update(dl=_premier_dl(x)["dep"]))
def dl_valeur(f): _ix(f, lambda x: _premier_dl(x).update(dl="2A" if _premier_dl(x)["dl"] != "2A" else "2B"))
def dl_regional(f):   # DREETS Auvergne-Rhône-Alpes (conseiller du salarié) : dep 69, lieu dans le Cantal
    _ix(f, lambda x: next(r for r in x if r["id"] == "DN-42959").update(dl="15"))
def dl_titre(f):      # « 94-Demande de permis de stationnement » (DRIEAT, bureau à Paris)
    _ix(f, lambda x: next(r for r in x if r["id"] == "DN-66700").update(dl="75"))
def dl_ensm(f):       # ENSM de Prémanon (portée inconnue, sans dep, PR C2) : dl « 39 »
    _ix(f, lambda x: next(r for r in x if r["id"] == "DN-50316").update(dl="39"))
def dl_operateur(f):  # Health Data Hub déclaré opérateur national, son dl laissé dans l'index
    x = json.loads(f.get("operateurs_nationaux.json") or '{"plafond": 60, "operateurs": []}')
    x["operateurs"] = [o for o in x["operateurs"] if o.get("cle") != "90772288800019"] + [{"cle": "90772288800019", "nom": "Health Data Hub", "remarque": "cas faux", "decide": "cas faux"}]
    f["operateurs_nationaux.json"] = json.dumps(x, ensure_ascii=False)
    _ix(f, lambda ix: next(r for r in ix if r.get("sv") is not None and json.loads(f["services_dn.json"])["services"][r["sv"]][5] == "90772288800019").update(dl="75"))
def op_vide(f): x = json.loads(f["operateurs_nationaux.json"]); x["operateurs"] = []; f["operateurs_nationaux.json"] = json.dumps(x, ensure_ascii=False)
def op_inexistant(f): x = json.loads(f["operateurs_nationaux.json"]); x["operateurs"][0]["cle"] = "9" * 14; f["operateurs_nationaux.json"] = json.dumps(x, ensure_ascii=False)
def sv_sans_ensm(f): x = json.loads(f["services_corrections.json"]); x["corrections"] = [c for c in x["corrections"] if not c.get("portee_inconnue")]; f["services_corrections.json"] = json.dumps(x, ensure_ascii=False)
def sv_siret_vide(f): x = json.loads(f["services_corrections.json"]); x["corrections"][0]["siret"] = ""; f["services_corrections.json"] = json.dumps(x, ensure_ascii=False)
def op_sans_cnmss(f): x = json.loads(f["operateurs_nationaux.json"]); x["operateurs"] = [o for o in x["operateurs"] if o["cle"] != "18009004500014"]; f["operateurs_nationaux.json"] = json.dumps(x, ensure_ascii=False)
def min_variantes(f):   # « Ministère de l'Intérieur » (apostrophe droite) laissé dans une famille à part
    x = json.loads(f["ministeres.json"]); i = next(k for k, v in enumerate(x["familles"]) if v["code"] == "interieur")
    x["familles"].insert(i + 1, {"code": "interieur_bis", "libelle": "Intérieur", "groupe": "ministere", "libelles": ["Ministère de l'Intérieur"]})
    f["ministeres.json"] = json.dumps(x, ensure_ascii=False)
def min_double(f):      # démarche à plusieurs familles : une famille comptée deux fois
    x = json.loads(f["services_dn.json"])
    d = next(d for s in x["services"] for d in s[7] if isinstance(d[3], list)); d[3] = [d[3][0]] + d[3]
    f["services_dn.json"] = json.dumps(x, ensure_ascii=False)
MUT_SVD = [("SV9", "téléphone dans services_dn.json (aucune exception de retirer_contacts.py)", sv_tel, []),
           ("SV1", "démarche du périmètre sans sv", sv_perdu, []),
           ("SV8", "corrections éditoriales retirées (« Préfectures » des taxis rendues à la DDT)", sv_sans_corr, ["--jeu"]),
           ("SV10", "correction sans remarque", sv_corr_vide, []),
           ("SV11", "correction DDT95 retirée (louveterie rendue au Conseil départemental du Val-d'Oise)", sv_sans_ddt95, ["--jeu"]),
           ("SV13", "liste des opérateurs nationaux vide", op_vide, []),
           ("SV13", "opérateur national au SIRET inexistant", op_inexistant, []),
           ("SV14", "dl égal à dep", dl_egal, []),
           ("SV14", "dl autre que le département du lieu", dl_valeur, []),
           ("SV14", "dl sur un service régional (DREETS Auvergne-Rhône-Alpes, Cantal)", dl_regional, []),
           ("SV14", "dl sur un titre qui nomme le département de dep (« 94-Demande de permis de stationnement »)", dl_titre, []),
           ("SV14", "dl sur un opérateur national (Health Data Hub)", dl_operateur, []),
           ("SV14", "dl sur une démarche de portée inconnue (ENSM de Prémanon, sans dep)", dl_ensm, []),
           ("SV13", "opérateur arbitré retiré (Caisse nationale militaire de sécurité sociale)", op_sans_cnmss, []),
           ("SV10", "correction au SIRET vide sans « portee_inconnue »", sv_siret_vide, []),
           ("SV16", "table qui laisse deux variantes du même ministère (apostrophe droite à part)", min_variantes, []),
           ("SV16", "démarche à ministères multiples comptée deux fois dans la même famille", min_double, []),
           ("SV15", "correction de l'ENSM retirée (formation de Prémanon hors du référentiel)", sv_sans_ensm, ["--jeu"])]
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, muter, opt in MUT_SVD:
        f = dict(SVF); muter(f)
        for k, v in f.items(): (Path(tmp) / k).write_text(v, encoding="utf-8")
        out = subprocess.run([sys.executable, str(Path(__file__).with_name("test_services.py")), "--dossier", tmp, *opt], cwd=R, capture_output=True, text=True).stdout
        vu = any(l.startswith("ÉCHEC") and l[8:].startswith(regle + " ") for l in out.splitlines())
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
print(f"\nCas faux : {len(CAS) - rates} vus sur {len(CAS)}.")
sys.exit(1 if rates else 0)
