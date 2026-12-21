#!/usr/bin/env python3
"""Mise à jour du répertoire « Où faire sa démarche ? » : collecte, préparation, contrôles, dans l'ordre.

    python3 scripts/maj.py                        # les trois étages ; aucune écriture git (ni commit, ni push)
    python3 scripts/maj.py --etage collecte       # sources dues selon leur fréquence (--toutes pour forcer)
    python3 scripts/maj.py --etage preparation    # règles et fichiers lus par la page
    python3 scripts/maj.py --etage controles      # contrôles du dépôt et comparaison avec --ref (rapport Markdown)
    python3 scripts/maj.py --source justice       # une source, puis préparation et contrôles
    python3 scripts/maj.py --a-sec                # dit ce qui serait fait, n'exécute rien
    python3 scripts/maj.py --reconstruction       # preuve de reconstruction, AVANT toute mise à jour (voir plus bas)

Chef d'orchestre seulement : il appelle les scripts existants, dans l'ordre et avec les arguments de
donnees/assistant/sources.json, sans changer aucune règle. Voir scripts/assistant/MAJ.md.

- Collecte : une source est due quand sa date (lue dans le fichier qu'elle produit) a plus de sa fréquence. Les sources
  « manuel » (catalogue, Observatoire) et « actions » (compteur) sont signalées, jamais lancées. Une collecte qui échoue
  est signalée et la suite continue, avec les fichiers précédents.
- Préparation : toujours en entier ; s'arrête à la première erreur. Une étape marquée « alerte » dans sources.json voit ses
  lignes « ALERTE : … » reprises dans le rapport, sans blocage (codification des démarches nouvelles), avec les lignes
  indentées qui les suivent (liste des démarches nouvelles détectées comme tests, consigne du 7 décembre 2026).
- Contrôles : tous les contrôles de sources.json, puis scripts/compare_maj.py (seuils validés). Sort en erreur (1) si un
  contrôle échoue ou s'il y a un blocage ; rien n'est publié par ce script.

- Reconstruction (chantier « pérennité », 11 décembre 2026) : dans une copie de travail temporaire de HEAD (git worktree,
  jamais le dossier de l'éditeur), rejoue build_index.py, services_dn.py, regimes.py, lieux_departements.py et gisement_dila.py sur
  l'export qui a construit l'index (date_export de index_meta.json : <carto>/assistant/slim_AAAAMMJJ.jsonl ; fiches DILA de
  <carto>/dila/raw/ pour gisement_dila.py), puis compare index.json, index_meta.json, services_dn.json,
  voisins_departements.json, les fichiers par département et gisement_dila.json à ceux de HEAD (octets, sinon
  JSON hors clés de date). Code 1 s'ils diffèrent : la codification ne survivrait pas à la mise à jour ; s'arrêter et
  signaler ce qui diffère. Les autres sources hors dépôt de build_index.py (descriptions, champs, fiches DILA) ne sont pas
  datées : la lancer avant la collecte.
- Points d'accueil numériques (source « figée » de sources.json) : jamais collectés ; mise à jour sur décision de Philippe.

Chemins hors dépôt (sources volumineuses) : --carto (défaut ~/Documents/cartographie), --gabarit (défaut
<carto>/assistant/page.html), --observatoire (défaut : le fichier ODS de la dernière édition trouvé dans <carto> ou
~/Downloads).
"""
import argparse, datetime, glob, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "scripts"))
from compare_maj import date_source  # noqa: E402

UA = {"User-Agent": "form2026-repertoire"}
DESCRIPTIF = "https://www.data.gouv.fr/api/1/datasets/r/666211e9-6226-4fad-8d2f-5a4135f40e47"
ACTUALITES = "https://lecomarquage.service-public.gouv.fr/actu/3.5/part/zip/actualite-latest.zip"


def dire(*x):
    print(*x, flush=True)


def observatoire_recent(carto):
    l = glob.glob(os.path.join(carto, "observatoire-*-edition-*.ods")) + glob.glob(os.path.expanduser("~/Downloads/observatoire-*-edition-*.ods"))
    l = [f for f in l if not os.path.basename(f).startswith("~$")]
    num = lambda f: int((re.search(r"edition-(\d+)", f) or [0, 0])[1])
    return max(l, key=num) if l else ""


