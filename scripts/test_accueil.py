#!/usr/bin/env python3
"""Accueil : entrée permanente DÉMAT'IA et « À la une » (consigne dematia_accueil, PR D1, 25 décembre 2026).

    python3 scripts/test_accueil.py

- A1 index.html : le bloc DÉMAT'IA (nom, titre, texte et bouton de ressources.json, bouton .bouton vers
  trouver-sa-demarche.html) est entre la présentation et « À la une » ;
- A2 le moteur (trouver-sa-demarche.html) n'est jamais dans « À la une » ni dans « Toutes les publications » ; le compteur
  « Toutes les publications (n) » compte les publications listées ;
- A3 « Livre blanc DÉMAT'IA : » n'apparaît plus (« Livre blanc : ») ;
- A4 cas faux : une page où le moteur revient dans « À la une », ou sans le bloc, est refusée par A1 et A2 ; un
  ressources.json qui épingle le moteur, ou qui n'a plus l'entrée DÉMAT'IA, arrête sync_accueil.py.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOTEUR = "trouver-sa-demarche.html"
echecs = []


def verifie(nom, ok, detail=""):
    print(("OK      " if ok else "ÉCHEC   ") + nom + (f" — {detail}" if detail and not ok else ""), flush=True)
    if not ok: echecs.append(nom)


def plat(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s).replace("&nbsp;", " ").replace("&#x27;", "'")).strip()


def ecarts_accueil(t, R):
    out = []
    ent = next((x for x in R.get("entrees", []) if x["bouton"]["url"] == MOTEUR), None)
    i_bloc, i_une, i_head = t.find('class="entrees-permanentes"'), t.find('<section id="une"'), t.find("</header>")
    if not ent or i_bloc < 0: return ["bloc DÉMAT'IA absent"]
    if not (i_head < i_bloc < i_une): out.append("bloc hors de sa place (entre la présentation et « À la une »)")
    bloc = t[i_bloc:i_une]
    for k in ("nom", "titre", "texte"):
        if plat(ent[k]) not in plat(bloc): out.append(f"{k} absent du bloc")
    if not re.search(r'<a class="bouton" href="' + re.escape(MOTEUR) + r'">' + re.escape(ent["bouton"]["libelle"]) + "</a>", bloc): out.append("bouton absent")
    une = t[i_une:t.find("</section>", i_une)]
    if MOTEUR in une: out.append("moteur dans « À la une »")
    return out


def main():
    R = json.loads((ROOT / "ressources.json").read_text(encoding="utf-8"))
    idx, pub = (ROOT / "index.html").read_text(encoding="utf-8"), (ROOT / "publications.html").read_text(encoding="utf-8")
    e = ecarts_accueil(idx, R)
    verifie("A1 bloc DÉMAT'IA entre la présentation et « À la une » : nom, titre, texte, bouton « Chercher une démarche » vers le moteur", not [x for x in e if "moteur" not in x], " ; ".join(e))
    n = len(re.findall(r"<li><time ", pub)); c = re.search(r"Toutes les publications \((\d+)\)", idx)
    verifie(f"A2 moteur absent de « À la une » et de « Toutes les publications » ; compteur = {n} publications listées",
            "moteur dans « À la une »" not in e and MOTEUR not in pub.split('<ul class="liste">')[1] and c and int(c.group(1)) == n, f"{e} compteur {c and c.group(1)}")
    verifie("A3 « Livre blanc DÉMAT'IA : » remplacé par « Livre blanc : » (accueil et publications)",
            "Livre blanc DÉMAT&#x27;IA" not in idx + pub and "Livre blanc DÉMAT'IA" not in idx + pub and "Livre blanc : " in plat(idx) and "Livre blanc : " in plat(pub))
    # A4 : cas faux, pages
    une = idx.find('<div class="une">') + len('<div class="une">')
    avec = idx[:une] + f'\n      <a class="pub" href="{MOTEUR}"><h3>Moteur</h3></a>' + idx[une:]
    sans = re.sub(r'  <section class="entrees-permanentes".*?</section>\n\n', "", idx, flags=re.S)
    verifie("A4 cas faux : moteur remis dans « À la une », ou bloc retiré : refusés",
            "moteur dans « À la une »" in ecarts_accueil(avec, R) and ecarts_accueil(sans, R) == ["bloc DÉMAT'IA absent"], f"{ecarts_accueil(avec, R)} {ecarts_accueil(sans, R)}")
    # A4 : cas faux, source
    def lance(r):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f: json.dump(r, f, ensure_ascii=False)
        x = subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_accueil.py"), "--check"], env={**os.environ, "SYNC_ACCUEIL_RESSOURCES": f.name}, capture_output=True, text=True)
        os.unlink(f.name); return x.returncode, (x.stderr + x.stdout).strip()[-160:]
    r1 = json.loads(json.dumps(R)); m = next(x for x in r1["ressources"] if x["url"] == MOTEUR); m["publication"] = True; m["a_la_une"] = "2099-12-31"
    r2 = json.loads(json.dumps(R)); r2["entrees"] = []
    c1, t1 = lance(r1); c2, t2 = lance(r2); c0, t0 = lance(R)
    verifie("A4 cas faux : ressources.json qui épingle le moteur, ou sans entrée DÉMAT'IA, arrête sync_accueil.py ; la source du dépôt passe",
            c1 != 0 and "ni une publication" in t1 and c2 != 0 and "absente" in t2 and c0 == 0, f"{c1} {t1} | {c2} {t2} | {c0} {t0}")


if __name__ == "__main__":
    main()
    print("Accueil : tous les tests passent." if not echecs else f"{len(echecs)} échec(s).")
    sys.exit(1 if echecs else 0)
