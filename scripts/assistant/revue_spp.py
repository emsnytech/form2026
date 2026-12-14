#!/usr/bin/env python3
"""Revue d'identifiabilité des extraits de Services Publics+ (consigne du 3 décembre 2026, PR 132).

    python3 scripts/assistant/revue_spp.py lots [--taille 40]     # prépare les lots de candidats à revoir (hors dépôt)
    python3 scripts/assistant/revue_spp.py verdicts <fichier.json>  # verse des verdicts dans retours_spp_revue.json
        (format de Claude Code : {empreinte: {v, raison}} ; ou fichier de l'éditeur : {lot, revu_le, verdicts: [{empreinte,
        verdict}]}, lot et date gardés au journal « revues » : empreintes et niveaux, sans texte)
    python3 scripts/assistant/revue_spp.py etat                    # où en est la revue, par catégorie de cible

Deux couches : le filtre automatique de qualite.py (texte_publiable) constitue le réservoir de candidats ; chaque candidat qui
pourrait s'afficher est ensuite revu (Claude Code, par lots, dans la session de mise à jour ; aucun appel d'API depuis ce script).
Un texte non revu ne s'affiche jamais. Verdicts :
  A  rien d'identifiant ;
  B  acceptable avec réserve : un détail isolé non identifiant ;
  C  écarté : combinaison d'indices, ou détail rare (et tout extrait signalé par un usager : retrait).
On ne modifie jamais un texte : il est gardé tel quel (tronqué à 280 caractères) ou écarté.

Ordre de revue : pour chaque cible affichée (retours_spp.json, clé « fiches », écrite par build_index.py), les candidats du
réservoir du plus récent au plus ancien (15, puis 30 s'il y a moins de trois A), jusqu'à trois A connus ou en attente. Les
candidats plus anciens que le troisième A ne changeraient pas le choix : ils ne sont revus que si un A manque. Un texte déjà jugé
n'est jamais rejugé. Après chaque versement de verdicts, relancer build_index.py, puis « lots » jusqu'à « rien à revoir ».

Fichiers : candidats et lots HORS DÉPÔT (~/Documents/cartographie/qualite_spp/<export>/) ; verdicts dans
donnees/assistant/retours_spp_revue.json : empreinte (SHA-256 tronqué du texte nettoyé) → {v, raison}. Ni texte ni fragment de
texte : la raison est une phrase générale, de moins de 160 caractères, sans guillemets.
"""
import argparse, collections, glob, json, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]; D = RACINE / "donnees" / "assistant"
REVUE = D / "retours_spp_revue.json"
CARTO = Path.home() / "Documents" / "cartographie"
QUESTION = ("Ce texte, tel qu'il sera affiché, permettrait-il à une personne qui connaît l'usager (famille, voisin, employeur, collègue) "
            "de le reconnaître, lui ou un proche, directement ou en recoupant les détails ?")
NIVEAUX = {"A": "rien d'identifiant : plainte générale sur un délai, une explication, une joignabilité, sans événement de vie daté, sans lieu précis, sans tiers",
           "B": "acceptable avec réserve : un détail isolé non identifiant (un mois, un département, « mon enfant », un nom d'organisme), sans combinaison avec d'autres indices",
           "C": "écarté : combinaison d'indices, ou détail rare ; aussi tout extrait signalé par un usager (retrait)"}
RAISON_MAX = 160
# Règles de bascule en C précisées par l'éditeur le 3 décembre 2026 (contrôle de la revue), avec leur raison générique, sans
# citation : une date précise jointe à un tiers (enfant, parent, nourrice, employeur, locataire) ou à un lieu ; des montants
# précis joints à un statut ou à une situation ; un titre ou une distinction nominative publiée (médaille, arrêté, décret),
# recoupable avec l'acte publié. À appliquer aux nouveaux candidats comme aux B déjà jugés.
RAISONS_C = {"date_tiers_lieu": "date précise jointe à un tiers ou à un lieu",
             "montants_statut": "montants précis joints à un statut ou à une situation",
             "distinction": "distinction ou titre nominatif publié, recoupable avec l'acte",
             "tiers_situation": "proche ou tiers associé à une situation personnelle",
             "detail_rare": "détail rare permettant de reconnaître la personne"}

