#!/usr/bin/env python3
"""Contrôles de propriété de l'index du répertoire et cas témoins (consigne du 1er décembre 2026, « jeux de test fiables »).

    python3 scripts/assistant/test_donnees.py                       # données du dépôt, comparées à origin/main
    python3 scripts/assistant/test_donnees.py --ref <rév. git>       # comparées à une autre révision
    python3 scripts/assistant/test_donnees.py --avant <dossier>      # comparées aux fichiers d'un dossier (index.json…)
    python3 scripts/assistant/test_donnees.py --index <fichier>      # contrôler un autre index (rejeu, mutation)
    python3 scripts/assistant/test_donnees.py --meme-index           # et I9 : index identique à --ref hors sv et dl
                                                                     # (PR de données sans mise à jour, PR F)

Règles vraies quelles que soient les données du jour, une phrase par ligne :
- identifiants uniques et conformes à ^(?:DN|SP)-[A-Z]?\\d+$ ; aucune entrée sans titre ni lien (adresse de la fiche, nom court
  de la démarche en ligne) ;
- organisme : aucune démarche Démarche Numérique nouvelle (absente de la version précédente) sans organisme ; le stock
  ancien sans organisme (champ vide dans le descriptif de la plateforme) est signalé en alerte, avec son nombre ;
- variation du nombre total d'entrées entre deux mises à jour : seuils de sources.json (« variation_totale_index_pct »),
  asymétriques (décision de l'éditeur du 1er décembre 2026) : alerte à 2 % dans les deux sens, blocage à 5 % pour une baisse
  nette et à 10 % pour une hausse nette (comme les ajouts de compare_maj.py, qui borne séparément retraits et ajouts) ;
- I9, sur demande (--meme-index) : l'index est identique à celui de la référence hors `sv` et `dl` (champs de
  services_dn.py), pour une PR qui ne touche qu'au référentiel des services ;
- France services (france_services.json) : lat, lon, code postal à 5 chiffres, code INSEE ; sinon alerte ;
- lieux par département (PR E2, lieux_departements.py) : L1 pour chaque jeu (France services, lieux d'accompagnement),
  l'union des fichiers par département et de _sans_dep.json est le fichier complet (même nombre, aucun doublon, aucune
  perte, chaque enregistrement égal à celui de son rang) ; L2 ex aequo : dans chaque fichier, rangs croissants (ordre du
  fichier complet) ; L3 voisins_departements.json cohérent avec communes.json (un département par département des
  communes, R = 50 km et marge 2 km, voisins égaux au recalcul) ; L4 totaux (window.NFS) = taille des fichiers complets ;
  L5 chaque règle voit son cas faux (point retiré, doublon, voisin manquant, ex aequo réordonné, NFS qui baisse) ;
- régimes d'accompagnement (champ rg, regimes.py, décisions du 10 décembre 2026) : G1 valeurs « etr » ou « asi », sur des
  démarches en ligne ou des fiches seulement, et rg égal au recalcul des règles ; G2 cas témoins (régime attendu de chaque
  démarche du rapport, dont les démarches hors régime) ; G4 règle « point d'accueil numérique » (titre ou slug d'une
  démarche de préfecture, décision du 11 décembre 2026 : 3 démarches) et ses cas faux ; G3 cas faux vus (valeur inconnue, rg sur une démarche hors règle,
  rg retiré d'une démarche « etr ») ;
- points d'accueil numériques des préfectures (points_numeriques_prefectures.json, liste du 28 mars 2019, décision du
  10 décembre 2026) : P1 champs attendus, source, licence ODbL, date, ni horaires ni lien ni contact (aucune adresse web,
  électronique ni téléphone) ; P2 chaque lieu a un département de communes.json, un type connu, un objet réservé
  (« permis_carte_grise ») si et seulement si la liste dit « uniquement », et des coordonnées dans le
  territoire de son département (services.BOITES) ; P3 cohérence avec prefectures.json : chaque département de la liste
  est une préfecture, chacun a un lieu de type préfecture, les seuls absents sont ceux que l'audit a relevés (976 absent,
  73 sans lieu) ; P4 aucun doublon (même point à 10 m près, même adresse) ; P5 cas faux vus ;
- cas témoins (donnees/assistant/cas_temoins.json) : champs clés de chaque cas, avec la raison du choix ;
- extraits Services Publics+ (retours_spp.json, consigne du 3 décembre 2026) : aucun texte que le filtre de qualite.py
  écarterait (courriel, adresse web, suite de 6 chiffres, civilité suivie d'un nom, terme des listes fermées…) ; trois extraits
  au plus par cible, plus récents d'abord ; 280 caractères au plus (plus la marque de troncature) ; chaque cible sert une
  fiche qui affiche une vigilance ; cas faux du filtre (courriel, numéro, nom, terme sensible écartés ; texte long propre gardé) ;
  l'export de Services Publics+ (pseudonymes, textes complets) n'est jamais suivi par git.

Sortie : « OK », « ALERTE » (n'échoue pas) ou « ÉCHEC » par règle ; code 1 s'il y a au moins un échec. Lancé par maj.py
(étage contrôles) et en CI (controle-fiches.yml). Les sélections de l'accueil sont contrôlées par test_selections.py, qui
réutilise lire_avant().
"""
import argparse, glob, importlib.util, json, re, subprocess, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
MOTIF = re.compile(r"^(?:DN|SP)-[A-Z]?\d+$")
compte = {"OK": 0, "ALERTE": 0, "ÉCHEC": 0}


def dit(niveau, phrase, detail=""):
    compte[niveau] += 1
    print(f"{niveau:<8}{phrase}" + (f" — {detail}" if detail else ""))


def verifie(nom, ok, detail=""):
    dit("OK" if ok else "ÉCHEC", nom, "" if ok else detail)


