#!/usr/bin/env python3
"""Produit donnees/assistant/cerfa_registre.json : le registre des formulaires CERFA homologués (DILA, co-marquage de
service-public.gouv.fr), une entrée par VersionCerfa. PR A du chantier CERFA (16 décembre 2026) : la source est chargée,
elle n'est jointe à RIEN ; on vérifie d'abord qu'elle est fidèle (test_cerfa_registre.py). Documentation :
donnees/assistant/LISEZMOI_cerfa_registre.md.

Source : archive servicePublicCerfasOpendata_v10-latest.zip (cerfas.xml et ses schémas XSD), régénérée chaque nuit,
Licence Ouverte 2.0. L'attribution est une obligation de la licence : le fichier produit porte en en-tête
(« attribution ») la paternité, l'URL longue de téléchargement, le nom du fichier et sa date, pour tout affichage futur.

Ce que chaque entrée garde (noms de la source) : ID (numéro complet, « code*version »), code (identité stable du
formulaire), version (millésime, l'édition), racine, type, url, urlRacine, urlPage ; Titre ; NumeroEmetteur ;
DateCreation, DateEffet, DateHomologation ; Emetteur {ministere, service} ; AttributionMinisterielle (liste) ;
FondementsJuridiques (paragraphes) ; Notice [{url, code, version}] ; Annexe [{numero, url}] ; DemarcheEnLigne (url) ;
CerfaGuide (url) ; Legifrance [url]. Toute valeur passe par masquer_donnees() (ni adresse électronique ni téléphone,
règle du projet ; nombre de masquages en en-tête). Une clé absente de la source est absente de l'entrée (taux de remplissage fidèles).

Jamais de blocage (leçon de la #166) : source qui ne répond pas, archive illisible, XML qui change de forme (racine
inattendue, aucune VersionCerfa, identifiant incohérent, effectif en chute de plus de 20 %) → « ALERTE : … », le fichier
précédent est gardé, code 0. Une balise ou un attribut inconnu → ALERTE, fichier écrit (inventaire « balises » à jour).
Une balise qui décrirait les champs, rubriques ou questions du formulaire → ALERTE « nouvelle majeure ».

    python3 scripts/assistant/cerfa_registre.py                 # télécharge la dernière archive
    python3 scripts/assistant/cerfa_registre.py --zip <archive> # archive locale (tests, instantané archivé)
"""
import argparse, collections, datetime, io, json, re, sys, urllib.request, xml.etree.ElementTree as ET, zipfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
from retirer_contacts import masquer_donnees, compter  # règle du projet : ni adresse électronique ni téléphone, quel que soit le champ
SORTIE = RACINE / "donnees" / "assistant" / "cerfa_registre.json"
DOSSIER = "https://lecomarquage.service-public.gouv.fr/cerfas/1.0/complet/zip/"
FICHIER = "servicePublicCerfasOpendata_v10-latest.zip"
URL = DOSSIER + FICHIER
JEU = "https://www.data.gouv.fr/datasets/formulaires-cerfa-de-service-public-gouv-fr"
DC = "{http://purl.org/dc/elements/1.1/}"
# Inventaire de l'instantané du 16 décembre 2026 (2 h 30) : balises sous VersionCerfa et leurs attributs.
CONNUES = {"VersionCerfa": {"ID", "code", "version", "racine", "type", "url", "urlRacine", "urlPage"}, "Titre": set(), "NumeroEmetteur": set(),
           "DateCreation": set(), "DateEffet": set(), "DateHomologation": set(), "Emetteur": {"ministere", "service"},
           "AttributionMinisterielle": set(), "DemarcheEnLigne": {"url"}, "FondementsJuridiques": set(), "p": set(), "Legifrance": {"url"},
           "CerfaGuide": {"url"}, "CouvertureGeographique": set(), "Odl": set(), "Annexe": {"numero", "url", "urlRacine", "urlPage"},
           "AnnexeRefCerfa": {"url", "urlRacine"}, "Notice": {"url", "urlRacine", "urlPage", "code", "version"}}