# Raison versée pour un verdict de l'éditeur (son fichier n'en porte pas) : phrase générale du niveau, jamais tirée du texte.
RAISON_EDITEUR = {"A": "revue de l'éditeur : rien d'identifiant", "B": "revue de l'éditeur : un détail isolé non identifiant, sans combinaison d'indices",
                  "C": "revue de l'éditeur : écarté, combinaison d'indices ou détail rare"}


def candidats():
    f = sorted(glob.glob(str(CARTO / "qualite_spp" / "*" / "candidats_spp.json")))
    if not f: sys.exit(f"ARRÊT : aucun candidats_spp.json dans {CARTO}/qualite_spp/ (lancer qualite.py sur l'export du jour)")
    return Path(f[-1]), json.loads(Path(f[-1]).read_text(encoding="utf-8"))


def revue():
    if REVUE.exists(): return json.loads(REVUE.read_text(encoding="utf-8"))
    return {"objet": "Verdicts de la revue d'identifiabilité des extraits Services Publics+ (consigne du 3 décembre 2026) : empreinte du texte "
                     "nettoyé (SHA-256, 16 caractères) → niveau et raison générale. Aucun texte ni fragment de texte. Écrit par "
                     "scripts/assistant/revue_spp.py ; lu par build_index.py.", "question": QUESTION, "niveaux": NIVEAUX, "verdicts": {}}


def categorie(k):
    if k.startswith(("ants:", "anef")): return "domaine"
    if k.startswith("d:"): return "démarche nommée"
    if k.startswith("p:") or k.startswith(("s:préfecture", "s:sous-préfecture")): return "préfecture"
    return "structure"


def a_revoir(C, V, affichees):
    """Candidats à revoir, par cible : du plus récent au plus ancien, jusqu'à trois A connus ou en attente (15, puis 30)."""
    out = collections.OrderedDict()
    for k in affichees:
        L = C["cibles"][k]["reservoir"]; a, att = 0, []
        for x in L[:30]:
            if a + len(att) >= 3: break
            v = V.get(x["empreinte"], {}).get("v")
            if v == "A": a += 1
            elif v is None: att.append(x)
        for x in att: out.setdefault(x["empreinte"], (k, x))
    return out


def selection(R, V, n=3):
    """Extraits affichés pour une cible (build_index.py) : parmi les candidats R (du plus récent au plus ancien), les A d'abord,
    puis les B, n au plus, chacun dans l'ordre de R ; jamais un C ni un texte non revu. L'ordre rendu est l'ordre d'affichage
    (décision du 14 décembre 2026 : un extrait A passe avant un extrait B)."""
    niv = lambda x: V.get(x["empreinte"], {}).get("v")
    return [dict(x, v=niv(x)) for x in ([x for x in R if niv(x) == "A"] + [x for x in R if niv(x) == "B"])[:n]]


