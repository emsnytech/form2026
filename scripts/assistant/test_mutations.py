#!/usr/bin/env python3
"""Cas faux : chaque règle de test_donnees.py et des contrôles de propriété de test_selections.py doit les voir.

    python3 scripts/assistant/test_mutations.py

Pour chaque règle, une copie des données du dépôt est faussée exprès (entrée dupliquée, titre vidé, démarche close
réintroduite, fiche proposée deux fois…) dans un dossier temporaire, puis le test est relancé dessus. La règle doit répondre
ÉCHEC (ALERTE pour une baisse expliquée par des variantes sorties). Une règle qui ne voit pas son cas faux fait échouer ce
script : elle ne protège plus rien. À compléter à chaque règle ajoutée (consigne du 1er décembre 2026, « jeux de test fiables »).
"""
import copy, json, subprocess, sys, tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[2]; D = R / "donnees" / "assistant"
BASE = {f: json.loads((D / f).read_text(encoding="utf-8")) for f in ("index.json", "plus_demandees.json", "a_la_une.json", "actualite_nationales.json", "retours_spp.json", "retours_spp_revue.json", "reformulations.json")}
TEMOINS = {c["id"] for c in json.loads((D / "cas_temoins.json").read_text(encoding="utf-8"))["cas"]}
ix = lambda d: d["index.json"]


def baisse(d):   # 6 % d'entrées en moins, cas témoins gardés
    d["index.json"] = ix(d)[:int(len(ix(d)) * 0.94)] + [r for r in ix(d)[int(len(ix(d)) * 0.94):] if r["id"] in TEMOINS]


def hausse(pct):   # pct % d'entrées en plus (copies renumérotées)
    return lambda d: ix(d).extend({**r, "id": f"DN-{9000000 + i}"} for i, r in enumerate([r for r in ix(d) if r["k"] == "dn"][:int(len(ix(d)) * pct / 100)]))


def epure(d, champ, ids):  # retire des variantes d'une ligne et divise ses dossiers par 3
    r = d["a_la_une.json"]["retenues"][champ]; r["ids"] = r["ids"][:ids] if ids else r["ids"]; r["dossiers"] //= 3


def reform(d):
    return d["reformulations.json"]["entrees"]


def premier_extrait(d):
    c = next(v for v in d["retours_spp.json"]["cibles"].values() if v["extraits"]); return c, c["extraits"][0]


def b_avec_trois_a(d):   # un B choisi alors que la cible a trois A : le premier extrait remplacé par un B revu du même réservoir
    V = d["retours_spp_revue.json"]["verdicts"]
    for c in d["retours_spp.json"]["cibles"].values():
        res = c["reservoir"]; b = [x for x in res if V.get(x, {}).get("v") == "B"]
        if sum(V.get(x, {}).get("v") == "A" for x in res) >= 3 and b: c["extraits"][0]["empreinte"] = b[0]; return
    raise SystemExit("aucune cible avec trois A et un B : cas faux R12 impossible")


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
    # Reformulations d'usager : entrée inconnue, mots génériques seuls, onze phrases, titre ou description changés depuis.
    ("F1", "ÉCHEC", "test_donnees.py", lambda d: reform(d).update({"DN-9999999": {"sig": "x", "p": ["une phrase quelconque"]}})),
    ("F2", "ÉCHEC", "test_donnees.py", lambda d: next(iter(reform(d).values()))["p"].append("demande aide")),
    ("F2", "ÉCHEC", "test_donnees.py", lambda d: next(iter(reform(d).values())).update(p=[f"phrase numéro {c} pour tester" for c in "abcdefghijk"])),
    ("F3", "ALERTE", "test_donnees.py", lambda d: next(iter(reform(d).values())).update(sig="000000000000")),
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
    ("R10", "ÉCHEC", "test_donnees.py", lambda d: d["retours_spp_revue.json"]["verdicts"][premier_extrait(d)[1]["empreinte"]].update(texte=premier_extrait(d)[1]["texte"])),
    ("P1", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["suivantes"].append(copy.deepcopy(d["a_la_une.json"]["retenues"][1]))),
    ("P1", "ÉCHEC", "test_selections.py", lambda d: d["plus_demandees.json"]["candidates_nationales"][9].update(fiche_proposee=d["plus_demandees.json"]["candidates_nationales"][4]["fiche_proposee"])),
    ("P2", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["retenues"][2]["ids"].append("DN-138339")),
    ("P3", "ÉCHEC", "test_selections.py", lambda d: epure(d, 4, 0)),
    ("P3", "ALERTE", "test_selections.py", lambda d: epure(d, 1, 3)),
    ("P4", "ÉCHEC", "test_selections.py", lambda d: d["a_la_une.json"]["editeur"]["epingle"].append("demarche inexistante")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: next(iter(d["plus_demandees.json"]["editeur"]["fiche_imposee"].values())).update(fiche="SP-R0")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: next(iter(d["plus_demandees.json"]["editeur"]["fiche_imposee"].values())).update(raison="")),
    ("P5", "ÉCHEC", "test_selections.py", lambda d: [v.update(fiche="SP-R46083") for v in d["plus_demandees.json"]["editeur"]["fiche_imposee"].values()]),
]