def lire_avant(nom, avant=None, ref="origin/main"):
    """Version précédente de donnees/assistant/<nom> : fichier du dossier --avant, sinon la révision git ; None si absente."""
    if avant:
        p = Path(avant).expanduser() / nom
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    r = subprocess.run(["git", "show", f"{ref}:donnees/assistant/{nom}"], cwd=RACINE, capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def nom_dem(r):
    return f"{r['id']} « {(r.get('t') or '')[:70]} »"


def organisme(r):
    return (r.get("on") or r.get("oa") or r.get("o") or "").strip()


SIGNE = re.compile(r"[A-Za-zÀ-ÿ0-9]")


def ecarts_ov(recs):
    """OV1 (PR R2, 25 décembre 2026) : une démarche dont l'organisme déclaré est vide ou réduit à un signe porte « ov » (nom
    du service déclaré, ou « Organisme non précisé ») ; aucune autre n'en porte ; « ov » n'a ni adresse électronique, ni
    téléphone, ni civilité. Rend la liste des écarts."""
    out = []
    for r in recs:
        if r.get("k") != "dn": continue
        vide, ov = not SIGNE.search(r.get("o") or ""), r.get("ov")
        if vide and not ov: out.append(f"{r['id']} sans ov")
        elif not vide and ov: out.append(f"{r['id']} : ov alors que l'organisme est « {r['o'][:30]} »")
        elif ov and (re.search(r"@|(?:\+33|\b0)[1-9](?:[ .-]?\d{2}){4}|\b(?:M\.|Mme|Mlle|Monsieur|Madame)\s", ov) or not re.search(r"[A-Za-zÀ-ÿ]", ov)):
            out.append(f"{r['id']} : ov douteux « {ov[:30]} »")
    return out


def titres_identite(ids, index):
    """Moteur.titreIdentite (la règle de la page), sur les entrées données."""
    code = """const M=require(process.argv[1]); M.chargerTitres(require(process.argv[2])); const ix=require(process.argv[3]);
const v=new Set(JSON.parse(process.argv[4])); const o={}; for (const r of ix) if (v.has(r.id)) o[r.id]=M.titreIdentite(r); console.log(JSON.stringify(o));"""
    r = subprocess.run(["node", "-e", code, str(Path(__file__).with_name("moteur.js")), str(D / "titres_identite.json"), str(index), json.dumps(ids)],
                       capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def contacts_dn():
    ids = set()
    for f in glob.glob(str(D / "contacts_dn" / "*.json")):
        ids |= set((json.loads(Path(f).read_text(encoding="utf-8")).get("demarches") or {}).keys())
    return ids


# Textes faux du filtre (inventés pour le test, aucun retour réel) : chacun doit être écarté par texte_publiable().
FAUX_FILTRE = [("courriel", "Personne ne répond, j'ai écrit plusieurs fois à contact.usager" + "@" + "exemple.bzh sans aucune réponse depuis des semaines."),   # adresse coupée : contrôle des contacts
               ("numéro", "Mon dossier 1234567 est bloqué depuis des mois et personne ne peut me dire où en est la demande, c'est usant."),
               ("nom", "Le conseiller Jean Dupontel m'a raccroché au nez deux fois de suite, impossible d'avoir une explication claire."),
               ("terme sensible", "Je suis en arrêt pour maladie et je n'arrive pas à faire valoir mes droits, aucune explication sur le dossier.")]
PROPRE_LONG = ("Depuis plusieurs mois j'attends une réponse à ma demande déposée en ligne. Le site indique que le dossier est en cours "
               "d'instruction mais aucun délai n'est donné et les relances restent sans effet. ") * 8   # ~1 600 caractères, rien d'interdit


def extraits_spp(a, par_id):
    """Extraits de retours Services Publics+ (retours_spp.json) et filtre de qualite.py (texte_publiable, motif_ecart)."""
    sys.path.insert(0, str(Path(__file__).parent))
    spec = importlib.util.spec_from_file_location("qualite_teste", a.qualite); Q = importlib.util.module_from_spec(spec); spec.loader.exec_module(Q)
    Q.D = RACINE / "donnees"
    ecartes = [nom for nom, t in FAUX_FILTRE if Q.texte_publiable(t) is None]
    verifie("R1 le filtre écarte un texte avec courriel, numéro, nom de personne ou terme sensible (cas faux inventés)", len(ecartes) == len(FAUX_FILTRE),
            "gardé : " + ", ".join(n for n, _ in FAUX_FILTRE if n not in ecartes))
    g = Q.texte_publiable(PROPRE_LONG)
    verifie(f"R2 volume : un texte long ({len(PROPRE_LONG)} caractères) sans information interdite passe, tronqué à 280 caractères au mot près",
            bool(g) and len(g.rstrip("…")) <= 280 and g.endswith("…"), f"rendu : {g!r}"[:200])
    p = Path(a.retours)
    if not p.exists():
        dit("ÉCHEC", f"R3 {p.name} absent : les vigilances n'ont plus d'extraits (relancer qualite.py puis build_index.py)"); return
    R = json.loads(p.read_text(encoding="utf-8")); C, F = R.get("cibles", {}), R.get("fiches", {})
    sales = [(k, Q.motif_ecart(e["texte"])) for k, v in C.items() for e in v.get("extraits", []) if Q.motif_ecart(e["texte"])]
    verifie("R3 aucun extrait que le filtre écarterait (courriel, adresse web, 6 chiffres, civilité, nom, terme des listes fermées)", not sales,
            " ; ".join(f"{k} : {m}" for k, m in sales[:5]))
    trop = [k for k, v in C.items() if len(v.get("extraits", [])) > Q.EXTRAITS_MAX]
    verifie(f"R4 au plus {Q.EXTRAITS_MAX} extraits par cible", not trop, ", ".join(f"{k} ({len(C[k]['extraits'])})" for k in trop[:5]))
    # Ordre d'affichage (décision du 14 décembre 2026) : un extrait A passe avant un extrait B ; dans chaque niveau, du plus récent
    # au plus ancien. Le niveau est lu dans retours_spp_revue.json, pas dans le champ v de l'extrait.
    pr_ = Path(a.revue); V_ = json.loads(pr_.read_text(encoding="utf-8")).get("verdicts", {}) if pr_.exists() else {}
    def en_ordre(ex):
        n = [V_.get(e.get("empreinte"), {}).get("v") for e in ex]
        return n == sorted(n, key=lambda v: v != "A") and all([e["date"] for e, w in zip(ex, n) if w == x] == sorted((e["date"] for e, w in zip(ex, n) if w == x), reverse=True) for x in ("A", "B"))
    desordre = [k for k, v in C.items() if not en_ordre(v.get("extraits", []))]
    verifie("R5 extraits A d'abord, puis B ; dans chaque niveau, du plus récent au plus ancien", not desordre, ", ".join(desordre[:5]))
    longs = [k for k, v in C.items() for e in v.get("extraits", []) if len(e["texte"].rstrip("…")) > Q.TEXTE_COUPE]
    verifie(f"R6 chaque extrait fait au plus {Q.TEXTE_COUPE} caractères, plus la marque de troncature", not longs, ", ".join(longs[:5]))
    vig = lambda r: bool(r and r.get("spp") and r["spp"][0] >= 20 and r["spp"][2])
    sans_vig = [i for i in F if not vig(par_id.get(i))]
    orph = [k for k in C if k not in set(F.values())]; manque = [i for i, k in F.items() if k not in C]
    verifie("R7 chaque cible sert au moins une fiche de l'index qui affiche une vigilance", not (sans_vig or orph or manque),
            "; ".join(x for x in (f"fiches sans vigilance : {', '.join(sans_vig[:5])}" if sans_vig else "",
                                  f"cibles sans fiche : {', '.join(orph[:5])}" if orph else "", f"fiches sans cible : {', '.join(manque[:5])}" if manque else "") if x))
    # Revue d'identifiabilité (consigne du 3 décembre 2026, PR 132) : verdicts A, B, C par empreinte, sans texte.
    pr = Path(a.revue); RV = json.loads(pr.read_text(encoding="utf-8")) if pr.exists() else {}; V = RV.get("verdicts", {})
    nonA = [f"{k} : {e.get('empreinte', '?')} ({V.get(e.get('empreinte'), {}).get('v', 'non revu')})" for k, v in C.items() for e in v.get("extraits", [])
            if V.get(e.get("empreinte"), {}).get("v") not in ("A", "B")]
    verifie("R9 chaque extrait affiché a un verdict A ou B (jamais C, jamais un texte non revu)", not nonA, " ; ".join(nonA[:5]))
    extr = [e["texte"].lower() for v in C.values() for e in v.get("extraits", [])]
    def reprend(r):
        m = re.findall(r"\w+", r.lower()); return any(" ".join(m[i:i + 4]) in t for i in range(len(m) - 3) for t in extr)
    sales = [e for e, d in V.items() if set(d) - {"v", "raison"} or len(d.get("raison", "")) >= 160 or re.search(r"[«»\"“”]", d.get("raison", "")) or reprend(d.get("raison", ""))]
    verifie("R10 retours_spp_revue.json ne contient ni texte ni fragment (niveau et raison générale de moins de 160 caractères, sans guillemets)",
            pr.exists() and not sales, (f"{len(sales)} verdict(s), ex. {sales[0]}" if sales else f"{pr.name} absent"))
    hors = [f"{k} : {e.get('empreinte')}" for k, v in C.items() for e in v.get("extraits", []) if e.get("empreinte") not in v.get("reservoir", [])]
    verifie("R11 purge : chaque extrait vient du réservoir de l'export courant (un retour retiré de l'export ne reste pas affiché)", not hors, " ; ".join(hors[:5]))
    mauvais = []
    for k, v in C.items():
        As = [x for x in v.get("reservoir", []) if V.get(x, {}).get("v") == "A"]
        if len(As) >= 3 and [e["empreinte"] for e in v.get("extraits", [])] != As[:3]: mauvais.append(k)
    verifie("R12 sélection : trois A disponibles → les trois A les plus récents, sans B", not mauvais, ", ".join(mauvais[:5]))
    selection_spp()
    suivis = subprocess.run(["git", "ls-files"], cwd=RACINE, capture_output=True, text=True).stdout.splitlines()
    exp = [f for f in suivis if "qualite_spp/" in f or re.search(r"export-experiences", f)]
    verifie("R8 l'export de Services Publics+ (pseudonymes, textes complets) n'est pas suivi par git", not exp, ", ".join(exp[:5]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", default="origin/main"); ap.add_argument("--avant"); ap.add_argument("--index", default=str(D / "index.json"))
    ap.add_argument("--retours", default=str(D / "retours_spp.json")); ap.add_argument("--qualite", default=str(Path(__file__).with_name("qualite.py")))
    ap.add_argument("--revue", default=str(D / "retours_spp_revue.json"))
    ap.add_argument("--meme-index", action="store_true", help="I9 : l'index, hors sv et dl, doit être identique à celui de --ref (PR de données "
                    "sans mise à jour : services_dn.py ; jamais lors d'une mise à jour, où l'index change par nature)")
    a = ap.parse_args()
    ix = json.loads(Path(a.index).read_text(encoding="utf-8")); par_id = {r["id"]: r for r in ix}
    avant = lire_avant("index.json", a.avant, a.ref)
    seuils = json.loads((D / "sources.json").read_text(encoding="utf-8"))["seuils"]["variation_totale_index_pct"]
    print(f"Index : {len(ix)} entrées" + (f" (version précédente : {len(avant)})" if avant else " (pas de version précédente lisible : comparaisons sautées)"))

    # ---------- Index
    vus, doubles = set(), []
    for r in ix:
        (doubles.append(r["id"]) if r["id"] in vus else vus.add(r["id"]))
    verifie("I1 chaque identifiant n'apparaît qu'une fois dans l'index", not doubles, f"{len(doubles)} doublons : " + ", ".join(doubles[:10]))
    mauvais = [r["id"] for r in ix if not MOTIF.match(r["id"])]
    verifie("I2 chaque identifiant suit le motif DN-<n°> ou SP-<lettre><n°> (celui du lien profond)", not mauvais, ", ".join(mauvais[:10]))
    sans_t = [r["id"] for r in ix if not (r.get("t") or "").strip()]
    verifie("I3 chaque entrée a un titre", not sans_t, ", ".join(sans_t[:10]))
    # Lien : adresse complète pour une fiche service-public ; pour Démarche Numérique, le nom court de la démarche (/commencer/<u>).
    sans_u = [nom_dem(r) for r in ix if not (re.match(r"^https?://", r.get("u") or "") if r["k"] == "sp" else re.match(r"^[^\s/]+$", r.get("u") or ""))]
    verifie("I4 chaque entrée a un lien (adresse https pour une fiche, nom court /commencer/<…> pour une démarche en ligne)", not sans_u, " ; ".join(sans_u[:5]))
    sans_o = [r for r in ix if r["k"] == "dn" and not organisme(r)]
    anciens = {r["id"] for r in avant if r["k"] == "dn" and not organisme(r)} if avant else None
    nouveaux = [r for r in sans_o if anciens is not None and r["id"] not in anciens]
    verifie("I5 aucune démarche nouvelle de Démarche Numérique sans organisme", not nouveaux, " ; ".join(map(nom_dem, nouveaux[:5])))
    if sans_o:
        dit("ALERTE", f"I6 {len(sans_o)} démarches anciennes sans organisme (champ vide dans le descriptif de la plateforme), ex. {nom_dem(sans_o[0])}")
    e_ov = ecarts_ov(ix)
    verifie(f"OV1 organisme vide ou réduit à un signe : nom du service déclaré ou « Organisme non précisé » ({sum(1 for r in ix if r.get('ov'))} démarches, "
            f"{sum(1 for r in ix if r.get('ov') and r['ov'] != 'Organisme non précisé')} avec le service), organisme déclaré gardé dans o", not e_ov, " ; ".join(e_ov[:5]))
    faux_ov = [{"k": "dn", "id": "DN-1", "o": "*"}, {"k": "dn", "id": "DN-2", "o": ".", "ov": "contact" + chr(64) + "exemple.fr"},
               {"k": "dn", "id": "DN-3", "o": "Mairie", "ov": "Mairie"}, {"k": "dn", "id": "DN-4", "o": "", "ov": "Organisme non précisé"}]
    verifie("OV1 cas faux : organisme « * » sans ov, ov avec une adresse électronique, ov sur un organisme déclaré, refusés ; « Organisme non précisé » accepté",
            [x.split(" ")[0] for x in ecarts_ov(faux_ov)] == ["DN-1", "DN-2", "DN-3"], str(ecarts_ov(faux_ov)))
    if avant:
        v = 100 * (len(ix) - len(avant)) / len(avant)
        bloc = seuils["blocage_baisse"] if v < 0 else seuils["blocage_hausse"]
        n = "ÉCHEC" if abs(v) > bloc else "ALERTE" if abs(v) > seuils["alerte"] else "OK"
        dit(n, f"I7 variation du nombre total d'entrées : {len(avant)} → {len(ix)} ({v:+.2f} % ; alerte au-delà de {seuils['alerte']} % dans les deux sens, "
               f"blocage au-delà de {seuils['blocage_baisse']} % en baisse et de {seuils['blocage_hausse']} % en hausse)")

    if a.meme_index:
        sans = lambda l: [{k: v for k, v in r.items() if k not in ("sv", "dl", "rg")} for r in l]
        diff = [] if avant is None else [r["id"] for r, q in zip(sans(ix), sans(avant)) if r != q]
        verifie(f"I9 index identique à {a.ref} hors sv, dl et rg ({sum('dl' in r for r in ix)} démarches avec dl, {sum('sv' in r for r in ix)} avec sv)",
                avant is not None and len(ix) == len(avant) and not diff, f"{len(diff)} entrées différentes : " + ", ".join(diff[:8]) if avant else "référence illisible")

    # ---------- France services (france_services.json, ANCT) : point, code postal et commune de chaque structure (classement
    # par code postal saisi, carte). Un manque est une alerte : la structure reste dans la liste, sans carte ni tri par code.
    FS = json.loads((D / "france_services.json").read_text(encoding="utf-8")); CF = {k: i for i, k in enumerate(FS["champs"])}
    nombre = lambda v: isinstance(v, (int, float)) or (isinstance(v, str) and re.fullmatch(r"-?\d+(\.\d+)?", v or "") is not None)
    manques = [f for f in FS["structures"] if not (nombre(f[CF["lat"]]) and nombre(f[CF["lon"]]) and re.fullmatch(r"\d{5}", f[CF["code_postal"]] or "")
                                                 and re.fullmatch(r"\d[\dAB]\d{3}", f[CF["insee"]] or ""))]
    dit("ALERTE" if manques else "OK", f"I8 France services : chaque structure a lat, lon, code postal à 5 chiffres et code INSEE ({len(FS['structures'])} structures)"
        + (f" — {len(manques)} incomplète(s), ex. « {manques[0][CF['nom']]} » ({manques[0][CF['commune']]})" if manques else ""))

    # ---------- Cas témoins
    cas = json.loads((D / "cas_temoins.json").read_text(encoding="utf-8"))["cas"]
    ident = titres_identite([c["id"] for c in cas if c["attendu"].get("titre_identite")], a.index)
    cdn = contacts_dn()
    for c in cas:
        r, at, ecarts = par_id.get(c["id"]), c["attendu"], []
        if at.get("present") is False:
            if r: ecarts.append("présente dans l'index alors qu'elle devrait en être sortie")
        elif not r:
            ecarts.append("absente de l'index (cas témoin disparu : le remplacer par un cas de même particularité)")
        else:
            for k in ("po", "po_declaree", "dep", "dep_declare", "on"):
                if k in at and r.get(k) != at[k]: ecarts.append(f"{k} = {r.get(k)!r}, attendu {at[k]!r}")
            if "z_min" in at and len(r.get("z") or []) < at["z_min"]: ecarts.append(f"{len(r.get('z') or [])} ministère(s) déclaré(s), au moins {at['z_min']} attendus")
            if "o_contient" in at and at["o_contient"] not in (r.get("o") or ""): ecarts.append(f"organisme « {r.get('o')} » sans « {at['o_contient']} »")
            if "docs_min" in at and len(r.get("docs") or []) < at["docs_min"]: ecarts.append(f"{len(r.get('docs') or [])} pièce(s), au moins {at['docs_min']} attendues")
            if at.get("titre_identite") and not ident.get(c["id"]): ecarts.append("la règle « identité » ne s'applique plus")
            if at.get("sans_contact_dn") and c["id"] in cdn: ecarts.append("un contact est maintenant publié : le cas ne témoigne plus de l'absence de contact")
            if "variante_de" in at:
                pd = json.loads((D / "plus_demandees.json").read_text(encoding="utf-8"))
                lignes = [x for x in pd.get("candidates_demarche_numerique", []) + pd.get("demarche_numerique", []) if at["variante_de"] in x.get("ids", [])]
                if lignes and not any(c["id"] in x.get("ids", []) for x in lignes): ecarts.append(f"n'est plus regroupée avec {at['variante_de']}")
        titre = nom_dem(r) if r else c["id"]
        verifie(f"T {titre} ({c['particularite']})", not ecarts, "; ".join(ecarts) + f". Pourquoi ce cas : {c['pourquoi']}")

    extraits_spp(a, par_id)
    lieux_par_departement()
    points_numeriques()
    regimes_rg(ix)
    sous_prefectures(ix)
    exclusions(ix)
    descriptions(ix)
    guichet_formalites(ix)

    print(f"\nDonnées de l'index : {compte['OK']} règle(s) passée(s), {compte['ALERTE']} alerte(s), {compte['ÉCHEC']} échec(s).")
    sys.exit(1 if compte["ÉCHEC"] else 0)


def controles_lieux(complets, decoupes, table, recalcul):
    """complets : jeu → fichier complet ; decoupes : jeu → {nom : contenu} ; table : voisins_departements.json ;
    recalcul : voisins recalculés depuis communes.json. Rend {règle : [erreurs]}."""
    import lieux_departements as LD
    err = {"L1": [], "L2": [], "L3": [], "L4": []}
    for jeu, cle in LD.JEUX.items():
        full, vus = complets[jeu][cle], {}
        for nom, c in decoupes[jeu].items():
            if c.get("champs") != complets[jeu]["champs"] + ["rang"]: err["L1"].append(f"{jeu}/{nom} : champs")
            rangs = [x[-1] for x in c[cle]]
            if rangs != sorted(rangs): err["L2"].append(f"{jeu}/{nom} : ordre des rangs (ex aequo)")
            for x in c[cle]:
                k = x[-1]
                if k in vus: err["L1"].append(f"{jeu} : rang {k} en double ({vus[k]}, {nom})")
                elif not (isinstance(k, int) and 0 <= k < len(full)) or x[:-1] != full[k]: err["L1"].append(f"{jeu}/{nom} : enregistrement {k} différent du fichier complet")
                vus.setdefault(k, nom)
        if len(vus) != len(full): err["L1"].append(f"{jeu} : {len(full) - len(vus)} point(s) perdu(s) sur {len(full)}")
        if table["totaux"].get(jeu) != len(full): err["L4"].append(f"{jeu} : total {table['totaux'].get(jeu)} au lieu de {len(full)}")
        if sorted(table["fichiers"][jeu]) != sorted(n for n in decoupes[jeu] if n != LD.SANS): err["L3"].append(f"{jeu} : liste des fichiers")
    if (table.get("R_km"), table.get("marge_km")) != (50, 2): err["L3"].append(f"R {table.get('R_km')} km, marge {table.get('marge_km')} km")
    if table["voisins"] != recalcul:
        diff = sorted(d for d in set(table["voisins"]) | set(recalcul) if table["voisins"].get(d) != recalcul.get(d))
        err["L3"].append(f"voisins différents du recalcul pour {', '.join(diff[:6])}")
    return err


def lieux_par_departement():
    import copy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import lieux_departements as LD
    complets = {jeu: LD.charger(jeu) for jeu in LD.JEUX}
    decoupes = {jeu: {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((D / jeu).glob("*.json"))} for jeu in LD.JEUX}
    table = json.loads(LD.VOISINS.read_text(encoding="utf-8"))
    communes = LD.departements_communes()
    recalcul = LD.voisins({j: {n: c for n, c in decoupes[j].items()} for j in LD.JEUX}, communes)
    err = controles_lieux(complets, decoupes, table, recalcul)
    n = {jeu: len(complets[jeu][LD.JEUX[jeu]]) for jeu in LD.JEUX}
    verifie(f"L1 lieux par département : union des fichiers = fichier complet (France services {n['france_services']}, lieux d'accompagnement {n['mediation_numerique']} ; "
            f"sans département : {len(decoupes['france_services'][LD.SANS]['structures'])} et {len(decoupes['mediation_numerique'][LD.SANS]['lieux'])}), aucun doublon ni perte", not err["L1"], " ; ".join(err["L1"][:5]))
    verifie("L2 ex aequo : dans chaque fichier par département, l'ordre du fichier complet (rangs croissants)", not err["L2"], " ; ".join(err["L2"][:5]))
    nv = sorted(len(v) for v in table["voisins"].values())
    verifie(f"L3 voisins_departements.json : {len(table['voisins'])} départements (communes.json), R = {table.get('R_km')} km + {table.get('marge_km')} km, voisins égaux au recalcul "
            f"(min {nv[0]}, médiane {nv[len(nv) // 2]}, max {nv[-1]})", not err["L3"] and set(table["voisins"]) == {d for d, _, _ in communes}, " ; ".join(err["L3"][:5]))
    verifie(f"L4 totaux de voisins_departements.json = fichiers complets (window.NFS = {table['totaux']['france_services']})", not err["L4"], " ; ".join(err["L4"]))
    # L5 cas faux : chaque défaut est vu par sa règle
    def faux(regle, f):
        c, d, t = copy.deepcopy(complets), copy.deepcopy(decoupes), copy.deepcopy(table); rc = copy.deepcopy(recalcul)
        f(c, d, t, rc); return bool(controles_lieux(c, d, t, rc)[regle])
    dep = next(n for n, x in decoupes["france_services"].items() if len(x["structures"]) > 3)
    vu = {
        "point retiré": faux("L1", lambda c, d, t, rc: d["france_services"][dep]["structures"].pop()),
        "doublon": faux("L1", lambda c, d, t, rc: d["mediation_numerique"][dep]["lieux"].append(d["mediation_numerique"][dep]["lieux"][0])),
        "voisin manquant": faux("L3", lambda c, d, t, rc: t["voisins"][next(k for k, v in t["voisins"].items() if v)].pop()),
        "ex aequo réordonné": faux("L2", lambda c, d, t, rc: d["france_services"][dep]["structures"].reverse()),
        "NFS qui baisse": faux("L4", lambda c, d, t, rc: t["totaux"].__setitem__("france_services", t["totaux"]["france_services"] - 1)),
    }
    verifie(f"L5 cas faux des lieux par département vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))
PAN_ABSENTS = {"976": "Mayotte, absente de la liste de 2019", "73": "Savoie, ligne 234 sans lieu"}   # audit du 10 décembre 2026


# Démarches de sous-préfecture sans département (décision du 11 décembre 2026) : portées corrigées dans
# portees_corrigees.json, département de la sous-préfecture vérifié sur l'Annuaire de l'administration.
SP_CORRIGEES = {"DN-51035": "91", "DN-51038": "91", "DN-44184": "91", "DN-44186": "91", "DN-9939": "91",
                "DN-84762": "10", "DN-60909": "10", "DN-60911": "10", "DN-63380": "10", "DN-67168": "10", "DN-67169": "10",
                "DN-68291": "971", "DN-155011": "971", "DN-30012": "94", "DN-52414": "49"}
NOMME_SP = re.compile(r"sous[- ]?pr[ée]fecture", re.I)
# Cas à traiter à part (décision du 11 décembre 2026) : hors de S2 avec leur motif ; tout autre cas reste vu.
SP_A_PART = {"DN-104637": "SIRET fictif 12345678911111 (contraire à la règle du SIRET de confiance) ; rattachement à la sous-préfecture de Meaux (77) par l'Annuaire, à traiter à part"}


def controles_sp(ix, corrections):
    """S1 : les démarches corrigées ont portée « dep », le département de la sous-préfecture et une source dans
    portees_corrigees.json ; S2 : aucune démarche en ligne non nationale dont l'organisme ou le titre nomme une
    sous-préfecture n'est sans département (dl, sinon dep). Rend ({règle : [erreurs]}, démarches retenues par S2)."""
    err = {"S1": [], "S2": []}; par = {r["id"]: r for r in ix}; corr = {c["id"]: c for c in corrections}
    for i, d in SP_CORRIGEES.items():
        r, c = par.get(i), corr.get(i)
        if r is None: err["S1"].append(f"{i} absente de l'index"); continue
        if r.get("po") != "dep" or (r.get("dl") or r.get("dep")) != d: err["S1"].append(f"{i} : po « {r.get('po')} », département « {r.get('dl') or r.get('dep')} » au lieu de « {d} »")
        if not c or c.get("portee") != "dep" or c.get("departement") != d or "Annuaire" not in (c.get("source") or ""): err["S1"].append(f"{i} : correction absente, autre ou sans source Annuaire")
    retenues = [r for r in ix if r.get("k") == "dn" and r.get("po") != "nat" and (NOMME_SP.search(r.get("o") or "") or NOMME_SP.search(r.get("t") or ""))]
    err["S2"] = [f"{r['id']} ({r.get('o')}) : sans département" for r in retenues if not (r.get("dl") or r.get("dep")) and r["id"] not in SP_A_PART]
    return err, retenues


def exclusions(ix):
    """X1 : la liste de l'éditeur (exclusions_editeur.json) a sa forme (identifiant, motif, date seulement, jamais de règle) et
    aucune démarche listée n'est dans l'index. X2 : seules les démarches listées sont écartées (filtrer, sur tous les
    identifiants de l'index plus ceux de la liste) ; cas faux : une entrée en forme de règle (motif de titre), une entrée sans
    motif, et un filtre qui écarte aussi une démarche non listée, sont refusés."""
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import exclusions_editeur as XE
    doc = json.loads(XE.FICHIER.read_text(encoding="utf-8")) if XE.FICHIER.exists() else {"exclusions": []}
    liste = {x["id"]: x for x in doc.get("exclusions", []) if isinstance(x, dict) and "id" in x}
    fautes = XE.valider(doc); dans = sorted(i for i in liste if any(r["id"] == i for r in ix))
    verifie(f"X1 exclusions de l'éditeur ({len(liste)} : {', '.join(liste) or 'aucune'}) : identifiant, motif et date ; aucune n'est dans l'index",
            not fautes and not dans, " ; ".join(fautes + [f"{i} encore dans l'index" for i in dans]))
    ids = [r["id"] for r in ix] + [i for i in liste if not any(r["id"] == i for r in ix)]
    gardes, ecartes = XE.filtrer(ids, liste)
    verifie(f"X2 seules les démarches listées sont écartées ({len(ecartes)} sur {len(ids)} identifiants)",
            sorted(ecartes) == sorted(liste) and len(gardes) + len(ecartes) == len(ids), str(ecartes[:5]))
    regle = {"exclusions": [{"id": "DN-1", "motif": "webinaires", "date": "2026-12-24", "titre_contient": "webinaire"}]}
    sans_motif = {"exclusions": [{"id": "DN-1", "motif": " ", "date": "2026-12-24"}]}
    filtre_large = lambda i, l: ([x for x in i if x not in l and not x.endswith("7")], [x for x in i if x in l or x.endswith("7")])
    g2, e2 = filtre_large(ids, liste)
    vu = {"entrée en forme de règle": bool(XE.valider(regle)), "entrée sans motif": bool(XE.valider(sans_motif)),
          "filtre qui écarte une démarche non listée": sorted(e2) != sorted(liste)}
    verifie(f"X2 cas faux vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))


def descriptions(ix):
    """DC1 : descriptions_corrigees.json a sa forme (id, texte_dila, texte, motif, date ; jamais de règle) et chaque correction
    est appliquée dans l'index (« d » = texte corrigé, « d_dila » = texte du jour de la DILA). DC2 : cas faux de forme (entrée
    en règle, motif vide). DC3 : si la DILA change son texte, une alerte le dit et la correction reste ; cas faux : même texte,
    aucune alerte."""
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import descriptions_corrigees as DC
    doc = json.loads(DC.FICHIER.read_text(encoding="utf-8")) if DC.FICHIER.exists() else {"corrections": []}
    par = {r["id"]: r for r in ix}; fautes = DC.valider(doc); mal = []
    for x in doc.get("corrections", []):
        r = par.get(x.get("id"))
        if r is None: mal.append(f"{x.get('id')} absente de l'index"); continue
        if r.get("d") != x["texte"] or "d_dila" not in r: mal.append(f"{x['id']} : correction non appliquée")
    verifie(f"DC1 descriptions corrigées par l'éditeur ({len(doc.get('corrections', []))}) : forme, et appliquées dans l'index (d, d_dila)",
            not fautes and not mal, " ; ".join(fautes + mal))
    vu = {"entrée en forme de règle": bool(DC.valider({"corrections": [{"id": "SP-R1", "texte_dila": "a", "texte": "b", "motif": "m", "date": "2026-12-25", "si_titre_contient": "x"}]})),
          "motif vide": bool(DC.valider({"corrections": [{"id": "SP-R1", "texte_dila": "a", "texte": "b", "motif": " ", "date": "2026-12-25"}]}))}
    verifie(f"DC2 cas faux de forme vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))
    e = {"id": "SP-R1", "texte_dila": "Texte d'origine", "texte": "Texte corrigé", "motif": "m", "date": "2026-12-25"}
    t1, a1 = DC.appliquer(e, "Texte nouveau de la DILA"); t2, a2 = DC.appliquer(e, "Texte  d'origine ")
    verifie("DC3 texte de la DILA changé : alerte, correction gardée ; cas faux (même texte, aux espaces près) : aucune alerte",
            t1 == "Texte corrigé" and a1 and "ALERTE" in a1 and t2 == "Texte corrigé" and a2 is None, f"{a1} / {a2}")
    e = dict(e, modifiee="2026-07-24"); t1, a1 = DC.appliquer(e, "Texte d'origine", "2027-01-10"); t2, a2 = DC.appliquer(e, "Texte d'origine", "2026-07-24")
    mauvaise = DC.valider({"corrections": [dict(e, modifiee="juillet")]})
    verifie("DC4 fiche mise à jour par la DILA, même texte : alerte, correction gardée ; cas faux (même date) : aucune alerte ; date mal écrite refusée",
            t1 == t2 == "Texte corrigé" and a1 and "ALERTE" in a1 and a2 is None and bool(mauvaise), f"{a1} / {a2} / {mauvaise}")


def sous_prefectures(ix):
    import copy
    corrections = json.loads((D / "portees_corrigees.json").read_text(encoding="utf-8"))["corrections"]
    err, retenues = controles_sp(ix, corrections)
    verifie(f"S1 démarches de sous-préfecture corrigées ({len(SP_CORRIGEES)}) : portée « dep », département de la sous-préfecture, source Annuaire dans portees_corrigees.json",
            not err["S1"], " ; ".join(err["S1"][:5]))
    nat = [r["id"] for r in ix if r.get("k") == "dn" and r.get("po") == "nat" and (NOMME_SP.search(r.get("o") or "") or NOMME_SP.search(r.get("t") or ""))]
    verifie(f"S2 aucune démarche de sous-préfecture (organisme ou titre) sans département : {len(retenues)} démarches non nationales, toutes localisées ; nationales hors règle : {', '.join(nat) or 'aucune'} ; à part : {', '.join(SP_A_PART)}",
            not err["S2"] and "DN-69348" not in {r["id"] for r in retenues}, " ; ".join(err["S2"][:5]))
    def faux(f, regle):
        q = copy.deepcopy(ix); c = copy.deepcopy(corrections); f(q, c); return bool(controles_sp(q, c)[0][regle])
    un = lambda q, i: next(r for r in q if r["id"] == i)
    def fictive(q, c):
        q.append({"k": "dn", "id": "DN-0", "t": "Rendez-vous à la sous-préfecture de Nulle-Part", "o": "Bureau des étrangers", "po": "inc", "dep": ""})
    vu = {"département retiré (DN-51035)": faux(lambda q, c: un(q, "DN-51035").__setitem__("dep", ""), "S1") and faux(lambda q, c: un(q, "DN-51035").__setitem__("dep", ""), "S2"),
          "mauvais département (DN-52414 en 75)": faux(lambda q, c: un(q, "DN-52414").__setitem__("dep", "75"), "S1"),
          "source retirée": faux(lambda q, c: next(x for x in c if x["id"] == "DN-30012").pop("source"), "S1"),
          "titre seul nommant une sous-préfecture, sans département": faux(fictive, "S2"),
          "DN-69348 rendue locale sans département": faux(lambda q, c: un(q, "DN-69348").__setitem__("po", "inc"), "S2")}
    verifie(f"S3 cas faux des sous-préfectures vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))


def controles_pan(P, pref, deps, boites):
    """P : points_numeriques_prefectures.json ; pref : départements de prefectures.json ; deps : départements de communes.json."""
    err = {"P1": [], "P2": [], "P3": [], "P4": []}
    if P.get("champs") != ["dep", "ville", "precision", "objet", "type", "lieu", "adresse", "lat", "lon", "ligne"]: err["P1"].append(f"champs {P.get('champs')}")
    if (P.get("licence"), P.get("date")) != ("ODbL", "2019-03-28") or not P.get("source"): err["P1"].append("source, licence ou date")
    brut = json.dumps(P.get("lieux"), ensure_ascii=False)
    if re.search(r"https?://|www\.|@|(?<!\d)0\d(?:[ .]?\d{2}){4}(?!\d)", brut): err["P1"].append("lien, adresse électronique ou téléphone dans les lieux")
    if err["P1"]: return err
    K = {c: i for i, c in enumerate(P["champs"])}
    zone = lambda d: d if d in boites else "metro"
    for l in P["lieux"]:
        d, la, lo = l[K["dep"]], l[K["lat"]], l[K["lon"]]
        if d not in deps: err["P2"].append(f"ligne {l[K['ligne']]} : département {d}")
        if l[K["type"]] not in ("prefecture", "sous_prefecture", "maison_etat", "mairie", "autre"): err["P2"].append(f"ligne {l[K['ligne']]} : type {l[K['type']]}")
        if l[K["objet"]] not in ("", "permis_carte_grise") or bool(l[K["objet"]]) != ("uniquement" in l[K["precision"]]):
            err["P2"].append(f"ligne {l[K['ligne']]} : objet « {l[K['objet']]} » pour la précision « {l[K['precision']]} »")
        b = boites.get(zone(d))
        if not (isinstance(la, (int, float)) and isinstance(lo, (int, float)) and b and b[0] <= la <= b[1] and b[2] <= lo <= b[3]):
            err["P2"].append(f"ligne {l[K['ligne']]} : point {la}, {lo} hors du territoire de {d}")
    dl = {l[K["dep"]] for l in P["lieux"]}
    if dl - pref: err["P3"].append(f"départements hors de prefectures.json : {sorted(dl - pref)}")
    sans = [d for d in dl if not any(l[K["dep"]] == d and l[K["type"]] == "prefecture" for l in P["lieux"])]
    if sans: err["P3"].append(f"sans lieu de type préfecture : {sorted(sans)}")
    if pref - dl != set(PAN_ABSENTS): err["P3"].append(f"départements sans lieu {sorted(pref - dl)} au lieu de {sorted(PAN_ABSENTS)}")
    vus = {}
    for l in P["lieux"]:
        for k in ((round(l[K["lat"]], 4), round(l[K["lon"]], 4)), re.sub(r"\W+", " ", l[K["adresse"]].lower()).strip()):
            if k in vus: err["P4"].append(f"lignes {vus[k]} et {l[K['ligne']]}")
            vus[k] = l[K["ligne"]]
    return err


# Régime attendu de chaque cas témoin (rapport_regimes_accompagnement.md et arbitrages du 10 décembre 2026) ; « » : aucun.
RG_TEMOINS = {"DN-146022": "etr", "DN-116405": "etr", "DN-31027": "etr", "DN-157067": "etr", "SP-F2213": "etr", "SP-R68987": "etr", "SP-F2208": "etr",
              "DN-98971": "etr", "DN-157911": "etr", "DN-156750": "etr", "DN-28897": "asi", "SP-F2232": "asi",
              "SP-F1460": "", "SP-F12118": "", "SP-F2882": "", "SP-R1476": "", "SP-F1453": "", "DN-121371": "", "DN-158119": "",
              "DN-114206": "etr", "DN-108141": "etr", "DN-152147": "etr", "DN-30012": "etr"}
# Règle « point d'accueil numérique » (décision du 11 décembre 2026) : démarches de préfecture dont le titre ou le slug nomme un PAN.
RG_PAN = {"DN-114206", "DN-108141", "DN-152147"}


def controles_rg(ix, recalcul):
    err = {"G1": [], "G2": []}
    for r in ix:
        if "rg" not in r: continue
        if r["rg"] not in ("etr", "asi") or r.get("k") not in ("dn", "sp"): err["G1"].append(f"{r.get('id')} : rg « {r['rg']} »")
    actuel = {r["id"]: r["rg"] for r in ix if "rg" in r}
    ecarts = sorted(set(actuel.items()) ^ set(recalcul.items()))
    if ecarts: err["G1"].append(f"{len(ecarts)} écart(s) avec le recalcul, ex. {ecarts[:3]}")
    par = {r["id"]: r for r in ix}
    for i, v in RG_TEMOINS.items():
        if i in par and par[i].get("rg", "") != v: err["G2"].append(f"{i} : « {par[i].get('rg', '')} » au lieu de « {v} »")
    return err


def regimes_rg(ix):
    import copy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import regimes
    S = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
    rc = regimes.valeurs(copy.deepcopy(ix), S)
    err = controles_rg(ix, rc)
    n = {v: sum(1 for r in ix if r.get("rg") == v) for v in ("etr", "asi")}
    verifie(f"G1 régimes d'accompagnement : {n['etr']} démarches « etr », {n['asi']} « asi », sur des démarches en ligne ou des fiches, égales au recalcul de regimes.py",
            not err["G1"], " ; ".join(err["G1"][:5]))
    absents = [i for i in RG_TEMOINS if not any(r["id"] == i for r in ix)]
    verifie(f"G2 cas témoins des régimes ({len(RG_TEMOINS) - len(absents)} démarches, dont {sum(1 for v in RG_TEMOINS.values() if not v)} hors régime)", not err["G2"], " ; ".join(err["G2"]))
    def faux(f):
        q = copy.deepcopy(ix); f(q); e = controles_rg(q, rc); return bool(e["G1"] or e["G2"])
    premier = lambda q, v: next(r for r in q if r.get("rg") == v)
    vu = {"valeur inconnue": faux(lambda q: premier(q, "etr").__setitem__("rg", "pcg")),
          "rg sur une démarche hors règle": faux(lambda q: next(r for r in q if r["id"] == "SP-F2882").__setitem__("rg", "etr")),
          "rg retiré d'une démarche etr": faux(lambda q: next(r for r in q if r["id"] == "DN-146022").pop("rg")),
          "asile pris pour étrangers": faux(lambda q: next(r for r in q if r["id"] == "DN-28897").__setitem__("rg", "etr"))}
    verifie(f"G3 cas faux des régimes vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))
    # G4 règle « point d'accueil numérique » : titre ou slug, démarche de préfecture, avant les autres règles
    touches = {x["id"] for x, d, m, e, p in regimes.classer(ix, S) if m == regimes.MOTIF_PAN and d == "etr"}
    nommes = {r["id"] for r in ix if regimes.nomme_pan(r)}
    par = {r["id"]: r for r in ix}
    verifie(f"G4 règle « point d'accueil numérique » (titre ou slug d'une démarche de préfecture) : {len(touches)} démarches « etr » ({', '.join(sorted(touches))})",
            touches == RG_PAN and nommes == RG_PAN and all(par[i].get("rg") == "etr" for i in RG_PAN), f"touchées {sorted(touches)}, nommées {sorted(nommes)}")
    fict = lambda i, t, u, o: {"k": "dn", "id": i, "t": t, "u": u, "o": o, "ev": "", "th": ""}
    dec = lambda x: {y["id"]: d for y, d, m, e, p in regimes.classer([x], S)}.get(x["id"], "")
    vu4 = {"slug seul (préfecture)": dec(fict("F1", "Orientation des usagers", "orientation-pan", "Préfecture du Gard")) == "etr",
           "titre « accueil numérique » hors préfecture refusé": dec(fict("F2", "Accueil numérique de la médiathèque", "mediatheque", "Mairie de Nîmes")) == "",
           "« pan » en minuscules dans le titre ignoré": not regimes.nomme_pan(fict("F3", "Restauration d'un pan de mur", "travaux", "Préfecture du Gard")),
           "slug « japan », « panneau » ignorés": not regimes.nomme_pan(fict("F4", "Échanges", "japan-expo-panneau", "Préfecture du Gard")),
           "rg retiré de DN-152147 vu": faux(lambda q: next(r for r in q if r["id"] == "DN-152147").pop("rg"))}
    verifie(f"G4 cas faux de la règle « point d'accueil numérique » vus : {', '.join(k for k, v in vu4.items() if v)}", all(vu4.values()), ", ".join(k for k, v in vu4.items() if not v))


def selection_spp():
    """R13 sélection des extraits (revue_spp.selection, appelée par build_index.py) sur un réservoir inventé, sans texte : un
    extrait non revu ne s'affiche jamais, un extrait revu C non plus ; A avant B. Cas faux : une sélection qui prend les non
    revus, une qui prend les C, une qui garde l'ordre des dates, chacune vue."""
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import revue_spp as RS
    R = [{"empreinte": e, "date": d} for e, d in [("b1", "2026-11"), ("n1", "2026-10"), ("a1", "2026-09"), ("c1", "2026-08"), ("a2", "2026-07"), ("c2", "2026-06")]]
    V = {"a1": {"v": "A"}, "a2": {"v": "A"}, "b1": {"v": "B"}, "c1": {"v": "C"}, "c2": {"v": "C"}}   # n1 : non revu
    def defauts(sel):
        d, e = set(), [x["empreinte"] for x in sel(R, V)]
        if "n1" in e or sel([R[1]], V): d.add("non revu")
        if {"c1", "c2"} & set(e) or sel([R[3], R[5]], V): d.add("C")
        if [x for x in e if x in ("a1", "a2", "b1")] != ["a1", "a2", "b1"]: d.add("ordre")
        return d
    niv = lambda x, V: V.get(x["empreinte"], {}).get("v")
    faux = {"non revu": lambda R, V: [dict(x, v=niv(x, V)) for x in R if niv(x, V) != "C"][:3],
            "C": lambda R, V: [dict(x, v=niv(x, V)) for x in R if niv(x, V)][:3],
            "ordre": lambda R, V: [dict(x, v=niv(x, V)) for x in R if niv(x, V) in ("A", "B")][:3]}
    vus = [k for k, f in faux.items() if k in defauts(f)]
    d = defauts(RS.selection)
    verifie(f"R13 sélection des extraits (revue_spp.selection) : un extrait non revu ne s'affiche jamais, un extrait revu C non plus, A avant B ; "
            f"cas faux vus : {', '.join(vus)}", not d and len(vus) == len(faux), f"défauts {sorted(d)}, cas faux vus {vus}")


# Rattachement Services Publics+ du Guichet des formalités des entreprises (décision de l'éditeur du 11 décembre 2026) : la
# démarche nommée « Formalités des entreprises (création, modification, cessation) » va à SP-R61572 seulement, jamais aux deux
# autres fiches du portail commun procedures.inpi.fr (e-Soleau, Portail e-procédures).
GFE = {"spp": "Formalités des entreprises (création, modification, cessation)", "id": "SP-R61572", "exclues": ("SP-R60526", "SP-R71475")}


def controles_gfe(ix, table, spp, ret=None, susp=None):
    """Erreurs du rattachement GFE : table (spp_rattachement.json), index (champ spp), démarche nommée de qualite.json et, si
    la cible est suspendue (retours_spp_suspendus.json), retours_spp.json : aucun extrait pour la fiche, cible gardée pour la revue."""
    err, par = [], {r["id"]: r for r in ix}
    k = "d:" + " ".join(GFE["spp"].split()).casefold()
    if ret is not None and susp is not None and k in susp:
        if GFE["id"] in ret.get("fiches", {}) or k in ret.get("cibles", {}): err.append("extraits suspendus, mais la fiche a des extraits dans retours_spp.json")
        if k not in ret.get("cibles_affichees", []) or k not in ret.get("cibles_suspendues", []): err.append("cible suspendue absente de cibles_affichees ou de cibles_suspendues")
    lignes = [t for t in table if t["spp"] == GFE["spp"]]
    if [t["id"] for t in lignes] != [GFE["id"]]: err.append(f"table : {[t['id'] for t in lignes]} au lieu de [{GFE['id']}]")
    if any(t["id"] in GFE["exclues"] for t in table): err.append("table : e-Soleau ou e-procédures rattachée")
    v = spp.get(" ".join(GFE["spp"].split()).casefold())
    r = par.get(GFE["id"])
    if not v: err.append("démarche nommée absente de qualite.json")
    elif not r or r.get("spp") != [v["n"], v["neg"], v["motifs"], ""]: err.append(f"{GFE['id']} : spp {r and r.get('spp')} au lieu de {[v['n'], v['neg'], v['motifs'], '']}")
    err += [f"{i} porte spp" for i in GFE["exclues"] if (par.get(i) or {}).get("spp")]
    return err


def guichet_formalites(ix):
    import copy, suspensions_spp as SU
    table = json.loads((D / "spp_rattachement.json").read_text(encoding="utf-8"))["rattachements"]
    spp = json.loads((D / "qualite.json").read_text(encoding="utf-8"))["spp"]["demarche"]
    ret = json.loads((D / "retours_spp.json").read_text(encoding="utf-8"))
    susp = SU.charger()
    err = controles_gfe(ix, table, spp, ret, susp)
    r = next((x for x in ix if x["id"] == GFE["id"]), {})
    verifie(f"GF1 Guichet des formalités des entreprises : {GFE['id']} porte la vigilance de « {GFE['spp'][:26]}… » ({(r.get('spp') or ['?'])[0]} retours), seule ; "
            f"e-Soleau et Portail e-procédures sans vigilance ; si la cible est suspendue (retours_spp_suspendus.json), aucun extrait dans retours_spp.json", not err, " ; ".join(err))
    k = "d:" + " ".join(GFE["spp"].split()).casefold()
    # Base des cas faux de suspension : l'état réel si la cible est suspendue ; sinon (suspension levée le 14 décembre 2026)
    # une suspension remise pour le test, appliquée par suspensions_spp.appliquer, qui doit d'abord passer sans erreur.
    ligne = {"cible": k, "fiches": [GFE["id"]], "date": "2026-12-11", "decide": "test", "raison": "cas faux du test"}
    ret_s, susp_s = (ret, susp) if k in susp else (SU.appliquer(ret, dict(susp, **{k: ligne}))[0], dict(susp, **{k: ligne}))
    base_ok = not controles_gfe(ix, table, spp, ret_s, susp_s)
    def faux(f, suspendu=False):
        q, t = [dict(x) for x in ix], copy.deepcopy(table)
        rt, su = (copy.deepcopy(ret_s), copy.deepcopy(susp_s)) if suspendu else (copy.deepcopy(ret), copy.deepcopy(susp))
        f(q, t, rt, su); return bool(controles_gfe(q, t, spp, rt, su))
    un = lambda q, i: next(x for x in q if x["id"] == i)
    vu = {"spp retiré": faux(lambda q, t, rt, su: un(q, GFE["id"]).pop("spp")),
          "e-Soleau avec spp": faux(lambda q, t, rt, su: un(q, "SP-R60526").__setitem__("spp", un(q, GFE["id"])["spp"])),
          "e-procédures rattachée": faux(lambda q, t, rt, su: t.append({"spp": GFE["spp"], "id": "SP-R71475", "titre": "Portail e-procédures", "raison": "x"})),
          "rattachement retiré de la table": faux(lambda q, t, rt, su: t.__setitem__(slice(None), [x for x in t if x["id"] != GFE["id"]])),
          "chiffres faux": faux(lambda q, t, rt, su: un(q, GFE["id"]).__setitem__("spp", [1, 1, [], ""])),
          "extrait sous une cible suspendue": base_ok and faux(lambda q, t, rt, su: rt["fiches"].__setitem__(GFE["id"], k), True),
          "cible suspendue retirée de la revue": base_ok and faux(lambda q, t, rt, su: rt.__setitem__("cibles_affichees", [c for c in rt["cibles_affichees"] if c != k]), True)}
    verifie(f"GF2 cas faux du rattachement vus : {', '.join(x for x, v in vu.items() if v)}", all(vu.values()), ", ".join(x for x, v in vu.items() if not v))
    # GF3 suspension (suspensions_spp.appliquer) : chaque ligne du fichier est complète et désigne une cible affichée. Suspension
    # de SP-R61572 levée le 14 décembre 2026 (revue du lot_01) : la fiche a ses extraits. Cas faux : suspension remise → aucun
    # extrait sous SP-R61572, empreintes notées dans « cibles_suspendues », les autres cibles gardent les leurs ; cible inconnue → alerte.
    lignes = json.loads(SU.FICHIER.read_text(encoding="utf-8"))["suspensions"]
    incompletes = [x.get("cible") for x in lignes if not all(x.get(c) for c in ("cible", "date", "decide", "raison"))]
    _, al = SU.appliquer(ret, susp)
    _, al_faux = SU.appliquer(ret, dict(susp, **{"d:démarche qui n'existe pas": {}}))
    if k in susp:   # suspendue : GF1 vérifie déjà qu'aucun extrait n'est affiché
        etat, leve_ok, remise_ok, autres = "suspendue", True, True, True
    else:
        ex = [e["empreinte"] for e in ret.get("cibles", {}).get(k, {}).get("extraits", [])]
        leve_ok = ret.get("fiches", {}).get(GFE["id"]) == k and bool(ex)
        garde, _ = SU.appliquer(ret, {k: ligne})
        remise_ok = k not in garde["cibles"] and GFE["id"] not in garde["fiches"] and garde["cibles_suspendues"].get(k) == ex
        autres = all(garde["cibles"].get(c) == v for c, v in ret["cibles"].items() if c != k) and all(garde["fiches"].get(i) == c for i, c in ret["fiches"].items() if c != k)
        etat = f"levée, {len(ex)} extrait(s) sous {GFE['id']}"
    ok = not incompletes and not al and leve_ok and remise_ok and autres and len(al_faux) == 1
    verifie(f"GF3 suspension des extraits : {len(lignes)} cible(s) suspendue(s), chacune affichée, datée, avec raison et décision ; {GFE['id']} : {etat} ; "
            "cas faux : suspension remise → aucun extrait sous la fiche, les autres cibles gardent les leurs ; cible inconnue → alerte",
            ok, f"incomplètes {incompletes}, alertes {al}, levée {leve_ok}, remise {remise_ok}, autres {autres}, alerte du cas faux {al_faux}")


def points_numeriques():
    import copy
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from services import BOITES
    P = json.loads((D / "points_numeriques_prefectures.json").read_text(encoding="utf-8"))
    pref = {p["dep"] for p in json.loads((D / "prefectures.json").read_text(encoding="utf-8"))["prefectures"]}
    co = json.loads((D / "communes.json").read_text(encoding="utf-8")); deps = {r[co["champs"].index("departement")] for r in co["communes"]}
    err = controles_pan(P, pref, deps, BOITES)
    verifie(f"P1 points d'accueil numériques ({len(P['lieux'])} lieux, liste du {P.get('date')}, licence {P.get('licence')}) : champs attendus, ni horaires, ni lien, ni contact", not err["P1"], " ; ".join(err["P1"]))
    verifie(f"P2 chaque lieu : département de communes.json, type connu, objet réservé si et seulement si la liste dit « uniquement » ({sum(1 for l in P['lieux'] if l[P['champs'].index('objet')])} lieux « permis_carte_grise »), point dans le territoire de son département", not err["P2"], " ; ".join(err["P2"][:5]))
    verifie(f"P3 cohérence avec prefectures.json ({len(pref)} préfectures) : un lieu de type préfecture par département de la liste ; absents relevés par l'audit seulement ({' ; '.join(PAN_ABSENTS.values())})",
            not err["P3"], " ; ".join(err["P3"]))
    verifie("P4 aucun doublon (même point à 10 m près, même adresse)", not err["P4"], " ; ".join(err["P4"][:5]))
    K = {c: i for i, c in enumerate(P["champs"])}
    def faux(regle, f):
        q = copy.deepcopy(P); f(q); return bool(controles_pan(q, pref, deps, BOITES)[regle])
    vu = {"horaires réintroduits": faux("P1", lambda q: q.__setitem__("champs", q["champs"] + ["horaires"])),
          "lien dans un lieu": faux("P1", lambda q: q["lieux"][0].__setitem__(K["adresse"], "voir https://www.ain.gouv.fr/")),
          "objet réservé effacé": faux("P2", lambda q: [l.__setitem__(K["objet"], "") for l in q["lieux"] if l[K["objet"]]]),
          "objet inconnu": faux("P2", lambda q: q["lieux"][0].__setitem__(K["objet"], "etrangers")),
          "point hors du territoire": faux("P2", lambda q: q["lieux"][0].__setitem__(K["lat"], 14.6)),
          "préfecture manquante": faux("P3", lambda q: q.__setitem__("lieux", [l for l in q["lieux"] if not (l[K["dep"]] == "01" and l[K["type"]] == "prefecture")])),
          "département retiré": faux("P3", lambda q: q.__setitem__("lieux", [l for l in q["lieux"] if l[K["dep"]] != "01"])),
          "doublon": faux("P4", lambda q: q["lieux"].append(list(q["lieux"][0])))}
    verifie(f"P5 cas faux des points d'accueil numériques vus : {', '.join(k for k, v in vu.items() if v)}", all(vu.values()), ", ".join(k for k, v in vu.items() if not v))


if __name__ == "__main__":
    main()
