#!/usr/bin/env python3
"""Régimes d'accompagnement : champ « rg » de l'index (décisions de l'éditeur du 10 décembre 2026).

« rg » est parcimonieux, comme « dl » : il n'existe que pour les démarches d'un régime particulier, et « Où aller » ne
change que pour elles (ou_aller.js) :
- « etr » (étrangers) : ni France services ni lieu d'accompagnement au numérique ; les points d'accueil numériques de la
  préfecture du département (points_numeriques_prefectures.json, liste de 2019), le lien de la préfecture et le formulaire
  de contact de l'ANEF ;
- « asi » (asile) : ni France services, ni point d'accueil numérique, ni lieu d'accompagnement ; la préfecture seulement.
Toute autre démarche n'a pas de « rg » et s'affiche comme avant. Retour en arrière : retirer « rg » (relancer ce script
avec --retirer, ou reconstruire l'index).

Règle (deux conditions, puis les cas tranchés par l'éditeur) :
1. démarche de préfecture : démarche en ligne dont le service est de famille « préfecture », « préfecture (région) » ou
   administration centrale de l'Intérieur (services_dn.json, champ « sv »), ou dont l'organisme ou le titre nomme une
   préfecture, une sous-préfecture ou un service de l'immigration, des étrangers ou du séjour ; fiche service-public : du
   thème « Étranger - Europe » ou de l'événement « je_suis_resident_etranger » (même règle pour les questions-réponses) ;
2. objet : le séjour d'un étranger en France. Le titre est lu par les règles de REGLES, dans l'ordre ; la première qui
   s'applique donne la décision et son motif. Une démarche en ligne du service des étrangers d'une préfecture que rien ne
   précise (événement « résident étranger ») est « etr ».
Candidats : mot-clé dans le titre ou l'organisme, événement « je_suis_resident_etranger », thème « Étranger - Europe », ou
démarche de préfecture dont le titre parle de séjour.

    python3 scripts/assistant/regimes.py                 # écrit « rg » dans donnees/assistant/index.json
    python3 scripts/assistant/regimes.py --check         # code 1 si « rg » de l'index diffère du recalcul
    python3 scripts/assistant/regimes.py --audit F.csv   # une ligne par candidat : décision et motif (rien n'est écrit dans l'index)
    python3 scripts/assistant/regimes.py --retirer       # retire « rg » de l'index (retour en arrière)
"""
import csv, json, re, sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
I = re.I
MOT = re.compile(r"titre de s[ée]jour|carte de s[ée]jour|[ée]trangers?\b|naturalisation|regroupement familial|demande d.asile|\basile\b|\bvisa\b|r[ée]c[ée]piss[ée]|\bOFII\b|\bANEF\b|immigration|nationalit[ée] fran[çc]aise|apatride|r[ée]fugi[ée]|document de circulation|passeport talent|travailleur [ée]tranger|autorisation de travail", I)
PREF_ORG = re.compile(r"pr[ée]f(ecture|et)|sous-pr[ée]fecture|migration|immigration|admission au s[ée]jour|bureau (du|des) s[ée]jour|[ée]trangers|\bDGEF\b|naturalisation", I)
FAMILLES_PREF = ("préfecture", "préfecture (région)", "administration centrale de l'Intérieur")
SEJOUR = (r"titre de s[ée]jour|titres de s[ée]jour|carte de s[ée]jour|cartes? de r[ée]sident|certificat de r[ée]sidence|r[ée]sident (de )?longue dur[ée]e|"
          r"r[ée]c[ée]piss[ée]|autorisation provisoire de s[ée]jour|\bAPS\b|attestation de prolongation d.instruction|admission (exceptionnelle )?au s[ée]jour|\bAES\b|"
          r"VLS.TS|visa (de )?long s[ée]jour|(visa|permis) vacances.travail|protection temporaire|passeport talent|\btalent\b|document de circulation|\bDCEM\b|titre d.identit[ée] r[ée]publicain|"
          r"changement de statut|remise des titres|d[ée]p[ôo]t de titre|s[ée]jour (des|d.un) [ée]tranger|droit au s[ée]jour|membre de famille de r[ée]fugi|[ée]tranger malade|"
          r"titre de voyage|document de voyage|jeune majeur|mineurs? scolaris|vie priv[ée]e (et )?famil|blocage ANEF|\bANEF\b|carte (pluriannuelle|temporaire)|titre pour [ée]trangers|"
          r"bureau (des [ée]trangers|du s[ée]jour)|service (des |de l.)?(immigration|[ée]trangers)|rendez-vous [ée]trangers|point d.accueil num[ée]rique")
