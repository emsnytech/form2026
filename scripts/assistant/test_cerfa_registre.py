#!/usr/bin/env python3
"""Contrôle du registre CERFA chargé (donnees/assistant/cerfa_registre.json, écrit par cerfa_registre.py). PR A du chantier
CERFA (16 décembre 2026) : on vérifie que la source est fidèle avant de s'en servir. Chaque contrôle a son cas faux.

Les effectifs et taux sont ceux de l'instantané du 16 décembre 2026 à 2 h 30 ; ils bougeront : tolérance (5 % relatifs, au
moins 5 unités, sur les effectifs ; 3 points sur les taux). Deux règles sont structurelles, à l'égalité stricte :
une racine par code (la version la plus haute) et l'absence de toute balise décrivant les champs du formulaire.

R1  effectifs : 2 055 VersionCerfa, 2 035 codes distincts, 19 codes à plusieurs versions ; code et millésime séparés
    (ID = code*version) ; attribution complète en en-tête (paternité, URL longue, fichier, date).
R2  une seule racine="true" par code, la version la plus haute (structurel).
R3  taux de remplissage des champs retenus.
R4  valeurs de type : static, dynamic, specimen, absent.
R5  inventaire FIGÉ (structurel) : la liste exacte, par leurs noms, des 18 balises XML, des 18 éléments XSD et des attributs
    (XML et XSD) de l'instantané du 16 décembre 2026. Toute balise, tout élément ou attribut nouveau, quel que soit son nom,
    fait échouer le test : c'est le filet. Le motif des noms (champ, rubrique, question…) qualifie le diagnostic « NOUVELLE
    MAJEURE ». Mettre à jour l'inventaire est une décision, pas une correction de test.
R6  la collecte ne bloque jamais : archive illisible, XML d'une autre forme, source injoignable → ALERTE, code 0, fichier
    précédent gardé ; balise de champ ajoutée → ALERTE « nouvelle majeure », fichier écrit.
"""
import copy, io, json, re, subprocess, sys, tempfile, zipfile
from collections import Counter, defaultdict
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
FICHIER = RACINE / "donnees" / "assistant" / "cerfa_registre.json"
sys.path.insert(0, str(ICI))
from cerfa_registre import CHAMPS_FORMULAIRE  # noqa: E402

echecs, faux_vus, faux_total = [], 0, 0
ATTENDU = {"versions": 2055, "codes": 2035, "multi": 19}
TAUX = {"Titre": 100, "AttributionMinisterielle": 99, "DateHomologation": 99, "DateCreation": 99, "DateEffet": 96, "Emetteur": 96, "type": 87,
        "FondementsJuridiques": 50, "Notice": 31, "Annexe": 5, "Legifrance": 4, "DemarcheEnLigne": 2}
TYPES = {"static": 1256, "dynamic": 511, "specimen": 13, None: 275}


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""))
    if not ok: echecs.append(nom)


def faux(nom, refuse):
    global faux_vus, faux_total
    faux_total += 1; faux_vus += bool(refuse)
    verifie(f"  cas faux : {nom}", bool(refuse))


def proche(vu, att):
    return abs(vu - att) <= max(5, 0.05 * att)


# ---------- contrôles (une fonction par règle, rejouée sur des copies faussées)
def r1(d):
    V = d["versions"]; codes = Counter(v["code"] for v in V)
    at = d.get("attribution", {})
    return (proche(len(V), ATTENDU["versions"]) and proche(len(codes), ATTENDU["codes"]) and proche(sum(n > 1 for n in codes.values()), ATTENDU["multi"])
            and all(v["ID"] == f"{v['code']}*{v['version']}" and re.fullmatch(r"\d{5}", v["code"]) and re.fullmatch(r"\d{2}", v["version"]) for v in V)
            and at.get("paternite") == "Service-Public.fr/DILA" and str(at.get("url_telechargement", "")).startswith("https://lecomarquage.service-public.gouv.fr/")
            and at.get("fichier", "").endswith(".zip") and re.match(r"\d{4}-\d{2}-\d{2}T", at.get("date_fichier") or ""))


def r2(d):
    g = defaultdict(list)
    for v in d["versions"]: g[v["code"]].append(v)
    return all(sum(v["racine"] for v in l) == 1 and max(l, key=lambda v: int(v["version"]))["racine"] for l in g.values())


