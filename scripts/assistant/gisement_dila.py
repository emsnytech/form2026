#!/usr/bin/env python3
"""Gisement du fichier de la DILA : six balises des ressources service-public (codes R) que FORM ne lisait pas, extraites
sans rien afficher. Produit donnees/assistant/gisement_dila.json ; aucune page ne le lit (consigne du 20 décembre 2026).

Balises lues, pour chaque ressource R (fichiers XML de l'export, dans le dossier brut, comme build_index.py) :
    PivotLocal   les valeurs codées, telles quelles (type de guichet de l'Annuaire de l'administration) ;
    NbEtapes     le nombre quand le texte est « N étape(s) », sinon le texte d'origine, et sa forme (fourchette,
                 conditionnel, sans chiffre) ;
    Cout         le texte, et un classement « gratuit », « montant », « variable » d'après une liste fermée de
                 formulations ; hors de la liste, aucun classement (jamais deviné) ;
    Delai        le texte, les durées écrites dans le texte (telles quelles, sans calcul) et la règle du silence quand
                 une formulation de la liste fermée SILENCE la dit, avec la phrase qui l'établit ;
    Calendrier   le texte ;
    Recours      le texte.
Hors périmètre : OuSAdresser et OuSAdresserSupport (adresses, téléphones, courriels), jamais lus. Toutes les chaînes
écrites passent par retirer_contacts.masquer_donnees().

Une ressource présente dans plusieurs archives (particuliers, professionnels, associations) est lue dans la première,
dans l'ordre de build_index.py (particuliers, professionnels, associations).

    python3 scripts/assistant/gisement_dila.py [--carto ~/Documents/cartographie]   # écrit gisement_dila.json
    python3 scripts/assistant/gisement_dila.py --check     # reconstruit depuis l'export, compare au fichier committé
    python3 scripts/assistant/gisement_dila.py --rapport   # tableaux de mesure (Markdown, sortie standard)
Tests et cas faux : scripts/assistant/test_gisement_dila.py.
"""
import argparse, collections, csv, glob, html, json, os, re, statistics, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "scripts"))
from retirer_contacts import masquer_donnees  # noqa: E402

SORTIE = RACINE / "donnees" / "assistant" / "gisement_dila.json"
ARCHIVES = ("extracted_part", "extracted_pro", "extracted_asso")
BALISES = ("PivotLocal", "NbEtapes", "Cout", "Delai", "Calendrier", "Recours")

# Les 71 valeurs de PivotLocal relevées dans l'export du 8 décembre 2026. Une valeur nouvelle est signalée (ALERTE),
# jamais ajoutée ni rapprochée d'une autre par le script.
PIVOTS = {
    "DTEFP", "ONacVG", "ad", "agefiph", "agence_eau", "anah", "architectes_reg", "ars", "asp", "bdf", "ber", "bsn",
    "bureau_de_douane", "caf", "carsat", "cci", "centre_impots_fonciers", "cg", "chambre_agriculture", "chambre_metier",
    "commissariat_police", "commission_conciliation", "comptables_reg", "cour_appel", "cpam", "crpv", "dd_fip", "ddcs",
    "ddets", "ddpp", "ddt", "did_routes", "direccte", "dml", "drac", "draf", "drajes", "drddi", "dreal", "dreal_ut", "driea",
    "epci", "epide", "fdapp", "fdc", "gendarmerie", "hypotheque", "inpi", "inspection_academique", "mairie",
    "maison_handicapees", "msa", "ofii", "onac", "ordre_avocats", "paris_ppp", "paris_ppp_gesvres",
    "point_accueil_numerique", "prefecture", "prefecture_greffe_associations", "pro_regl", "prudhommes", "rectorat", "sdac",
    "sdis", "sdjes", "sie", "sip", "sous_pref", "ta", "tribunal_commerce"}