# Point d'accueil numérique (décision du 11 décembre 2026) : toute démarche en ligne d'une préfecture dont le TITRE (« accueil
# numérique », « PAN » en majuscules, mot entier) ou le SLUG (champ « u » : « pan » entre tirets, « accueil-numerique ») nomme
# un point d'accueil numérique est « etr », avant les autres règles. Une démarche qui n'est pas de préfecture n'entre pas.
PAN_TITRE = re.compile(r"accueil num[ée]rique", I)
PAN_SIGLE = re.compile(r"\bPAN\b")
PAN_SLUG = re.compile(r"(?:^|[-_/])pan(?:[-_/]|$)|accueil-num[ée]rique", I)
def nomme_pan(x):
    t, u = x.get("t") or "", x.get("u") or ""
    return x.get("k") == "dn" and bool(PAN_TITRE.search(t) or PAN_SIGLE.search(t) or PAN_SLUG.search(u))
MOTIF_PAN = "point d'accueil numérique nommé par le titre ou le slug d'une démarche de préfecture (décision du 11 décembre 2026)"
# (décision, motif, motif de reconnaissance dans le titre) ; décision : « etr », « asi », ou « » (aucun régime)
REGLES = [
    ("", "destinée aux associations, collectivités, partenaires ou aux services eux-mêmes (appel à projets, subvention, concertation, comité, outil interne, hébergeur)",
     r"appel [àa] projets?|appel [àa] candidature|subvention|concertation|comit[ée]|\bCTAI\b|point d.[ée]tape|pacte sur la migration|plugin|intelligence artificielle|organismes ?/ ?administrations|authentification des titres|structure d.h[ée]bergement|frais irr[ée]p[ée]tibles"),
    ("", "autorisation de travail demandée par l'employeur, ou vérification préalable à l'embauche",
     r"v[ée]rification pr[ée]alable|embauche|employeur|main.d.(oe|œ)uvre|^(?!.*s[ée]jour).*autorisation de travail"),
    ("", "permis de conduire (échange de permis étranger : régime ANTS, PR suivante)", r"permis de conduire"),
    ("asi", "asile : ni France services, ni point d'accueil numérique, ni lieu d'accompagnement ; la préfecture seulement",
     r"demande d.asile|demandeurs? d.asile|\bDublin\b|\bGUDA\b|section asile|service asile|\bADA\b|asile ?/ ?s[ée]jour|- asile|asile -"),
    ("", "certificat de nationalité : tribunal judiciaire, pas la préfecture", r"certificat de nationalit"),
    ("", "service national, document de voyage collectif (sorties scolaires) : pas le séjour", r"service national|voyage collectif"),
    ("", "OFII (intégration, retour) : pas une démarche de préfecture", r"\bOFII\b|contrat d.int[ée]gration|\bCIR\b|aide au retour"),
    ("", "installation dans un autre pays : pas le séjour en France", r"ailleurs en europe|dans un autre pays"),
    ("etr", "Brexit / accord de retrait", r"brexit|accord de retrait|article 50"),
    ("etr", "naturalisation ou accès à la nationalité française", r"naturalis|nationalit[ée] fran[çc]aise|d[ée]claration de nationalit|droit d.option"),
    ("etr", "regroupement familial", r"regroupement familial"),
    ("etr", "titre de séjour (toutes familles), renouvellement, duplicata, récépissé, carte de résident, APS, protection temporaire, VLS-TS, document de circulation ou de voyage, service des étrangers", SEJOUR),
    ("etr", "prolongation d'un visa de court séjour en préfecture (décision du 10 décembre 2026)",
     r"prolongation.{0,30}visa|visa retour|\bvisa\s*C\b.{0,60}prolongation"),   # « VISA C … prolongation de séjour » (DN-30012)
    ("", "visa hors séjour en France (visa Schengen au consulat, visa d'exploitation, French Tech Visa…)", r"\bvisa\b|investment|investissement"),
    ("", "diplôme, scolarité, études : pas du séjour", r"dipl[ôo]me|[ée]l[èe]ve|scolari|CPGE|inscription|candidat|stage|baccalaur|universit|[ée]cole|lyc[ée]e|coll[èe]ge|rectorat"),
    ("", "à l'étranger (Français hors de France, voyage, actes, facture) : pas le séjour d'un étranger en France",
     r"l.[ée]tranger|un fran[çc]ais|voyager|se rendre (en|au)|consulat|facture|client [ée]tranger|exportation|import"),
    ("", "citoyen européen (hors Brexit) : pas de titre de séjour obligatoire", r"europ[ée]en|citoyen de l.union|\bUE\b"),
]
REGLES = [(d, m, re.compile(p, I)) for d, m, p in REGLES]
SEJOUR_C = re.compile(SEJOUR + r"|naturalis|regroupement familial|brexit|article 50|accord de retrait", I)
VALEURS = ("etr", "asi")