def slim_recent(carto):
    l = sorted(glob.glob(os.path.join(carto, "assistant", "slim_*.jsonl")))
    return l[-1] if l else ""


def alertes(etape, sortie):
    """Lignes « ALERTE : … » d'une étape, avec les lignes indentées qui les suivent (liste : démarches de test détectées),
    reprises en sous-liste du rapport."""
    out, bloc = [], False
    for l in sortie.splitlines():
        if l.startswith("ALERTE"): out.append(f"{etape} : {l.split(':', 1)[1].strip()}"); bloc = True
        elif bloc and l.startswith("  ") and l.strip(): out[-1] += "\n  - " + " — ".join(x for x in l.strip().split("\t") if x)
        else: bloc = False
    return out


class Maj:
    def __init__(self, a):
        self.a, self.S = a, json.loads((RACINE / "donnees" / "assistant" / "sources.json").read_text(encoding="utf-8"))
        self.erreurs, self.signalees, self.tmp, self.sortie = [], [], tempfile.mkdtemp(prefix="maj-"), ""
        self.subst = {"<carto>": a.carto, "<gabarit>": a.gabarit, "<observatoire>": a.observatoire or observatoire_recent(a.carto), "<tmp>": self.tmp}

    def commande(self, c):
        c = [self.subst.get(x, x) for x in c]
        c = [x.replace("<tmp>", self.tmp) for x in c]
        if "<slim>" in c: c[c.index("<slim>")] = slim_recent(self.a.carto)
        return c if c[0] in ("node", "python3") else ["python3", *c]

    def lancer(self, c, etape):
        dire(f"  $ {' '.join(c)}")
        if self.a.a_sec: return True
        t = time.time(); r = subprocess.run(c, cwd=RACINE, capture_output=True, text=True); self.sortie = r.stdout
        fin = (r.stdout.strip().splitlines() or [""])[-1][:160]
        dire(f"    {'ok' if r.returncode == 0 else 'ÉCHEC'} en {time.time() - t:.0f} s{' — ' + fin if fin else ''}")
        if r.returncode:   # lignes « ÉCHEC » du test d'abord (la sortie d'erreur d'un test Playwright est le journal du serveur)
            ech = "\n".join(l for l in r.stdout.splitlines() if l.startswith("ÉCHEC"))
            dire("    " + (ech[-1500:] or r.stderr.strip()[-600:] or r.stdout.strip()[-600:]).replace("\n", "\n    ")); self.erreurs.append(etape)
        return r.returncode == 0

    def due(self, s):
        f = self.S["frequences_jours"].get(s.get("frequence") or "")
        d = date_source(s["date"])
        if not f: return False, d, "à la demande"
        if not d: return True, d, "date introuvable"
        age = (datetime.date.today() - datetime.date.fromisoformat(d)).days
        return age >= f, d, f"{age} j / {f} j"

    # ---------- étages
    def collecte(self):
        dire("\n## Collecte")
        for s in self.S["collecte"]:
            if self.a.source and s["id"] != self.a.source: continue
            due, d, quoi = self.due(s)
            if s.get("figee"):
                dire(f"- {s['id']} : source figée ({d}), jamais collectée ; mise à jour sur décision de Philippe seulement"); continue
            if s["mode"] in ("manuel", "actions"):
                if due: self.signalees.append(f"{s['id']} ({s['mode']}) : dû ({quoi}, dernier relevé {d}) — {s.get('note', '')}")
                dire(f"- {s['id']} : {s['mode']}, {'DÛ' if due else 'à jour'} ({quoi})"); continue
            if not (due or self.a.toutes or self.a.source):
                dire(f"- {s['id']} : à jour ({quoi}, {d})"); continue
            dire(f"- {s['id']} : collecte ({quoi}, dernier relevé {d})")
            ok = getattr(self, "etape_" + s["id"])() if s.get("etapes") else self.lancer(self.commande(s["commande"]), s["id"])
            if not self.a.a_sec and not s.get("etapes"): self.signalees += alertes(s["id"], self.sortie)   # source distante : ALERTE, jamais d'arrêt
            if not ok: self.signalees.append(f"{s['id']} : collecte en échec, fichiers précédents gardés")

    def etape_descriptif_dn(self):
        jour = datetime.date.today().strftime("%Y%m%d")
        dossier = Path(self.a.carto) / "exports"; gz = dossier / f"{jour}-demarches.json.gz"
        dire(f"  téléchargement du descriptif → {gz}")
        if not self.a.a_sec:
            try:
                dossier.mkdir(exist_ok=True)
                if not gz.exists():
                    part = gz.with_suffix(".part")
                    with urllib.request.urlopen(urllib.request.Request(DESCRIPTIF, headers=UA), timeout=600) as r, open(part, "wb") as o:
                        while (b := r.read(1 << 20)): o.write(b)
                    part.rename(gz)
            except Exception as e:
                dire(f"    ÉCHEC du téléchargement : {e}"); return False
        slim = Path(self.a.carto) / "assistant" / f"slim_{jour}.jsonl"
        return (self.lancer(["python3", "scripts/assistant/extraire_slim.py", str(gz), str(slim)], "descriptif_dn")
                and self.lancer(["python3", "scripts/assistant/extraire_descriptions.py", str(gz), str(Path(self.a.carto) / "assistant" / "descriptions_publiees.jsonl")], "descriptif_dn")
                and self.lancer(["python3", "scripts/assistant/extraire_champs.py", str(gz), str(Path(self.a.carto) / "assistant" / "champs_export.jsonl"),
                                 str(Path(self.a.carto) / "assistant" / "details_export.jsonl")], "descriptif_dn"))

    def etape_dila(self):
        if not self.lancer(["python3", "scripts/assistant/maj_dila.py", "--carto", self.a.carto], "dila"): return False
        brut = Path(self.a.carto) / "dila" / "raw"; actu = brut / "actualite-latest.zip"
        dire(f"  téléchargement des actualités → {actu}")
        if not self.a.a_sec:
            try:
                with urllib.request.urlopen(urllib.request.Request(ACTUALITES, headers=UA), timeout=300) as r: actu.write_bytes(r.read())
            except Exception as e:
                dire(f"    ÉCHEC : {e} (actualite.py lancé sans les actualités)"); actu = None
        c = ["python3", "scripts/assistant/actualite.py", "--export", str(brut / "particuliers.zip")] + (["--actualites", str(actu)] if actu else [])
        return self.lancer(c, "dila")

    def preparation(self):
        dire("\n## Préparation")
        if not self.subst["<observatoire>"]: dire("  ARRÊT : fichier de l'Observatoire introuvable (--observatoire)"); self.erreurs.append("preparation"); return False
        for p in self.S["preparation"]:
            if not self.lancer(self.commande(p["commande"]), p["id"]):
                dire("  ARRÊT de la préparation."); return False
            if p.get("alerte"):   # alerte sans blocage, reprise dans le rapport (ex. codification : démarches sans public codé)
                self.signalees += alertes(p["id"], self.sortie)
        return True

    def controles(self):
        dire("\n## Contrôles")
        for c in self.S["controles"]: self.lancer(self.commande(c), "contrôle " + os.path.basename(c[1]))
        sortie = self.a.sortie or str(Path(self.a.carto) / "assistant" / "rapports" / f"maj_{datetime.date.today():%Y%m%d}.md")
        if not self.a.a_sec: Path(sortie).parent.mkdir(parents=True, exist_ok=True)
        dire(f"\n## Comparaison avec {self.a.ref} (rapport : {sortie})")
        c = ["python3", "scripts/compare_maj.py", "--ref", self.a.ref, "--sortie", sortie]
        if self.a.a_sec: dire(f"  $ {' '.join(c)}"); return
        r = subprocess.run(c, cwd=RACINE, capture_output=True, text=True)
        dire(r.stdout.rstrip())
        if r.returncode: self.erreurs.append("comparaison : blocage" if r.returncode == 1 else "comparaison en erreur : " + r.stderr[-300:])
        if self.signalees: Path(sortie).write_text(Path(sortie).read_text(encoding="utf-8") + "\n**Signalé par la collecte et la préparation**\n\n" + "\n".join(f"- {x}" for x in self.signalees) + "\n", encoding="utf-8")


