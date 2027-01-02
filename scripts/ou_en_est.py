#!/usr/bin/env python3
"""Relève l'état des voies de « Où en est une démarche ? » dans donnees/ou_en_est.json, sans jamais recalculer un niveau.

Table éditoriale : vingt démarches vécues, 48 voies, validées par Philippe le 30 décembre 2026 et le 2 janvier 2027. Les niveaux, constats, champs en
cause, territoires et empreintes lues s'écrivent à la main, après lecture du formulaire. Ce script n'écrit que deux blocs :
- « releve » : titre, organisme, état, nombre de dossiers et empreinte du jour (Démarche Numérique) ; version en vigueur (CERFA) ;
- « affichage » : le niveau lu. Si une démarche en ligne a changé depuis sa lecture : « Non évalué », mention « formulaire modifié,
  à relire ». Un PDF ou un papier reste « Peu ou pas » d'office : mention « nouvelle version, constat à relire ». Une démarche qui n'est plus publiée reste dans la table, marquée « Close », jamais ouverte.

Empreinte d'une démarche : type, libellé et caractère obligatoire de chaque champ, dans l'ordre, blocs répétables compris, sans
les titres ni les explications (champs_export.jsonl). Empreinte d'un CERFA : sa version. Un changement donne une ALERTE, reprise
par maj.py dans le rapport, jamais un blocage. Un registre CERFA plus ancien que le dernier relevé est ignoré.
Après relecture d'un formulaire : corriger à la main niveau, constat, champs et date de lecture, recopier dans « empreinte_lue »
l'empreinte du relevé, puis relancer le script.

    python3 scripts/ou_en_est.py --carto <cartographie> [--slim <slim>] [--registre <archive DILA>.zip]
    python3 scripts/ou_en_est.py --check    # n'écrit rien : règles de la table, sortie 1 si l'une d'elles est enfreinte
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "scripts"), str(RACINE / "scripts/assistant")]
TABLE, REGISTRE, INDEX = RACINE / "donnees/ou_en_est.json", RACINE / "donnees/assistant/cerfa_registre.json", RACINE / "donnees/assistant/index.json"
NIVEAUX = ("Tout ce qui est récupérable l'est", "En partie", "Peu ou pas", "Non évalué")
NATURES, TYPES = ("Demande", "Droit", "Devoir"), ("Démarche Numérique", "Service en ligne", "PDF ou papier", "Guichet ou courrier")
UNITES = ("dossiers", "téléchargements", "demandes par an", None)
MODIFIE, VERSION = "formulaire modifié, à relire", "nouvelle version, constat à relire"
DATE = re.compile(r"20\d\d-\d\d-\d\d")
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.\w+|(?<![\d-])(?:\+33[ .\u00a0]?|0)[1-9](?:[ .\u00a0-]?\d{2}){4}(?!\d)")


def empreinte(champs):
    """champs : [[type, libellé, obligatoire], …] de champs_export.jsonl."""
    utiles = [[t, " ".join(l.split()), int(bool(o))] for t, l, o in champs if t not in ("HeaderSection", "Explication")]
    return hashlib.sha256(json.dumps(utiles, ensure_ascii=False).encode()).hexdigest()[:16]


def voies(T): return [v for d in T["demarches"] for v in d["voies"]]
def numero(v): return int(v["identifiant"][3:]) if v["type"] == "Démarche Numérique" else None


def affichage(v):
    """Ce que la page a le droit de montrer. Le niveau lu n'est jamais remplacé par un autre niveau calculé."""
    r, e = v.get("releve") or {}, v.get("empreinte_lue")
    change = bool(e and r.get("empreinte") and r["empreinte"] != e)
    ferme = v["type"] == "Démarche Numérique" and r.get("etat") != "publiee"
    papier = v["type"] == "PDF ou papier"   # « Peu ou pas » d'office, quelle que soit la version (règle du 27 décembre 2026)
    return {"niveau": "Non évalué" if change and not papier else v["niveau_lu"], "mention": " ; ".join(["Close"] * ferme + [VERSION if papier else MODIFIE] * change), "ouverte": not ferme}


def lignes(chemin, numeros):
    """Lignes [numéro, …] d'un fichier .jsonl, pour les seuls numéros demandés."""
    out = {}
    with open(chemin, encoding="utf-8") as f:
        for l in f:
            m = re.match(r"\[(\d+),", l)
            if m and int(m[1]) in numeros: out[int(m[1])] = json.loads(l)
    return out


