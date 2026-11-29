#!/usr/bin/env python3
"""Prépare le niveau 2 (« Avant de commencer ») de chaque démarche : donnees/assistant/details_dn/<nn>.json et details_sp.json.

    python3 scripts/assistant/details_demarches.py [--carto ~/Documents/cartographie]

Démarche Numérique (details_dn, un fichier par reste du numéro divisé par 100, chargé seulement quand il sert) :
- description complète, cadre juridique (cadreJuridiqueURL), DPO (dpoURL : courriel ou lien), notice (noticeURL, ou
  notice jointe : la page de la démarche, ses liens de téléchargement expirant), site (siteWebURL, sauf s'il pointe vers
  Démarche Numérique elle-même), liste exacte des pièces jointes demandées : descriptif ouvert (extraire_champs.py,
  <carto>/assistant/details_export.jsonl) ; les liens sont repris tels que déclarés, sans être vérifiés ni filtrés ;
- durée de remplissage et public visé (« À qui s'adresse la démarche ? ») : page publique de la démarche (cache de
  contacts_demarches.py) ; sans durée sur la page, la durée calculée selon l'algorithme de la plateforme.
Service-public.gouv.fr (details_sp) : références juridiques de la fiche (« sources_legifrance » de l'export DILA) ; un service
en ligne (R…) prend celles de la fiche la plus précise qui le cite.

Les adresses électroniques et numéros de téléphone d'une description ou du public visé sont masqués (retirer_contacts.py) ;
le contact du service est ailleurs (contacts_dn). Le DPO n'est pas masqué : c'est le contact déclaré pour la démarche.
"""
import argparse, json, os, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
sys.path.insert(0, str(RACINE / "scripts"))
from retirer_contacts import masquer, masquer_tel  # noqa: E402
CHAMPS = ["description", "cible", "duree_min", "duree_source", "cadre", "dpo", "notice", "site", "pieces"]


def propre(t):
    t = re.sub(r"<br\s*/?>|</p>", "\n", t or "", flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = "\n".join(" ".join(l.split()) for l in t.splitlines())
    return masquer_tel(masquer(re.sub(r"\n{3,}", "\n\n", t).strip()))


def lien_dpo(d):
    d = (d or "").strip()
    if re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", d, re.I): return "mailto:" + d
    return d if d.startswith(("http://", "https://", "mailto:")) else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--cache", default=None, help="cache de contacts_demarches.py (défaut : <carto>/assistant/contacts_dn_cache.jsonl)")
    a = ap.parse_args()
    ix = json.load(open(D / "index.json", encoding="utf-8"))
    dn = {x["id"] for x in ix if x["k"] == "dn"}
    pages = {}
    for l in open(a.cache or os.path.join(a.carto, "assistant", "contacts_dn_cache.jsonl"), encoding="utf-8"):
        x = json.loads(l)
        if x.get("duree") is not None or x.get("cible"): pages[x["id"]] = x
    parts, n_page, n_calc = {}, 0, 0
    for l in open(os.path.join(a.carto, "assistant", "details_export.jsonl"), encoding="utf-8"):
        num, d = json.loads(l); i = f"DN-{num}"
        if i not in dn: continue
        p = pages.get(i, {})
        if p.get("duree") is not None: duree, src = p["duree"], "page"; n_page += 1
        else: duree, src = max(1, round(d["duree_s"] / 60)) if d["duree_s"] else None, "calcul"; n_calc += bool(duree)
        site = d["site"] if d["site"].startswith(("http://", "https://")) and not re.search(r"(?i)^https?://(www\.)?(demarche\.numerique\.gouv\.fr|demarches-simplifiees\.fr)(/|$)", d["site"]) else ""
        notice = d["notice_url"] if d["notice_url"].startswith(("http://", "https://")) else (d["url"] if d["notice"] else "")
        parts.setdefault(f"{num % 100:02d}", {})[i] = [propre(d["description"]), propre(p.get("cible", "")), duree, src if duree else "",
                                                      d["cadre"] if d["cadre"].startswith(("http://", "https://")) else "", lien_dpo(d["dpo"]), notice, site,
                                                      [masquer_tel(masquer(x)) for x in d["pieces"] if x.strip()]]
    (D / "details_dn").mkdir(exist_ok=True)
    for k in range(100):
        n = f"{k:02d}"
        (D / "details_dn" / f"{n}.json").write_text(json.dumps({"source": "Descriptif des démarches publiées (data.gouv.fr) ; page publique de chaque démarche (durée, public visé)",
            "champs": CHAMPS, "demarches": dict(sorted(parts.get(n, {}).items()))}, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    # Service-public.gouv.fr : références juridiques de la fiche.
    sp = {x["id"] for x in ix if x["k"] == "sp"}
    cadre = {}
    for l in open(os.path.join(a.carto, "dila", "dila_fiches.jsonl"), encoding="utf-8"):
        f = json.loads(l); i = "SP-" + (f.get("fiche_id") or "")
        u = [x.strip() for x in (f.get("sources_legifrance") or "").split(",") if x.strip().startswith(("http://", "https://"))]
        if i in sp and u: cadre[i] = u[:3]
    # Un service en ligne (R…) prend les références de la fiche la plus précise qui le cite (celle qui cite le moins de ressources).
    citants = {}
    for r in ix:
        if r["id"] in cadre:
            for x in r.get("res", []): citants.setdefault(x, []).append(r)
    for x, l in citants.items():
        if x not in cadre: cadre[x] = cadre[sorted(l, key=lambda f: (len(f.get("res", [])), f["id"]))[0]["id"]]
    (D / "details_sp.json").write_text(json.dumps({"source": "Fiches service-public.gouv.fr (DILA) : références juridiques", "cadre": dict(sorted(cadre.items()))},
                                                  ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    n = sum(len(v) for v in parts.values())
    print(f"{n} démarches DN (durée : {n_page} lue sur la page, {n_calc} calculée) ; {len(cadre)} fiches avec références juridiques")


if __name__ == "__main__":
    main()