def taux(d):
    V = d["versions"]
    return {k: 100 * sum(k in v for v in V) / len(V) for k in TAUX}


def r3(d):
    t = taux(d); return all(abs(t[k] - TAUX[k]) <= 3 for k in TAUX)


def types(d):
    return Counter(v.get("type") for v in d["versions"])


def r4(d):
    c = types(d); return set(c) <= set(TYPES) and all(proche(c.get(k, 0), n) for k, n in TYPES.items())


# Inventaire FIGÉ de l'instantané du 16 décembre 2026 (2 h 30), par les noms. C'est le filet : toute balise, tout élément ou
# tout attribut nouveau, quel que soit son nom, fait échouer R5. Le motif CHAMPS_FORMULAIRE n'est que le diagnostic (alerte
# « NOUVELLE MAJEURE » quand le nom est parlant). Mettre à jour ces listes est une DÉCISION, pas une correction de test :
# on regarde d'abord pourquoi elles ont changé (LISEZMOI_cerfa_registre.md).
BALISES_XML = ["Annexe", "AnnexeRefCerfa", "AttributionMinisterielle", "CerfaGuide", "CouvertureGeographique", "DateCreation", "DateEffet",
               "DateHomologation", "DemarcheEnLigne", "Emetteur", "FondementsJuridiques", "Legifrance", "Notice", "NumeroEmetteur", "Odl", "Titre",
               "VersionCerfa", "p"]
ELEMENTS_XSD = ["Annexe", "AnnexeRefCerfa", "AttributionMinisterielle", "CerfaGuide", "Cerfas", "CouvertureGeographique", "DateCreation", "DateEffet",
                "DateHomologation", "DemarcheEnLigne", "Emetteur", "FondementsJuridiques", "Legifrance", "Notice", "NumeroEmetteur", "Odl", "Titre",
                "VersionCerfa"]
ATTRIBUTS_XML = ["Annexe@numero", "Annexe@url", "Annexe@urlPage", "Annexe@urlRacine", "AnnexeRefCerfa@url", "AnnexeRefCerfa@urlRacine", "CerfaGuide@url",
                 "DemarcheEnLigne@url", "Emetteur@ministere", "Emetteur@service", "Legifrance@url", "Notice@code", "Notice@url", "Notice@urlPage",
                 "Notice@urlRacine", "Notice@version", "VersionCerfa@ID", "VersionCerfa@code", "VersionCerfa@racine", "VersionCerfa@type",
                 "VersionCerfa@url", "VersionCerfa@urlPage", "VersionCerfa@urlRacine", "VersionCerfa@version"]
ATTRIBUTS_XSD = ["ID", "code", "ministere", "numero", "racine", "service", "type", "url", "version"]


def ecarts_inventaire(d):
    """Écarts à l'inventaire figé : {liste: (ajoutés, retirés)}, vide si identique."""
    vu = {"balises XML": sorted(d["balises"]), "éléments XSD": sorted(d["schema"]["elements"]),
          "attributs XML": sorted(d["attributs"]), "attributs XSD": sorted(d["schema"]["attributs"])}
    fige = {"balises XML": BALISES_XML, "éléments XSD": ELEMENTS_XSD, "attributs XML": ATTRIBUTS_XML, "attributs XSD": ATTRIBUTS_XSD}
    return {k: (sorted(set(vu[k]) - set(fige[k])), sorted(set(fige[k]) - set(vu[k]))) for k in fige if vu[k] != sorted(fige[k])}


def de_formulaire(d):
    noms = list(d["balises"]) + [k.split("@")[1] for k in d["attributs"]] + d["schema"]["elements"] + d["schema"]["attributs"]
    return sorted({x for x in noms if CHAMPS_FORMULAIRE.search(x)})


def r5(d):
    return not ecarts_inventaire(d) and not de_formulaire(d)


def diagnostic_r5(d):
    e = ecarts_inventaire(d); f = de_formulaire(d)
    return ("NOUVELLE MAJEURE, noms qui évoquent les champs du formulaire : " + ", ".join(f) + " ; " if f else "") + \
        " ; ".join(f"{k} : ajout {a or '—'}, retrait {r or '—'}" for k, (a, r) in e.items()) + (" (décision à prendre : voir LISEZMOI_cerfa_registre.md)" if e else "")