RECONSTRUITS = ["donnees/assistant/index.json", "donnees/assistant/index_meta.json", "donnees/assistant/services_dn.json",
               "donnees/assistant/voisins_departements.json", "donnees/assistant/france_services", "donnees/assistant/mediation_numerique",
               "donnees/assistant/gisement_dila.json"]


def sans_dates(x):
    """JSON sans ses clés de date (date, date_*, genere*), à tout niveau des objets."""
    if isinstance(x, dict): return {k: sans_dates(v) for k, v in x.items() if not re.match(r"(date|genere)", k)}
    if isinstance(x, list): return [sans_dates(v) for v in x]
    return x


def ecarts_index(a, b):
    """Démarches et champs qui diffèrent entre deux index (liste de lignes)."""
    A, B = {r["id"]: r for r in a}, {r["id"]: r for r in b}
    out = [f"retirée : {i}" for i in sorted(set(A) - set(B))] + [f"ajoutée : {i}" for i in sorted(set(B) - set(A))]
    for i in sorted(set(A) & set(B)):
        ch = sorted(k for k in set(A[i]) | set(B[i]) if A[i].get(k) != B[i].get(k))
        if ch: out.append(f"{i} : " + ", ".join(f"{k} {json.dumps(A[i].get(k), ensure_ascii=False)[:40]} → {json.dumps(B[i].get(k), ensure_ascii=False)[:40]}" for k in ch))
    return out