# Règle du silence : liste fermée, établie en lisant les 85 blocs <Delai> de l'export du 8 décembre 2026. Une phrase hors de
# la liste ne donne rien (pas d'« accord » ni de « refus » déduit d'un indice indirect). Comparaison sans accents ni casse.
_INTRO = r"(?:sans reponse dans (?:un|ce) delai(?: de [^,.]{1,30})?|(?:en )?l'absence de reponse dans (?:ce|le) delai(?: de [^,.]{1,30})?)\s*,?\s*"
SILENCE = [
    ("refus", re.compile(_INTRO + r"(?:la demande|l'autorisation) est (?:consideree comme )?refusee")),
    ("refus", re.compile(_INTRO + r"vaut decision de rejet")),
    ("accord", re.compile(_INTRO + r"equivaut a un accord")),
    ("accord", re.compile(_INTRO + r"(?:vous pourrez considerer que )?(?:votre|la) demande est acceptee")),
]
COUT_GRATUIT = re.compile(r"^(?:service|demarche) gratuit(?:e)?\.?$|^gratuit\.?$")
COUT_VARIABLE = re.compile(r"^variable\b|peuvent varier|est fixe par|sont fixes par")
COUT_MONTANT = re.compile(r"\d+(?:[,.]\d+)?\s*€")
ETAPES_NOMBRE = re.compile(r"^(\d+) etapes?$")
DUREE = re.compile(r"\b\d+(?:,\d+)?e?\s*(?:heures?|jours?(?: ouvres| calendaires)?|semaines?|mois|ans?)\b"
                   r"|\b(?:une|un) (?:heure|semaine|mois|an)\b", re.I)


def plat(s):
    """Minuscules, sans accents, apostrophes droites, espaces simples : pour comparer aux listes fermées."""
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("’", "'")).encode("ascii", "ignore").decode().lower()
    return " ".join(s.split())


def texte(x):
    """Texte d'une balise : sans les doublons de titre (<TitreRiche> répète <Titre>), sans balises, espaces simples."""
    x = re.sub(r"<TitreRiche>.*?</TitreRiche>", " ", x or "", flags=re.S)
    x = re.sub(r"<[^>]+>", " ", x)
    return " ".join(html.unescape(x).split()).replace(" ,", ",").replace(" .", ".")


def bloc(t, balise):
    m = re.search(rf"<{balise}>(.*?)</{balise}>", t, re.S)
    return m.group(1) if m else None


def silence(txt):
    """[(valeur, phrase d'origine)] pour chaque phrase du texte qui porte une formulation de la liste fermée."""
    out = []
    for phrase in re.split(r"(?<=[.!?])\s+", txt):
        p = plat(phrase)
        for valeur, motif in SILENCE:
            if motif.search(p): out.append((valeur, phrase.strip()))
    return out


def etapes(txt):
    p = plat(txt)
    m = ETAPES_NOMBRE.match(p)
    if m: return {"n": int(m.group(1))}
    nombres = re.findall(r"\d+", p)
    forme = ("sans_chiffre" if not nombres else "conditionnel" if (" si " in p or "(" in p) and len(nombres) >= 2
             else "fourchette" if re.match(r"^\d+ (?:a|ou) \d+", p) else "autre")
    return {"texte": txt, "forme": forme}


def cout(txt):
    p = plat(txt)
    if COUT_GRATUIT.match(p): c = "gratuit"
    elif COUT_VARIABLE.search(p): c = "variable"
    elif COUT_MONTANT.search(txt) and "gratuit" not in p: c = "montant"
    else: c = None
    return {"texte": txt, "classe": c}


def ressource(t):
    """Les six balises d'une ressource R (dictionnaire vide si aucune)."""
    out = {}
    pv = re.findall(r"<PivotLocal>([^<]*)</PivotLocal>", t)
    if pv: out["pivot"] = list(dict.fromkeys(pv))
    for balise, cle in (("NbEtapes", "etapes"), ("Cout", "cout"), ("Delai", "delai"), ("Calendrier", "calendrier"), ("Recours", "recours")):
        b = bloc(t, balise)
        if b is None: continue
        x = texte(b)
        if balise == "NbEtapes": out[cle] = etapes(x)
        elif balise == "Cout": out[cle] = cout(x)
        elif balise == "Delai":
            d = {"texte": x}
            durees = list(dict.fromkeys(m.group(0) for m in DUREE.finditer(x)))
            if durees: d["durees"] = durees
            s = silence(x)
            vals = sorted({v for v, _ in s})
            if vals:
                d["silence"] = vals[0] if len(vals) == 1 else "selon_situation"
                d["silence_phrases"] = [ph for _, ph in s]
            if "<BlocCas" in b: d["selon_situation"] = True
            out[cle] = d
        else: out[cle] = x
    return out