NON_RETENUS = ["CouvertureGeographique", "Odl", "AnnexeRefCerfa", "Annexe@urlRacine", "Annexe@urlPage", "Notice@urlRacine", "Notice@urlPage"]
# Ce qui décrirait le contenu du formulaire (ses champs, rubriques, questions) : absent aujourd'hui, à ne pas manquer.
CHAMPS_FORMULAIRE = re.compile(r"champ|rubrique|question|field|saisie|input|zone|cadre|case(?![a-z])", re.I)
CHAMPS = ["ID", "code", "version", "racine", "type", "url", "urlRacine", "urlPage", "Titre", "NumeroEmetteur", "DateCreation", "DateEffet",
          "DateHomologation", "Emetteur", "AttributionMinisterielle", "FondementsJuridiques", "Notice", "Annexe", "DemarcheEnLigne", "CerfaGuide", "Legifrance"]


class Forme(Exception):
    pass


def texte(e):
    return " ".join("".join(e.itertext()).split())


def entree(v):
    a = v.attrib
    d = {k: a[k] for k in ("ID", "code", "version") if k in a}
    d["racine"] = a.get("racine") == "true"
    d.update({k: a[k] for k in ("type", "url", "urlRacine", "urlPage") if k in a})
    for t in ("Titre", "NumeroEmetteur", "DateCreation", "DateEffet", "DateHomologation"):
        e = v.find(t)
        if e is not None: d[t] = texte(e)
    e = v.find("Emetteur")
    if e is not None: d["Emetteur"] = {k: e.attrib[k] for k in ("ministere", "service") if k in e.attrib}
    l = [texte(e) for e in v.findall("AttributionMinisterielle")]
    if l: d["AttributionMinisterielle"] = l
    e = v.find("FondementsJuridiques")
    if e is not None: d["FondementsJuridiques"] = [texte(p) for p in e.findall("p")] or ([texte(e)] if texte(e) else [])
    l = [{k: n.attrib[k] for k in ("url", "code", "version") if k in n.attrib} for n in v.findall("Notice")]
    if l: d["Notice"] = l
    l = [{k: n.attrib[k] for k in ("numero", "url") if k in n.attrib} for n in v.findall("Annexe")]
    if l: d["Annexe"] = l
    for t in ("DemarcheEnLigne", "CerfaGuide"):
        e = v.find(t)
        if e is not None: d[t] = e.attrib.get("url")
    l = [n.attrib.get("url") for n in v.findall("Legifrance")]
    if l: d["Legifrance"] = l
    return d


def instantane():
    """Nom daté de l'instantané servi sous « latest » (le plus récent de la liste du dossier), ou None."""
    try:
        h = urllib.request.urlopen(urllib.request.Request(DOSSIER, headers={"User-Agent": "FORM2026"}), timeout=60).read().decode("utf-8", "replace")
        l = sorted(set(re.findall(r'href="(servicePublicCerfasOpendata_v10\.\d{8}-\d{6}\.zip)"', h)))
        return l[-1] if l else None
    except Exception:
        return None