rates = 0
with tempfile.TemporaryDirectory() as tmp:
    for n, (regle, niveau, script, muter) in enumerate(CAS):
        d = Path(tmp) / str(n); d.mkdir(); data = copy.deepcopy(BASE); muter(data)
        for f, v in data.items(): (d / f).write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
        opt = ["--index", str(d / "index.json"), "--retours", str(d / "retours_spp.json"), "--revue", str(d / "retours_spp_revue.json"), "--reformulations", str(d / "reformulations.json")] if script == "test_donnees.py" else ["--donnees", str(d)]
        out = subprocess.run([sys.executable, str(Path(__file__).with_name(script)), *opt, "--avant", str(D)], cwd=R, capture_output=True, text=True).stdout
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
# Moteur : poids des reformulations porté à celui du titre (RW1), mot répété compté à chaque phrase (RW2).
MOTEUR = Path(__file__).with_name("moteur.js").read_text(encoding="utf-8")
MUT_RF = [("RW1", "poids des reformulations porté à 3", "const POIDS_REFORMULATION = 0.8;", "const POIDS_REFORMULATION = 3;"),
          ("RW2", "mots comptés à chaque phrase", "for (const t of toks(ph)) u.add(t);", "for (const t of toks(ph)) tf.set(t, (tf.get(t) || 0) + POIDS_REFORMULATION);")]
RF_JS = """const M=require(process.argv[1]);const P=M.POIDS_REFORMULATION;M.chargerReformulations({entrees:{'SP-X1':{p:Array(10).fill('zorglub quintessence')}}});
const ix=M.build([{id:'SP-X1',k:'sp',t:'Titre sans rapport',d:'',ty:'Téléservice'}]);const tf=(ix.inv.get('zorglub')||[])[1];
console.log(JSON.stringify({RW1:P>0&&P<1,RW2:Math.abs((tf||0)-P)<1e-9}));"""
with tempfile.TemporaryDirectory() as tmp:
    for regle, quoi, avant, apres in MUT_RF:
        m = Path(tmp) / "moteur.js"; m.write_text(MOTEUR.replace(avant, apres, 1), encoding="utf-8")
        r = json.loads(subprocess.run(["node", "-e", RF_JS, str(m)], capture_output=True, text=True).stdout or "{}")
        vu = avant in MOTEUR and r.get(regle) is False
        print(("OK      " if vu else "RATÉ    ") + f"{regle} voit son cas faux ({quoi})")
        rates += not vu; CAS.append(None)
print(f"\nCas faux : {len(CAS) - rates} vus sur {len(CAS)}.")
sys.exit(1 if rates else 0)