def lire(carto):
    """{code R : (type, cerfa, texte XML)} : la première archive qui porte le code."""
    res = {}
    for d in ARCHIVES:
        for f in sorted(glob.glob(os.path.join(carto, "dila", "raw", d, "R*.xml"))):
            r = os.path.basename(f)[:-4]
            if not re.fullmatch(r"R\d+", r) or r in res: continue
            t = open(f, encoding="utf-8").read()
            ty = re.search(r'<ServiceComplementaire\b[^>]*\stype="([^"]*)"', t)
            ce = re.search(r"<NumeroCerfa>([^<]*)</NumeroCerfa>", t)
            res[r] = (ty.group(1) if ty else "", ce.group(1) if ce else "", t)
    return res


def produire(carto):
    lus = lire(carto)
    if not lus: raise SystemExit(f"aucune ressource R dans {carto}/dila/raw/{{{','.join(ARCHIVES)}}} : export DILA absent")
    meta = json.load(open(os.path.join(carto, "dila", "export_dila.json"), encoding="utf-8"))
    ressources, inconnus = {}, collections.Counter()
    for r in sorted(lus, key=lambda x: int(x[1:])):
        ty, ce, t = lus[r]
        e = ressource(t)
        if not e: continue
        for p in e.get("pivot", []):
            if p not in PIVOTS: inconnus[p] += 1
        ressources[r] = {"type": ty, **({"cerfa": ce} if ce else {}), **e}
    doc = {"source": "Export de la DILA, ressources service-public (codes R), fichiers XML des trois archives ; balises "
                     + ", ".join(BALISES) + ". Ne lit pas OuSAdresser ni OuSAdresserSupport.",
           "dates_export": {k: v.get("date") for k, v in meta.items() if isinstance(v, dict) and v.get("date")},
           "ressources_lues": len(lus), "ressources": ressources}
    return masquer_donnees(doc), inconnus