def raison_valide(r, textes):
    """Phrase générale : moins de RAISON_MAX caractères, sans guillemets, sans suite de 4 mots d'un texte candidat."""
    if not r or len(r) >= RAISON_MAX or re.search(r"[«»\"“”]", r): return False
    mots = re.findall(r"\w+", r.lower())
    quads = {" ".join(mots[i:i + 4]) for i in range(len(mots) - 3)}
    return not any(q in t for q in quads for t in textes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["lots", "verdicts", "etat"]); ap.add_argument("fichier", nargs="?"); ap.add_argument("--taille", type=int, default=40)
    A = ap.parse_args()
    fc, C = candidats(); R = revue(); V = R["verdicts"]
    ret = json.loads((D / "retours_spp.json").read_text(encoding="utf-8"))
    affichees = ret.get("cibles_affichees") or sorted(set(ret.get("fiches", {}).values()))
    affichees = [k for k in affichees if k in C["cibles"]]
    if A.action == "lots":
        todo = a_revoir(C, V, affichees)
        dossier = fc.parent / "lots"; dossier.mkdir(exist_ok=True)
        for f in dossier.glob("lot_*.json"): f.unlink()
        items = list(todo.items())
        for n in range(0, len(items), A.taille):
            lot = [{"empreinte": e, "categorie": categorie(k), "portee": C["cibles"][k]["portee"], "texte": x["texte"]} for e, (k, x) in items[n:n + A.taille]]
            (dossier / f"lot_{n // A.taille + 1:02d}.json").write_text(json.dumps({"question": QUESTION, "niveaux": NIVEAUX, "candidats": lot}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(items)} candidats à revoir, en {-(-len(items) // A.taille)} lot(s) dans {dossier}" if items else "Rien à revoir : chaque cible affichée a trois A, ou un réservoir entièrement revu.")
    elif A.action == "verdicts":
        nv = json.loads(Path(A.fichier).read_text(encoding="utf-8")); journal = None
        if isinstance(nv.get("verdicts"), list):
            # Fichier de l'éditeur (revue A/B/C d'un lot, page_revue.py) : {lot, revu_le, verdicts: [{empreinte, verdict}]}, sans
            # texte ni raison. La raison versée est la phrase générale du niveau ; le lot et la date vont au journal « revues ».
            if not (nv.get("lot") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", nv.get("revu_le") or "")): sys.exit("ARRÊT : fichier de l'éditeur sans lot ni date de revue (revu_le AAAA-MM-JJ)")
            journal = {"lot": nv["lot"], "revu_le": nv["revu_le"], "revu_par": "éditeur", "verdicts": {x["empreinte"]: x.get("verdict") for x in nv["verdicts"]}}
            nv = {x["empreinte"]: {"v": x.get("verdict"), "raison": RAISON_EDITEUR.get(x.get("verdict"), "")} for x in nv["verdicts"]}
        textes = {x["empreinte"]: x["texte"].lower() for c in C["cibles"].values() for x in c["reservoir"]}
        erreurs = []
        for e, d in nv.items():
            if e not in textes: erreurs.append(f"{e} : empreinte inconnue des candidats")
            elif d.get("v") not in ("A", "B", "C"): erreurs.append(f"{e} : niveau {d.get('v')!r}")
            elif not raison_valide(d.get("raison", ""), [textes[e]]): erreurs.append(f"{e} : raison vide, trop longue, avec guillemets ou reprenant le texte")
            elif e in V and V[e]["v"] != d["v"] and not d.get("remplace"): erreurs.append(f"{e} : déjà jugé {V[e]['v']} (jamais rejugé, sauf signalement : « remplace »)")
        if erreurs: sys.exit("ARRÊT, aucun verdict versé :\n" + "\n".join(erreurs[:20]))
        for e, d in nv.items(): V[e] = {"v": d["v"], "raison": d["raison"]}
        R["verdicts"] = dict(sorted(V.items()))
        if journal:
            R["revues"] = [j for j in R.get("revues", []) if j["lot"] != journal["lot"]] + [journal]
        REVUE.write_text(json.dumps(R, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
        print(f"{len(nv)} verdicts versés ; {len(V)} au total ({dict(collections.Counter(v['v'] for v in V.values()))}). Relancer build_index.py.")
    else:
        todo = a_revoir(C, V, affichees)
        par = collections.defaultdict(collections.Counter)
        for k in affichees:
            for x in C["cibles"][k]["reservoir"][:30]:
                v = V.get(x["empreinte"], {}).get("v")
                if v: par[categorie(k)][v] += 1
        print(f"Candidats : {fc} ; cibles affichées : {len(affichees)} ; à revoir : {len(todo)}")
        for cat, c in sorted(par.items()): print(f"  {cat} : {dict(c)}")


if __name__ == "__main__":
    main()