def relever(T, slim, champs, details, date, cerfas, date_cerfa):
    """Met à jour releve et affichage ; rend les alertes. slim, champs, details : {numéro: ligne} ; cerfas : {code: version en vigueur}."""
    alertes = []
    for v in voies(T):
        avant = v.get("releve") or {}
        if v["type"] == "Démarche Numérique":
            n = numero(v); s = slim.get(n)
            if not s:
                v["releve"] = {**avant, "etat": "absente", "date": date}; alertes.append(f"{v['identifiant']} absente de l'export : marquée « Close »")
            else:
                titre = s[8].strip(); textes = {"titre": titre, "organisme": s[5] or "", "service": s[9] or "", "siret": s[4] or "", "description": ((details.get(n) or [0, {}])[1]).get("description") or ""}
                v["releve"] = {"titre": titre, "organisme": s[5] or "", "etat": s[1], "dossiers": s[3], "date": date, "empreinte": empreinte(champs[n][1]) if n in champs else avant.get("empreinte")}
                if n not in champs: alertes.append(f"{v['identifiant']} : champs NON VÉRIFIÉS, démarche absente de champs_export.jsonl")
                if s[1] != "publiee": alertes.append(f"{v['identifiant']} n'est plus publiée ({s[1]}) : marquée « Close »")
                if avant.get("titre") and avant["titre"] != titre: alertes.append(f"{v['identifiant']} change de titre : « {avant['titre']} » devient « {titre} » ; territoire à relire")
                p = v["territoire"]["preuve"]
                if s[1] == "publiee" and " ".join(p["texte"].split()) not in " ".join(textes[p["champ"]].split()): alertes.append(f"{v['identifiant']} : « {p['texte']} » n'est plus dans l'export ({p['champ']}) ; territoire à relire")
        elif v["type"] == "PDF ou papier" and date_cerfa and date_cerfa >= avant.get("date", ""):
            code = v["identifiant"][6:]
            if code not in cerfas: alertes.append(f"{v['identifiant']} absent du registre CERFA du {date_cerfa} : version NON VÉRIFIÉE"); continue
            v["releve"] = {"titre": cerfas[code]["Titre"], "empreinte": cerfas[code]["ID"], "date": date_cerfa}
        v["affichage"] = affichage(v)
        m = next((x for x in (MODIFIE, VERSION) if x in v["affichage"]["mention"]), None)
        if m: alertes.append(f"{v['identifiant']} : {m} (lu : {v['empreinte_lue']} ; en vigueur : {v['releve']['empreinte']}) ; affiché « {v['affichage']['niveau']} »")
    for v in voies(T): v["affichage"] = affichage(v)
    return alertes


def erreurs(T, index=None, registre=None):
    """Règles de la table. index : identifiants du répertoire ; registre : codes du registre CERFA."""
    e = []; V = voies(T); ids = [v["identifiant"] for v in V if v["identifiant"]]
    if [d["rang"] for d in T["demarches"]] != list(range(1, 21)) or len(V) != 48: e.append(f"{len(T['demarches'])} démarches et {len(V)} voies, au lieu de 20 et 48")
    if len(ids) != len(set(ids)): e.append("identifiant en double")
    for d in T["demarches"]:
        if d["nature"] not in NATURES or not d["public"]: e.append(f"{d['demarche']} : nature ou public")
        if "note" in d and not (set(d["note"]) == {"texte", "lien"} and d["note"]["texte"] and d["note"]["lien"].startswith("https://")): e.append(f"{d['demarche']} : une note n'a qu'un texte et un lien, ni niveau ni décompte")
    for v in V:
        q = v["identifiant"] or v["voie"]; lu, a, r = v["niveau_lu"], v["affichage"], v.get("releve") or {}
        certains = [c for c in v["champs"] if c["constat"] == "certain"]
        if v["type"] not in TYPES: e.append(f"{q} : type inconnu"); continue
        if lu not in NIVEAUX or a["niveau"] not in NIVEAUX: e.append(f"{q} : niveau hors des quatre")
        if v["lecture"] not in ("lu", "à lire"): e.append(f"{q} : lecture inconnue")
        if v["lecture"] == "lu" and not DATE.fullmatch(v["date_lecture"] or ""): e.append(f"{q} : voie lue sans date de lecture")
        if v["lecture"] == "à lire" and (lu != "Non évalué" or v["date_lecture"] or v["constat"] or v["champs"]): e.append(f"{q} : voie à lire, mais niveau, date ou constat")
        if v["type"] == "PDF ou papier" and lu != "Peu ou pas": e.append(f"{q} : PDF ou papier, mais niveau « {lu} »")
        if lu == "Non évalué" and (v["constat"] or certains): e.append(f"{q} : « Non évalué » avec un constat affiché comme certain")
        if lu == "Non évalué" and not v["motif"]: e.append(f"{q} : « Non évalué » sans motif")
        if lu != "Non évalué" and not (v["constat"] and certains): e.append(f"{q} : niveau sans constat ou sans champ en cause")
        if any(c["constat"] not in ("certain", "piste") or not c["libelle"].strip() for c in v["champs"]): e.append(f"{q} : champ en cause incomplet")
        if any(not c.get("source") for c in v["champs"]): e.append(f"{q} : champ en cause sans la source qui détient l'information")
        if any("civilité" in c["libelle"].lower() for c in certains): e.append(f"{q} : civilité comptée comme certaine, alors qu'elle est toujours une piste")
        if v["usage"]["unite"] not in UNITES or (v["usage"]["unite"] and v["type"] != "Démarche Numérique" and not v["usage"]["periode"]): e.append(f"{q} : usage sans unité connue ou sans période")
        if a != affichage(v): e.append(f"{q} : affichage différent de ce que donnent la lecture et le relevé")
        if (v["type"] in ("Démarche Numérique", "PDF ou papier")) and not (v.get("empreinte_lue") and r.get("empreinte") and DATE.fullmatch(r.get("date", ""))): e.append(f"{q} : empreinte ou relevé absent")
        if v["type"] == "Démarche Numérique":
            t = v.get("territoire") or {}
            if not r.get("titre") or not t.get("nom") or not (t.get("preuve") or {}).get("texte"): e.append(f"{q} : titre exact ou territoire absent")
            if index is not None and r.get("etat") == "publiee" and q not in index: e.append(f"{q} absente du répertoire")
        if index is not None and q.startswith("SP-") and q not in index: e.append(f"{q} absente du répertoire")
        if registre is not None and q.startswith("CERFA ") and q[6:] not in registre: e.append(f"{q} absent du registre CERFA")
        if v["lien"] and not v["lien"].startswith("https://"): e.append(f"{q} : lien")
    if CONTACT.search(json.dumps(T, ensure_ascii=False)): e.append("adresse électronique ou téléphone dans la table")
    return e