def ecrire(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# ---------- rapport de mesure
def rapport(carto, doc):
    R, N = doc["ressources"], doc["ressources_lues"]
    L = []
    t = lambda *x: L.append("| " + " | ".join(str(v) for v in x) + " |")
    ix = json.load(open(RACINE / "donnees" / "assistant" / "index.json", encoding="utf-8"))
    sp = {r["id"][3:]: r for r in ix if r["k"] == "sp"}
    cles = {"PivotLocal": "pivot", "NbEtapes": "etapes", "Cout": "cout", "Delai": "delai", "Calendrier": "calendrier", "Recours": "recours"}

    def valeur(e, cle):
        v = e[cle]
        if cle == "pivot": return tuple(v)
        if cle == "etapes": return v.get("n", v.get("texte"))
        if isinstance(v, dict): return v["texte"]
        return v
    L += ["## a. Couverture, valeurs distinctes, CERFA", "", "| balise | ressources | couverture | valeurs distinctes | ressources à CERFA | éléments à CERFA |", "|---|---|---|---|---|---|"]
    for b, k in cles.items():
        avec = [r for r, e in R.items() if k in e]
        dist = len({v for r in avec for v in (R[r][k] if k == "pivot" else [valeur(R[r], k)])})
        el = sum(len(R[r]["pivot"]) for r in avec if R[r].get("cerfa")) if k == "pivot" else sum(1 for r in avec if R[r].get("cerfa"))
        t(b, len(avec), f"{100 * len(avec) / N:.1f} %", dist, sum(1 for r in avec if R[r].get("cerfa")), el)
    L.append(f"\nRessources R lues : {N}. « Éléments à CERFA » : pour PivotLocal, nombre de balises (une ressource peut en porter plusieurs).")

    # b. PivotLocal et Où aller
    oa = collections.Counter(p for l in json.load(open(RACINE / "donnees" / "assistant" / "contacts_sp.json", encoding="utf-8"))["lieux"] for p in l.get("pivot", []))
    en_dur = set()
    for f in ("scripts/assistant/ou_aller.js", "scripts/assistant/justice.py", "scripts/assistant/prefectures.py", "scripts/assistant/france_services.py"):
        en_dur |= set(re.findall(r'search\(pivot,\\?"([a-z_]+)\\?"\)', (RACINE / f).read_text(encoding="utf-8")))
    utilises = set(oa) | en_dur
    eff = collections.Counter(p for e in R.values() for p in e.get("pivot", []))
    L += ["", "## b. PivotLocal : les valeurs, et le recoupement avec les types de l'Annuaire utilisés par « Où aller »", "",
          f"Types utilisés par « Où aller » : {len(oa)} relevés dans contacts_sp.json (fiches F), plus {len(en_dur - set(oa))} écrits en dur dans les scripts ({', '.join(sorted(en_dur - set(oa))) or 'aucun'}).",
          "Correspondance évidente : le même code est déjà utilisé. Aucune autre correspondance n'est proposée.", "",
          "| valeur | ressources | déjà utilisée par « Où aller » |", "|---|---|---|"]
    for p, n in sorted(eff.items(), key=lambda x: (-x[1], x[0])): t(f"`{p}`", n, "oui" if p in utilises else "non")
    oui = [p for p in eff if p in utilises]
    L.append(f"\n{len(eff)} valeurs : {len(oui)} avec le même code dans « Où aller », {len(eff) - len(oui)} sans ({', '.join(sorted(p for p in eff if p not in utilises))}).")
    # Le « Où s'adresser » qu'une ressource R reçoit aujourd'hui (celui de la fiche F qui la cite, contacts_fiches.py)
    cs = json.load(open(RACINE / "donnees" / "assistant" / "contacts_sp.json", encoding="utf-8"))
    herite = {k[3:]: {p for i in v for p in cs["lieux"][i].get("pivot", [])} for k, v in cs["fiches"].items() if k.startswith("SP-R")}
    comp = collections.Counter()
    for r, e in R.items():
        if "pivot" not in e: continue
        h = herite.get(r)
        comp["sans « Où s'adresser » hérité" if h is None else "hérité sans pivot" if not h else "mêmes pivots" if h == set(e["pivot"]) else "pivots en commun" if h & set(e["pivot"]) else "aucun pivot en commun"] += 1
    L += ["", "Pivots propres d'une ressource R comparés à ceux qu'elle hérite aujourd'hui de la fiche F qui la cite (contacts_sp.json) :", "", "| cas | ressources |", "|---|---|"]
    for k, v in comp.most_common(): t(k, v)

    # c. NbEtapes
    n = [e["etapes"]["n"] for e in R.values() if "n" in e.get("etapes", {})]
    autres = collections.Counter(e["etapes"]["forme"] for e in R.values() if "etapes" in e and "n" not in e["etapes"])
    L += ["", "## c. NbEtapes", "", "| étapes | ressources |", "|---|---|"]
    for k, v in sorted(collections.Counter(n).items()): t(k, v)
    for f, v in autres.most_common(): t(f"texte : {f}", v)
    tot = len(n) + sum(autres.values())
    L += ["", "| mesure | valeur |", "|---|---|"]
    t("ressources", tot); t("nombre seul (« N étapes »)", len(n)); t("médiane (nombre seul)", statistics.median(n))
    t("5 étapes ou moins, part des nombres seuls", f"{100 * sum(1 for x in n if x <= 5) / len(n):.1f} %")
    t("5 étapes ou moins, part de toutes les ressources", f"{100 * sum(1 for x in n if x <= 5) / tot:.1f} %")
    t("textes sans aucun chiffre", autres["sans_chiffre"]); t("textes non réduits à « N étapes »", sum(autres.values()))
    L += ["", "Textes non réduits à un nombre :", "", "| forme | texte | ressources |", "|---|---|---|"]
    for (f, x), v in sorted(collections.Counter((e["etapes"]["forme"], e["etapes"]["texte"]) for e in R.values() if "etapes" in e and "n" not in e["etapes"]).items()): t(f, x, v)

    # d. Cout
    c = collections.Counter(e["cout"]["classe"] for e in R.values() if "cout" in e)
    L += ["", "## d. Cout", "", "| classe | ressources |", "|---|---|"]
    for k in ("gratuit", "montant", "variable", None): t(k or "non classé (hors liste fermée)", c[k])
    L += ["", "Non classés :", "", "| texte | ressources |", "|---|---|"]
    for x, v in collections.Counter(e["cout"]["texte"] for e in R.values() if "cout" in e and e["cout"]["classe"] is None).most_common(): t(x, v)

    # e. Delai et silence
    D = {r: e["delai"] for r, e in R.items() if "delai" in e}
    L += ["", "## e. Delai : la règle du silence", "", "Liste fermée (motifs, texte sans accents ni casse) :", "", "| valeur | motif |", "|---|---|"]
    for v, m in SILENCE: t(v, f"`{m.pattern}`")
    L += ["", "| ressource | règle | phrase |", "|---|---|---|"]
    for r, d in D.items():
        if "silence" in d: t(r, d["silence"], " ; ".join(d["silence_phrases"]))
    L.append(f"\n{sum(1 for d in D.values() if 'silence' in d)} blocs <Delai> sur {len(D)} portent une formulation de la liste ; {sum(1 for d in D.values() if 'silence' not in d)} n'en portent aucune ; {sum(1 for d in D.values() if 'durees' in d)} écrivent au moins une durée.")
    # recoupement obligations-sva (liens vérifiés du 28 octobre 2026)
    ov = list(csv.DictReader(open(RACINE / "donnees" / "obligations-sva" / "liens_outillage_verifies_2026-10-28.csv", encoding="utf-8-sig")))
    REG = {"SVA": "accord", "DELAI_SVA": "accord", "SVR": "refus"}
    L += ["", "Recoupement avec donnees/obligations-sva/liens_outillage_verifies_2026-10-28.csv (canal DILA : code R ou numéro CERFA ; canal DN : démarche citée par la ressource) :", "",
          "| ressource | règle DILA | lignes d'obligations | listes | accord |", "|---|---|---|---|---|"]
    nb_corr = nb_disc = 0
    for r, d in D.items():
        ce = (R[r].get("cerfa") or "").split("*")[0]
        dn = {str(x) for x in (sp.get(r, {}).get("dn") or [])}
        lignes = [o for o in ov for i in o["identifiant_demarche_cerfa_teleservice"].split(";")
                  if (o["canal"].startswith("DILA") and (i == r or (ce and i == ce))) or (o["canal"] == "DN" and i in dn)]
        if not lignes: continue
        nb_corr += 1
        listes = sorted({o["liste"] for o in lignes}); ours = sorted({REG[x] for x in listes})
        ok = "—" if "silence" not in d else ("oui" if [d["silence"]] == ours else "DISCORDANCE")
        nb_disc += ok == "DISCORDANCE"
        t(r, d.get("silence", "aucune"), len(lignes), ", ".join(listes), ok)
    L.append(f"\n{nb_corr} des {len(D)} ressources à <Delai> ont une ligne vérifiée d'obligations ; {nb_disc} discordance(s). Les discordances sont rapportées, pas tranchées.")

    # f. reliées à Démarche Numérique
    L += ["", "## f. Ressources reliées à une démarche de Démarche Numérique (champ dn de l'index : liens de la ressource vers demarche.numerique.gouv.fr)", "",
          "| balise | ressources | reliées à DN | démarches DN distinctes |", "|---|---|---|---|"]
    for b, k in cles.items():
        avec = [r for r, e in R.items() if k in e]
        rel = [r for r in avec if (sp.get(r, {}).get("dn") or [])]
        t(b, len(avec), len(rel), len({str(x) for r in rel for x in sp[r]["dn"]}))
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--check", action="store_true", help="reconstruit depuis l'export et compare au fichier committé, sans écrire")
    ap.add_argument("--rapport", action="store_true", help="tableaux de mesure en Markdown sur la sortie standard")
    ap.add_argument("--sortie", default=str(SORTIE))
    a = ap.parse_args()
    doc, inconnus = produire(a.carto)
    for p, n in inconnus.most_common():
        print(f"ALERTE : valeur de PivotLocal hors des {len(PIVOTS)} relevées le 8 décembre 2026 : « {p} » ({n} ressource(s))")
    s = ecrire(doc)
    if a.rapport: sys.stdout.write(rapport(a.carto, doc)); return 0
    if a.check:
        actuel = Path(a.sortie).read_text(encoding="utf-8") if Path(a.sortie).exists() else ""
        if actuel != s:
            print(f"DIFFÉRENT : {a.sortie} ne correspond pas à l'export ({len(doc['ressources'])} ressources reconstruites)"); return 1
        print(f"IDENTIQUE : {a.sortie} reconstruit à l'identique depuis l'export ({len(doc['ressources'])} ressources)."); return 0
    Path(a.sortie).write_text(s, encoding="utf-8")
    R = doc["ressources"]
    print(f"gisement_dila.json : {len(R)} ressources sur {doc['ressources_lues']} ; "
          + ", ".join(f"{b} {sum(1 for e in R.values() if k in e)}" for b, k in zip(BALISES, ("pivot", "etapes", "cout", "delai", "calendrier", "recours"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