def charger():
    ix = json.loads((D / "index.json").read_text(encoding="utf-8"))
    S = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
    return ix, S


def classer(ix, S):
    """[(enregistrement, décision « etr » | « asi » | « », motif, entrée, préfecture)] pour chaque candidat."""
    fam = lambda x: S["familles"][S["services"][int(x["sv"])][3]] if x.get("sv") not in (None, "") else ""
    out = []
    for x in ix:
        if x.get("k") not in ("dn", "sp"): continue
        t, org, th, ev = x.get("t") or "", x.get("o") or "", x.get("th") or "", x.get("ev") or ""
        f = fam(x) if x["k"] == "dn" else ""
        mot = bool(MOT.search(t) or MOT.search(org))
        sejour_pref = f in FAMILLES_PREF[:2] and bool(SEJOUR_C.search(t))
        pan = nomme_pan(x)
        if not (mot or ev == "je_suis_resident_etranger" or th == "Étranger - Europe" or sejour_pref or pan): continue
        entree = "point d'accueil numérique" if pan else "mot-clé" if mot else "événement" if ev == "je_suis_resident_etranger" else "thème" if th == "Étranger - Europe" else "préfecture + séjour"
        pref = (f in FAMILLES_PREF or bool(PREF_ORG.search(org)) or bool(re.search(r"^\s*(PR[EÉ]F|sous-pr[ée]f)", t, I))) if x["k"] == "dn" \
            else (th == "Étranger - Europe" or ev == "je_suis_resident_etranger")
        dec, motif = ("etr", MOTIF_PAN) if pan else (None, None)
        for d, m, p in ([] if pan else REGLES):
            if p.search(t): dec, motif = d, m; break
        if dec is None and x["k"] == "dn" and pref and ev == "je_suis_resident_etranger":
            dec, motif = "etr", "service des étrangers d'une préfecture, objet non précisé dans le titre (événement « résident étranger »)"
        if dec is None: dec, motif = "", "objet autre que le séjour d'un étranger en France (aucune règle d'inclusion)"
        if dec and not pref:
            dec, motif = "", ("objet de séjour ou d'asile, mais pas une démarche de préfecture (service : " + (f or "inconnu") + ")" if x["k"] == "dn"
                              else "fiche hors du thème « Étranger - Europe » et de l'événement « résident étranger »")
        out.append((x, dec, motif, entree, pref))
    return out


def valeurs(ix, S):
    return {x["id"]: d for x, d, *_ in classer(ix, S) if d}


def ecrire(ix, rg):
    for r in ix:
        r.pop("rg", None)
        if r.get("id") in rg: r["rg"] = rg[r["id"]]
    chemin = D / "index.json"; tmp = chemin.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as o:   # même forme que build_index.py et services_dn.py
        o.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in ix) + "\n]\n")
    tmp.replace(chemin)


def main():
    ix, S = charger()
    if "--retirer" in sys.argv:
        ecrire(ix, {}); print("index.json : champ rg retiré."); return 0
    if "--audit" in sys.argv:
        f = Path(sys.argv[sys.argv.index("--audit") + 1]).expanduser()
        lignes = [{"id": x["id"], "source": x["k"], "titre": x.get("t") or "", "organisme": x.get("o") or "", "theme": x.get("th") or "", "evenement": x.get("ev") or "",
                   "entree": e, "prefecture": "oui" if p else "non", "rg": d, "motif": m} for x, d, m, e, p in classer(ix, S)]
        lignes.sort(key=lambda l: (l["rg"] or "~", l["source"], l["id"]))
        with open(f, "w", newline="", encoding="utf-8") as o:
            w = csv.DictWriter(o, fieldnames=list(lignes[0])); w.writeheader(); w.writerows(lignes)
        c = Counter(l["source"] + " " + (l["rg"] or "aucun") for l in lignes)
        print(f"{f} : {len(lignes)} candidats ; " + ", ".join(f"{k} {v}" for k, v in sorted(c.items()))); return 0
    rg = valeurs(ix, S)
    if "--check" in sys.argv:
        actuel = {r["id"]: r["rg"] for r in ix if "rg" in r}
        diff = sorted(set(actuel.items()) ^ set(rg.items()))
        print("Régimes (rg) : à jour." if not diff else f"Régimes (rg) : {len(diff)} écart(s) avec le recalcul, ex. {diff[:4]} (lancer scripts/assistant/regimes.py)")
        return 1 if diff else 0
    ecrire(ix, rg)
    c = Counter(rg.values())
    print(f"index.json : rg écrit pour {len(rg)} démarches (" + ", ".join(f"{k} {c[k]}" for k in VALEURS) + ")")
    return 0


if __name__ == "__main__":
    sys.exit(main())