def ecrire(T, chemin=TABLE):
    """Une voie par ligne : un changement se lit d'un coup d'œil dans une PR."""
    j = lambda x: json.dumps(x, ensure_ascii=False)
    corps = ",\n".join("  {" + ", ".join(f"{j(k)}: {j(x)}" for k, x in d.items() if k != "voies") + ', "voies": [\n' + ",\n".join("    " + j(v) for v in d["voies"]) + "\n  ]}" for d in T["demarches"])
    chemin.write_text("{\n" + "".join(f" {j(k)}: {j(x)},\n" for k, x in T.items() if k != "demarches") + ' "demarches": [\n' + corps + "\n ]\n}\n", encoding="utf-8")


def reperes():
    return {x["id"] for x in json.loads(INDEX.read_text(encoding="utf-8"))}, {x["code"] for x in json.loads(REGISTRE.read_text(encoding="utf-8"))["versions"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carto", type=Path); ap.add_argument("--slim", type=Path); ap.add_argument("--registre", type=Path); ap.add_argument("--check", action="store_true")
    a = ap.parse_args(); T = json.loads(TABLE.read_text(encoding="utf-8"))
    if not a.check:
        if not a.carto: ap.error("--carto est nécessaire pour relever")
        slim = a.slim or max((a.carto / "assistant").glob("slim_20*.jsonl")); m = re.search(r"(\d{4})(\d\d)(\d\d)", slim.name)
        if not m: sys.exit(f"Date de l'export illisible dans le nom {slim.name}")
        N = {numero(v) for v in voies(T)} - {None}; A = a.carto / "assistant"
        if a.registre:
            import cerfa_registre
            V, *_, meta = cerfa_registre.lire(a.registre.read_bytes()); jour, versions = meta["date"][:10], [cerfa_registre.entree(x) for x in V]
        else:
            R = json.loads(REGISTRE.read_text(encoding="utf-8")); jour, versions = R["attribution"]["date_fichier"][:10], R["versions"]
        alertes = relever(T, lignes(slim, N), lignes(A / "champs_export.jsonl", N), lignes(A / "details_export.jsonl", N), "-".join(m.groups()), {x["code"]: x for x in versions if x.get("racine")}, jour)
        ecrire(T)
        for x in alertes: print("ALERTE : Où en est une démarche ? " + x)
    e = erreurs(T, *reperes())
    for x in e: print("ÉCHEC :", x)
    V = voies(T); print(f"Où en est une démarche ? {len(T['demarches'])} démarches, {len(V)} voies ; affichées : " + ", ".join(f"{n} {sum(v['affichage']['niveau'] == n for v in V)}" for n in NIVEAUX) + f" ; {sum('à relire' in v['affichage']['mention'] for v in V)} à relire, {sum(not v['affichage']['ouverte'] for v in V)} close(s).")
    return int(bool(e))


if __name__ == "__main__":
    sys.exit(main())