def lire(octets):
    z = zipfile.ZipFile(io.BytesIO(octets))
    noms = z.namelist()
    if "cerfas.xml" not in noms: raise Forme(f"cerfas.xml absent de l'archive ({', '.join(noms[:5])})")
    racine = ET.fromstring(z.read("cerfas.xml"))
    xsd = z.read("Schemas/1.0/Cerfas.xsd").decode("utf-8") if "Schemas/1.0/Cerfas.xsd" in noms else ""
    if racine.tag != "Cerfas": raise Forme(f"élément racine « {racine.tag} », attendu « Cerfas »")
    V = racine.findall("VersionCerfa")
    if not V: raise Forme("aucune VersionCerfa")
    mal = [v.get("ID") for v in V if not (v.get("ID") and v.get("code") and v.get("version") and v.get("ID") == f"{v.get('code')}*{v.get('version')}")]
    if mal: raise Forme(f"{len(mal)} VersionCerfa sans ID « code*version » cohérent ({', '.join(map(str, mal[:3]))})")
    balises, attributs = collections.Counter(), collections.Counter()
    for v in V:
        for e in v.iter():
            balises[e.tag] += 1
            for k in e.attrib: attributs[f"{e.tag}@{k}"] += 1
    meta = {k: (racine.find(DC + k).text if racine.find(DC + k) is not None else None) for k in ("creator", "publisher", "date", "rights")}
    return V, balises, attributs, sorted(set(re.findall(r'<xs:element name="(\w+)"', xsd))), sorted(set(re.findall(r'<xs:attribute name="(\w+)"', xsd))), meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip"); ap.add_argument("--url", default=URL); ap.add_argument("--sortie", default=str(SORTIE))
    a = ap.parse_args()
    sortie = Path(a.sortie)
    prec = json.loads(sortie.read_text(encoding="utf-8")) if sortie.exists() else None
    garde = f"fichier précédent gardé ({prec['attribution']['date_fichier']})" if prec else "aucun fichier précédent"
    try:
        octets = Path(a.zip).read_bytes() if a.zip else urllib.request.urlopen(urllib.request.Request(a.url, headers={"User-Agent": "FORM2026"}), timeout=120).read()
    except Exception as e:
        print(f"ALERTE : registre CERFA injoignable ({a.zip or a.url}) : {str(e)[:200]} ; {garde}"); return 0
    try:
        V, balises, attributs, xsd_el, xsd_at, meta = lire(octets)
    except Exception as e:   # toute forme inattendue (Forme, XML invalide, archive illisible…) : alerte, jamais d'arrêt
        print(f"ALERTE : le registre CERFA a changé de forme : {str(e)[:300]} ; {garde}"); return 0
    if prec and len(V) < 0.8 * len(prec["versions"]):
        print(f"ALERTE : le registre CERFA passe de {len(prec['versions'])} à {len(V)} VersionCerfa (chute de plus de 20 %) ; {garde}"); return 0
    inconnues = sorted(t for t in balises if t not in CONNUES) + sorted(k for k in attributs if k.split("@")[0] in CONNUES and k.split("@")[1] not in CONNUES[k.split("@")[0]])
    formulaire = sorted({x for x in list(balises) + [k.split("@")[1] for k in attributs] + xsd_el + xsd_at if CHAMPS_FORMULAIRE.search(x)})
    if inconnues: print(f"ALERTE : balise(s) ou attribut(s) inconnu(s) dans le registre CERFA : {', '.join(inconnues)} ; non retenus, à examiner")
    if formulaire: print(f"ALERTE : NOUVELLE MAJEURE, le registre CERFA décrit peut-être les champs des formulaires : {', '.join(formulaire)} ; à examiner avant tout usage")
    brutes = [entree(v) for v in V]
    versions = [masquer_donnees(v) for v in brutes]
    masques = sum(compter(json.dumps(b, ensure_ascii=False)) for b, v in zip(brutes, versions) if b != v)
    nom = (Path(a.zip).name if re.fullmatch(r"servicePublicCerfasOpendata_v10\.\d{8}-\d{6}\.zip", Path(a.zip).name) else None) if a.zip else instantane()
    d = {"source": "Formulaires CERFA de service-public.gouv.fr (DILA), registre du co-marquage : cerfas.xml",
         "attribution": {"paternite": "Service-Public.fr/DILA", "url_telechargement": a.url if not a.zip else URL, "fichier": FICHIER, "instantane": nom,
                         "date_fichier": meta["date"]},
         "licence": {"nom": "Licence Ouverte v2.0 (Etalab)", "url": "https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf",
                     "producteur": "Premier ministre / Direction de l'information légale et administrative (DILA)", "jeu_de_donnees": JEU,
                     "dc_rights": meta["rights"], "obligations": "mentionner la paternité (Service-Public.fr/DILA), l'URL longue de téléchargement, le nom du fichier "
                     "téléchargé et sa date ; suivre les demandes de mise à jour publiées par la DILA dans le forum du jeu de données sur data.gouv.fr"},
         "date_extraction": datetime.date.today().isoformat(),
         "contacts_masques": {"valeurs": masques, "regle": "adresses électroniques et téléphones remplacés par masquer_donnees() (scripts/retirer_contacts.py)"},
         "champs": CHAMPS, "non_retenus": {k: (attributs[k] if "@" in k else balises[k]) for k in NON_RETENUS},
         "balises": dict(sorted(balises.items())), "attributs": dict(sorted(attributs.items())), "schema": {"elements": xsd_el, "attributs": xsd_at},
         "versions": versions}
    # En-tête lisible, puis une VersionCerfa par ligne (diff d'un relevé à l'autre lisible ligne à ligne).
    tete = json.dumps({k: x for k, x in d.items() if k != "versions"}, ensure_ascii=False, indent=1)[:-2]
    corps = ",\n".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) for v in versions)
    sortie.write_text(tete + ',\n "versions": [\n' + corps + "\n ]\n}\n", encoding="utf-8")
    codes = len({v["code"] for v in versions})
    print(f"écrit : {sortie.name} ({len(versions)} VersionCerfa, {codes} codes, fichier du {meta['date']}, {sortie.stat().st_size // 1024} Ko)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