def comparer_arbres(ref, neuf):
    """Fichiers de RECONSTRUITS qui diffèrent entre deux racines : [(chemin, détail)]."""
    out = []
    for c in RECONSTRUITS:
        pa, pb = ref / c, neuf / c
        fa = sorted(x.relative_to(ref).as_posix() for x in pa.rglob("*.json")) if pa.is_dir() else [c] if pa.exists() else []
        fb = sorted(x.relative_to(neuf).as_posix() for x in pb.rglob("*.json")) if pb.is_dir() else [c] if pb.exists() else []
        out += [(f, "absent de la reconstruction") for f in fa if f not in fb] + [(f, "en plus dans la reconstruction") for f in fb if f not in fa]
        for f in (f for f in fa if f in fb):
            xa, xb = (ref / f).read_bytes(), (neuf / f).read_bytes()
            if xa == xb: continue
            ja, jb = json.loads(xa), json.loads(xb)
            if sans_dates(ja) == sans_dates(jb): out.append((f, "dates seulement")); continue
            d = ecarts_index(ja, jb) if f.endswith("index.json") else []
            out.append((f, f"{len(d)} démarches diffèrent : " + " ; ".join(d[:20]) if d else "contenu différent"))
    return out


def reconstruction(a):
    """Preuve de reconstruction (voir l'en-tête). Rend le code de sortie."""
    meta = json.loads((RACINE / "donnees" / "assistant" / "index_meta.json").read_text(encoding="utf-8"))
    slim = Path(a.carto) / "assistant" / f"slim_{meta['date_export'].replace('-', '')}.jsonl"
    dire(f"# Preuve de reconstruction : export du {meta['date_export']} ({slim}), comparé à HEAD")
    if not slim.exists(): dire(f"ARRÊT : {slim} introuvable ; la reconstruction exige l'export qui a construit l'index."); return 1
    sale = subprocess.run(["git", "status", "--porcelain", "--", *RECONSTRUITS], cwd=RACINE, capture_output=True, text=True).stdout.strip()
    if sale: dire("Attention : fichiers modifiés et non commités (la comparaison se fait avec HEAD) :\n  " + sale.replace("\n", "\n  "))
    etapes = [["python3", "scripts/assistant/build_index.py", "--form", ".", "--carto", a.carto, "--slim", str(slim), "--out", "donnees/assistant/index.json"],
              ["python3", "scripts/assistant/services_dn.py", "--carto", a.carto, "--slim", str(slim)],
              ["python3", "scripts/assistant/regimes.py"],
              ["python3", "scripts/assistant/lieux_departements.py"],
              ["python3", "scripts/assistant/gisement_dila.py", "--carto", a.carto]]
    if a.a_sec:
        for c in etapes: dire(f"  $ {' '.join(c)}")
        return 0
    tmp = Path(tempfile.mkdtemp(prefix="reconstruction-")) / "depot"
    r = subprocess.run(["git", "worktree", "add", "--detach", str(tmp), "HEAD"], cwd=RACINE, capture_output=True, text=True)
    if r.returncode: dire("ARRÊT : git worktree add a échoué : " + r.stderr.strip()); return 1
    try:
        ref = Path(tempfile.mkdtemp(prefix="reconstruction-ref-"))
        for c in RECONSTRUITS:   # état de HEAD, avant de rejouer
            src = tmp / c
            if src.is_dir(): shutil.copytree(src, ref / c)
            elif src.exists(): (ref / c).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, ref / c)
        for c in etapes:
            dire(f"  $ {' '.join(c)}")
            t = time.time(); r = subprocess.run(c, cwd=tmp, capture_output=True, text=True)
            dire(f"    {'ok' if r.returncode == 0 else 'ÉCHEC'} en {time.time() - t:.0f} s")
            if r.returncode: dire("    " + (r.stderr.strip() or r.stdout.strip())[-800:].replace("\n", "\n    ")); return 1
        ecarts = comparer_arbres(ref, tmp)
        dates = [f for f, d in ecarts if d == "dates seulement"]; ecarts = [(f, d) for f, d in ecarts if d != "dates seulement"]
        autres = [l[3:] for l in subprocess.run(["git", "status", "--porcelain"], cwd=tmp, capture_output=True, text=True).stdout.splitlines()
                  if not any(l[3:].startswith(c) for c in RECONSTRUITS)]
        if autres: dire("Autres fichiers réécrits par la reconstruction (hors preuve) : " + ", ".join(autres[:20]))
        if ecarts:
            dire(f"\nNON IDENTIQUE : {len(ecarts)} fichier(s) diffèrent. S'arrêter et signaler à Philippe ce qui diffère :")
            for f, d in ecarts[:50]: dire(f"- {f} : {d}")
            return 1
        n = sum(1 for c in RECONSTRUITS for _ in ((ref / c).rglob("*.json") if (ref / c).is_dir() else [c] if (ref / c).exists() else []))
        dire(f"\nIDENTIQUE : {n} fichiers (index, méta, services, voisinage, fichiers par département, gisement DILA) reconstruits à l'identique"
             + (f", hors dates ({len(dates)} fichier(s) : {', '.join(dates)})." if dates else ", aux octets près."))
        return 0
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(tmp)], cwd=RACINE, capture_output=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--etage", choices=["collecte", "preparation", "controles"])
    ap.add_argument("--source", help="une source de sources.json (forcée), puis préparation et contrôles")
    ap.add_argument("--toutes", action="store_true", help="collecter toutes les sources locales, dues ou non")
    ap.add_argument("--a-sec", action="store_true", help="n'exécute rien, dit ce qui serait fait")
    ap.add_argument("--carto", default=os.path.expanduser("~/Documents/cartographie"))
    ap.add_argument("--gabarit", default=None)
    ap.add_argument("--observatoire", default=None)
    ap.add_argument("--ref", default="origin/main", help="référence de la comparaison (défaut : origin/main)")
    ap.add_argument("--sortie", help="rapport Markdown (défaut : <carto>/assistant/rapports/maj_AAAAMMJJ.md)")
    ap.add_argument("--reconstruction", action="store_true", help="preuve de reconstruction de l'index actuel depuis son export (avant toute mise à jour)")
    a = ap.parse_args()
    a.gabarit = a.gabarit or os.path.join(a.carto, "assistant", "page.html")
    if a.reconstruction: sys.exit(reconstruction(a))
    if a.source and a.source not in {s["id"] for s in json.loads((RACINE / "donnees" / "assistant" / "sources.json").read_text(encoding="utf-8"))["collecte"]}:
        sys.exit(f"source inconnue : {a.source}")
    m = Maj(a)
    dire(f"# Mise à jour du répertoire, {datetime.date.today():%d/%m/%Y}{' (à sec : rien n’est exécuté)' if a.a_sec else ''}")
    etages = [a.etage] if a.etage else ["collecte", "preparation", "controles"]
    if "collecte" in etages: m.collecte()
    if "preparation" in etages and not m.preparation() and "controles" in etages:
        dire("\nContrôles non lancés : la préparation a échoué."); etages = []
    if "controles" in etages: m.controles()
    if m.signalees: dire("\n## Signalé\n" + "\n".join(f"- {x}" for x in m.signalees))
    dire("\n" + ("ÉCHEC : " + ", ".join(m.erreurs) if m.erreurs else "Terminé sans erreur.") + " Aucun commit, aucun push.")
    sys.exit(1 if m.erreurs else 0)


if __name__ == "__main__":
    main()