def main():
    d = json.loads(FICHIER.read_text(encoding="utf-8"))
    V = d["versions"]; codes = Counter(v["code"] for v in V)
    verifie(f"R1 effectifs : {len(V)} VersionCerfa (2 055), {len(codes)} codes (2 035), {sum(n > 1 for n in codes.values())} codes à plusieurs versions (19) ; "
            "ID = code*version, code et millésime séparés ; attribution en en-tête (paternité, URL longue, fichier, date)", r1(d))
    m = copy.deepcopy(d); m["versions"] = m["versions"][: len(V) // 2]; faux("la moitié des versions perdue", not r1(m))
    m = copy.deepcopy(d); m["versions"][0]["version"] = "99"; faux("ID qui ne recompose pas code*version", not r1(m))
    m = copy.deepcopy(d); m["attribution"]["date_fichier"] = None; faux("date du fichier absente de l'attribution", not r1(m))
    m = copy.deepcopy(d); del m["attribution"]["paternite"]; faux("paternité absente de l'attribution", not r1(m))

    verifie(f"R2 une seule racine par code ({sum(v['racine'] for v in V)} racines), la version la plus haute pour chacun des codes à plusieurs versions", r2(d))
    multi = next(c for c, n in codes.items() if n > 1)
    m = copy.deepcopy(d)
    for v in m["versions"]:
        if v["code"] == multi: v["racine"] = True
    faux(f"deux racines pour le code {multi}", not r2(m))
    m = copy.deepcopy(d)
    for v in m["versions"]:
        if v["code"] == multi: v["racine"] = not v["racine"]
    faux(f"racine sur la version la plus basse du code {multi}", not r2(m))

    t = taux(d)
    verifie("R3 taux de remplissage (±3 points) : " + ", ".join(f"{k} {t[k]:.1f} % ({TAUX[k]})" for k in TAUX), r3(d))
    m = copy.deepcopy(d)
    for v in m["versions"][::10]: v.pop("Titre", None)
    faux("Titre absent d'une version sur dix", not r3(m))
    m = copy.deepcopy(d)
    for v in m["versions"]: v.pop("Legifrance", None)
    faux("Legifrance disparu", not r3(m))

    c = types(d)
    verifie("R4 type : " + ", ".join(f"{k or 'absent'} {c.get(k, 0)} ({n})" for k, n in TYPES.items()), r4(d))
    m = copy.deepcopy(d)
    for v in m["versions"][:200]: v.pop("type", None)
    faux("200 types perdus", not r4(m))
    m = copy.deepcopy(d); m["versions"][0]["type"] = "interactif"; faux("valeur de type inconnue", not r4(m))

    verifie(f"R5 inventaire figé au 16 décembre 2026, par les noms : balises XML {', '.join(BALISES_XML)} ; éléments XSD {', '.join(ELEMENTS_XSD)} ; "
            f"et les {len(ATTRIBUTS_XML)} attributs XML et {len(ATTRIBUTS_XSD)} attributs XSD listés dans le test. Rien de plus, rien de moins ; "
            "et aucun nom qui évoque les champs, rubriques ou questions du formulaire", r5(d), diagnostic_r5(d))
    for nom, f in {"balise <Libelle> ajoutée (nom muet : passait avant l'inventaire figé)": lambda m: m["balises"].update({"Libelle": 40}),
                   "élément <Intitule> déclaré dans le XSD (nom muet)": lambda m: m["schema"]["elements"].append("Intitule"),
                   "attribut Annexe@bloc (nom muet)": lambda m: m["attributs"].update({"Annexe@bloc": 3}),
                   "balise Odl disparue": lambda m: m["balises"].pop("Odl"),
                   "balise <Champ> dans le XML": lambda m: m["balises"].update({"Champ": 12}),
                   "élément <Rubrique> déclaré dans le XSD": lambda m: m["schema"]["elements"].append("Rubrique"),
                   "balise <FormField> (anglais)": lambda m: m["balises"].update({"FormField": 1})}.items():
        m = copy.deepcopy(d); f(m); faux(nom, not r5(m))
    m = copy.deepcopy(d); m["balises"]["Libelle"] = 1; m["balises"]["Champ"] = 1; dg = diagnostic_r5(m)
    faux("diagnostic : <Champ> qualifié de NOUVELLE MAJEURE, <Libelle> nommé comme ajout", "NOUVELLE MAJEURE" in dg and "Champ" in dg.split(";")[0] and "Libelle" in dg)

    r6()
    print(f"\nCas faux : {faux_vus} vus sur {faux_total}.")
    print("Registre CERFA : tous les tests passent." if not echecs else f"\n{len(echecs)} échec(s).")
    return 1 if echecs else 0


def archive(xml, chemin):
    with zipfile.ZipFile(chemin, "w") as z:
        z.writestr("cerfas.xml", xml)
        z.writestr("Schemas/1.0/Cerfas.xsd", '<xs:element name="Cerfas"/><xs:element name="VersionCerfa"/><xs:element name="Titre"/>')


def r6():
    V1 = '<VersionCerfa ID="12345*02" code="12345" version="02" racine="true" type="static" url="https://exemple.invalid/f"><Titre>Formulaire</Titre></VersionCerfa>'
    xml = lambda corps: f'<Cerfas xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:date>2026-12-16T02:30:53Z</dc:date>{corps}</Cerfas>'
    with tempfile.TemporaryDirectory() as t:
        T = Path(t); sortie = T / "registre.json"
        lance = lambda z, *x: subprocess.run([sys.executable, str(ICI / "cerfa_registre.py"), "--zip", str(z), "--sortie", str(sortie), *x], capture_output=True, text=True)
        archive(xml(V1), T / "bon.zip"); r = lance(T / "bon.zip")
        ok = r.returncode == 0 and sortie.exists() and len(json.loads(sortie.read_text())["versions"]) == 1 and "ALERTE" not in r.stdout
        verifie("R6 archive saine : fichier écrit, une VersionCerfa, aucune alerte", ok, r.stdout + r.stderr[-300:])
        avant = sortie.read_text()
        cas = {"archive illisible": b"pas une archive", "XML d'une autre forme (racine Formulaires)": "<Formulaires/>",
               "XML coupé": xml(V1)[:-20], "ID incohérent": xml(V1.replace('ID="12345*02"', 'ID="12345*03"'))}
        for nom, contenu in cas.items():
            z = T / "x.zip"
            if isinstance(contenu, bytes): z.write_bytes(contenu)
            else: archive(contenu, z)
            r = lance(z)
            verifie(f"R6 {nom} : ALERTE, code 0, fichier précédent gardé", r.returncode == 0 and "ALERTE" in r.stdout and sortie.read_text() == avant, r.stdout + r.stderr[-300:])
        r = subprocess.run([sys.executable, str(ICI / "cerfa_registre.py"), "--url", "http://127.0.0.1:9/absent.zip", "--sortie", str(sortie)], capture_output=True, text=True)
        verifie("R6 source injoignable : ALERTE, code 0, fichier précédent gardé", r.returncode == 0 and "ALERTE" in r.stdout and sortie.read_text() == avant, r.stdout + r.stderr[-300:])
        archive(xml(V1.replace("</Titre>", "</Titre><Champ nom='nom'/>")), T / "champ.zip"); r = lance(T / "champ.zip")
        verifie("R6 balise <Champ> apparue : ALERTE « NOUVELLE MAJEURE », code 0, fichier écrit et R5 la refuse",
                r.returncode == 0 and "NOUVELLE MAJEURE" in r.stdout and not r5(json.loads(sortie.read_text())), r.stdout + r.stderr[-300:])
        # cas faux de R6 : une copie du script où la forme inattendue arrête la chaîne (code 1, comme avant la #166) est refusée
        src = (ICI / "cerfa_registre.py").read_text(encoding="utf-8")
        cle = 'a changé de forme : {str(e)[:300]} ; {garde}"); return 0'
        (T / "bloquant.py").write_text(src.replace(cle, cle[:-1] + "1"), encoding="utf-8")
        archive("<Formulaires/>", T / "x.zip")
        r = subprocess.run([sys.executable, str(T / "bloquant.py"), "--zip", str(T / "x.zip"), "--sortie", str(sortie)], capture_output=True, text=True,
                           env={"PYTHONPATH": str(RACINE / "scripts"), "PATH": "/usr/bin:/bin"})
        faux("collecte qui s'arrête (code 1) sur une forme inattendue", cle in src and not (r.returncode == 0 and "ALERTE" in r.stdout))


if __name__ == "__main__":
    sys.exit(main())
