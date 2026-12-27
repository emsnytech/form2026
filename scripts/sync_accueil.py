#!/usr/bin/env python3
"""Construit la page d'accueil (index.html) et « Toutes les publications » (publications.html) depuis ressources.json.

Sources : ressources.json (rubriques, profils, ressources, « commencer », dates, « a_la_une », « parent ») et
donnees/chiffres-accueil.json (produit par scripts/chiffres_accueil.py). Aucun chiffre n'est écrit à la main. Pages
statiques : le navigateur ne charge aucun fichier (même principe que scripts/sync_nav.py, dont la barre est reprise).

- Publications : les ressources « situer », et celles d'une autre rubrique marquées « publication » : true.
- À la une : les publications épinglées (la première à expirer en tête) (« a_la_une » : date de fin incluse, comparée à la date du jour), puis
  les plus récentes, trois au plus ; lien vers « Toutes les publications ».
- Par où commencer : « commencer », profil par profil ; chaque ressource doit déjà porter ce profil.
- Les outils et les données : les ressources par rubrique, sauf celles qui ont un « parent ».
- Entrées permanentes (« entrees ») : blocs sans date entre la présentation et « À la une » (DÉMAT'IA, décision du
  25 décembre 2026), en grille, prêts à en recevoir un second côte à côte. Le moteur (trouver-sa-demarche.html) n'est
  jamais une publication ni dans « À la une » : le script s'arrête sinon, et s'arrête si le bloc DÉMAT'IA manque.
Après la date de fin d'un épinglage, --check avertit sans échouer (annotation GitHub) : relancer le script.

    python3 scripts/sync_accueil.py           # écrit index.html et publications.html
    python3 scripts/sync_accueil.py --check    # n'écrit rien, sort en erreur (1) si une page serait modifiée
"""
import datetime as dt, html, json, os, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts"))
from sync_nav import build_nav_html, NAV_START, NAV_END  # noqa: E402

CHECK = "--check" in sys.argv[1:]
R = json.load(open(os.environ.get("SYNC_ACCUEIL_RESSOURCES") or ROOT / "ressources.json", encoding="utf-8"))   # autre source : cas faux de test_accueil.py
CH = json.load(open(ROOT / "donnees/chiffres-accueil.json", encoding="utf-8"))
RUB, ORDRE, PROF, TYPES = R["rubriques"], R["ordre_rubriques"], R["profils"], R["types"]
RES = R["ressources"]; PAR_URL = {x["url"]: x for x in RES}
SITE = "https://emsnytech.github.io/form2026/"
AUJOURDHUI = os.environ.get("SYNC_ACCUEIL_DATE") or dt.date.today().isoformat()   # date imposée : contrôle d'un épinglage expiré
e = html.escape
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
def d(s): j = int(s[8:10]); return f"{j}{'er' if j == 1 else ''} {MOIS[int(s[5:7]) - 1]} {s[:4]}"
def n(x): return f"{round(x):,}".replace(",", "\u202f")
def mio(x, k=1): return f"{x / 1e6:.{k}f}".replace(".", ",")
TITRE = "Tout ce que l'on sait déjà des démarches administratives"
SOUS = "Ne plus demander ce que l'État sait déjà"

# ---------- contrôles de la source ----------
for p, urls in R["commencer"].items():
    if p not in PROF or not 2 <= len(urls) <= 3: sys.exit(f"commencer : profil {p} inconnu ou nombre de ressources hors de 2 à 3")
    for u in urls:
        if u not in PAR_URL or p not in PAR_URL[u].get("profils", []): sys.exit(f"commencer : {u} ne porte pas le profil « {p} »")
for x in RES:
    if not x.get("date") or x["rubrique"] not in RUB or x["type"] not in TYPES: sys.exit(f"ressource incomplète : {x['url']}")
    if x.get("parent") and x["parent"] not in PAR_URL: sys.exit(f"parent inconnu : {x['url']}")

MOTEUR = "trouver-sa-demarche.html"
ENT = R.get("entrees", [])
for x in ENT:
    if not all(x.get(k) for k in ("nom", "titre", "texte")) or not (x.get("bouton") or {}).get("libelle") or (x.get("bouton") or {}).get("url") not in PAR_URL:
        sys.exit(f"entrée permanente incomplète ou lien inconnu : {x.get('nom')}")
if not any(x["bouton"]["url"] == MOTEUR for x in ENT): sys.exit(f"entrée permanente vers {MOTEUR} (DÉMAT'IA) absente de ressources.json")
for x in RES:
    if x["url"] == MOTEUR and (x.get("publication") or x.get("a_la_une")): sys.exit(f"{MOTEUR} ne doit être ni une publication ni dans « À la une » (« publication », « a_la_une ») : son entrée est le bloc DÉMAT'IA")
PUB = sorted([x for x in RES if x["rubrique"] == "situer" or x.get("publication")], key=lambda x: (x["date"], x["url"]), reverse=True)
epingle = lambda x: bool(x.get("a_la_une")) and AUJOURDHUI <= x["a_la_une"]
UNE = (sorted([x for x in PUB if epingle(x)], key=lambda x: x["a_la_une"]) + [x for x in PUB if not epingle(x)])[:3]   # épinglées : la première à expirer en tête
if any(x["url"] == MOTEUR for x in UNE): sys.exit(f"{MOTEUR} dans « À la une »")

# Charte FORM 2026 (lot 1, 23 décembre 2026) : palette, police (Arial), focus et bouton viennent de commun.css, liée avant ce
# style ; aucun :root ici, pas de thème sombre (décision D1). Liens, filets des rubriques et repères en --accent (vert FORM,
# décision D2 ; titres des rubriques en --ink) ; --admin et --usager, réservés au point de vue dans les pages d'analyse, ne servent plus à décorer l'accueil. Pas
# d'ombre : le survol d'une carte se voit à sa bordure.
STYLE = """
*,*::before,*::after{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:17px/1.55 var(--police)}
a{color:var(--accent)} a:focus-visible{border-radius:4px}
.wrap{max-width:1120px;margin:0 auto;padding:2rem 16px 3rem}
@media (min-width:700px){.wrap{padding:2.4rem 1.25rem 3rem}}
.topnav{margin:0 0 1.2rem;font-size:.95rem}
.brand{font-weight:700;letter-spacing:.02em;color:var(--muted);font-size:.95rem;margin:0}
h1,h2,h3{font-weight:800;line-height:1.15;margin:0}
h1{font-size:clamp(1.9rem,4.4vw,3rem);max-width:28ch;margin-top:.4rem}
.sub{font-size:clamp(1.15rem,2.2vw,1.45rem);font-weight:700;color:var(--accent);margin:.6rem 0 0}
.lede{font-size:1.08rem;color:var(--muted);max-width:64ch;margin:.8rem 0 0}
h2{font-size:1.4rem;margin-bottom:.9rem}
section{margin-top:2.4rem}
.entrees{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.3rem 0 0;padding:0;list-style:none}
.entrees a{display:inline-flex;align-items:center;min-height:var(--cible-tactile);padding:.45rem .9rem;border:1px solid var(--line);border-radius:999px;background:var(--surface);font-weight:700;text-decoration:none}
.entrees a:hover{border-color:var(--accent)}
.perm-grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr));gap:1rem}
.perm{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:1rem 1.5rem;background:var(--surface);border:2px solid var(--accent);border-radius:12px;padding:1.3rem 1.5rem}
.perm-texte{flex:1 1 24rem;min-width:0}
.perm-nom{margin:0;font-size:.85rem;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:.05em}
.perm h2{font-size:1.6rem;margin:.3rem 0 .4rem}
.perm-texte p:last-child{margin:0;color:var(--muted);max-width:60ch}
.perm-action{margin:0;flex:0 0 auto}
@media (max-width:560px){.perm-action{flex:1 1 100%}.perm-action .bouton{width:100%}}
.une{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1rem}
@media (max-width:900px){.une{grid-template-columns:1fr}}
.pub{display:flex;flex-direction:column;background:var(--surface);border:1px solid var(--line);border-top:6px solid var(--accent);border-radius:12px;padding:1.1rem 1.2rem;text-decoration:none;color:var(--ink)}
a.pub:hover{border-color:var(--accent)}
.pub .action,.liste .action{margin:.8rem 0 0;flex:none;color:var(--muted)} .pub .action .bouton{width:100%}
.pub .q{font-size:.82rem;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:.05em}
.pub h3{font-size:1.22rem;margin:.35rem 0 .4rem;text-wrap:balance}
.pub p{margin:0;color:var(--muted);font-size:.96rem;flex:1}
.pub time{font-size:.85rem;color:var(--muted);margin-top:.7rem}
.tout{margin:.8rem 0 0;font-weight:700}
.figures{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;background:var(--line);border:1px solid var(--line);border-radius:10px;overflow:hidden}
@media (max-width:760px){.figures{grid-template-columns:1fr}}
.figures.deux{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:.8rem}
@media (max-width:760px){.figures.deux{grid-template-columns:1fr}}
.fig{background:var(--surface);padding:.9rem 1.1rem}
.fig b{display:block;font-size:1.55rem;line-height:1.1}
.fig span{font-size:.9rem;color:var(--muted)}
.note{font-size:.88rem;color:var(--muted);margin:.6rem 0 0}
.profils{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.9rem}
@media (max-width:1000px){.profils{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:560px){.profils{grid-template-columns:1fr}}
.prof{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:1rem 1.05rem}
.prof h3{font-size:1.02rem;margin:0 0 .5rem}
.prof ul,.rub ul{list-style:none;margin:0;padding:0}
.prof li{margin:.45rem 0}
.prof a,.rub a{font-weight:600;text-decoration:none}
.prof a:hover,.rub a:hover{text-decoration:underline}
.prof small,.rub small{display:block;color:var(--muted);font-size:.85rem;line-height:1.35}
.catalogue{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1rem}
@media (max-width:980px){.catalogue{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:560px){.catalogue{grid-template-columns:1fr}}
.rub{background:var(--surface);border:1px solid var(--line);border-top:5px solid var(--c);border-radius:10px;padding:1rem 1.05rem;scroll-margin-top:1rem}
.rub h3{font-size:1.15rem;color:var(--ink)}
.rub .st{margin:.1rem 0 .6rem;font-size:.88rem;color:var(--muted)}
.rub li{margin:.5rem 0}
.type{font-size:.7rem;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);border:1px solid var(--line);border-radius:4px;padding:0 4px;margin-left:4px;vertical-align:1px}
.traj{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border:1px solid var(--line);border-radius:10px;overflow:hidden;background:var(--surface)}
@media (max-width:700px){.traj{grid-template-columns:1fr}}
.step{padding:.8rem 1rem;border-right:1px solid var(--line)} .step:last-child{border-right:0}
@media (max-width:700px){.step{border-right:0;border-bottom:1px solid var(--line)}.step:last-child{border-bottom:0}}
.step .k{font-size:.78rem;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.step b{display:block;font-size:1.05rem}
.step p{margin:.15rem 0 0;font-size:.9rem;color:var(--muted)}
.about{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:1.5rem}
@media (max-width:760px){.about{grid-template-columns:1fr}}
.about p{margin:.5rem 0}
.liste{list-style:none;margin:0;padding:0}
.liste li{background:var(--surface);border:1px solid var(--line);border-left:5px solid var(--accent);border-radius:10px;padding:.9rem 1.1rem;margin:0 0 .8rem}
.liste time{font-size:.85rem;color:var(--muted)} .liste h2{font-size:1.15rem;margin:.2rem 0 .3rem} .liste p{margin:0;color:var(--muted)}
footer{margin-top:2.6rem;border-top:1px solid var(--line);padding-top:1rem;font-size:.88rem;color:var(--muted)}
"""
# Mention des licences (voir la section « Licences » du README), au pied de l'accueil seulement.
LICENCES = "<br>" + e("Code (HTML, CSS, JS, scripts) sous EUPL 1.2 · données dérivées sous Licence Ouverte 2.0 · données sources sous la licence de leur producteur (DINUM, DILA, ANCT, IGN).")
def page(titre, desc, url, rubrique, corps, licences=""):
    nav = build_nav_html(ORDRE, RUB, rubrique, "")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(titre)}</title>
<meta name="description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="FORM 2026">
<meta property="og:title" content="{e(titre)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
<meta name="twitter:card" content="summary">
<link rel="stylesheet" href="commun.css">
<style>{STYLE}</style>
</head>
<body>
<!-- Page produite par scripts/sync_accueil.py depuis ressources.json : ne pas modifier à la main. -->
<div class="wrap">
  <p class="topnav" data-rubrique="{rubrique or ''}">{NAV_START}{nav}{NAV_END}</p>
{corps}
  <footer>FORM 2026 · Philippe Vrignaud · Données ouvertes et code source publics{licences}</footer>
</div>
</body>
</html>
"""

def libelle_pub(x):
    p = PAR_URL.get(x.get("parent", ""))
    return RUB[x["rubrique"]]["verbe"] + (f" · {p['titre']}" if p else "")

DE, GA, CG = CH["descriptif"], CH["gains"], CH["charge"]; pe = DE["par_etat"]
def carte(x):
    # Un outil à utiliser (« bouton » dans ressources.json) : la carte n'est plus un lien, elle porte un bouton (style commun.css).
    if x.get("bouton"):
        b = x["bouton"]
        return f"""      <div class="pub outil">
        <span class="q">{e(libelle_pub(x))}</span>
        <h3>{e(x['titre'])}</h3>
        <p>{e(x['description'])}</p>
        <p class="action"><a class="bouton" href="{e(x['url'])}">{e(b['libelle'])}</a><small class="bouton-note">{e(b['note'])}</small></p>
        <time datetime="{x['date']}">Publié le {d(x['date'])}</time>
      </div>"""
    return f"""      <a class="pub" href="{e(x['url'])}">
        <span class="q">{e(libelle_pub(x))}</span>
        <h3>{e(x['titre'])}</h3>
        <p>{e(x['description'])}</p>
        <time datetime="{x['date']}">Publié le {d(x['date'])}</time>
      </a>"""
une = "\n".join(carte(x) for x in UNE)
# Typographie : espace insécable avant « ? », « ! », « : » et « ; ».
def ty(s): return e(s).replace(" ?", "&nbsp;?").replace(" !", "&nbsp;!").replace(" :", "&nbsp;:").replace(" ;", "&nbsp;;")
entrees = "\n".join(f"""      <div class="perm">
        <div class="perm-texte"><p class="perm-nom">{e(x['nom'])}</p><h2 id="h-entree-{k}">{ty(x['titre'])}</h2><p>{ty(x['texte'])}</p></div>
        <p class="perm-action"><a class="bouton" href="{e(x['bouton']['url'])}">{e(x['bouton']['libelle'])}</a></p>
      </div>""" for k, x in enumerate(ENT, 1))
prof = "\n".join(f"""      <div class="prof"><h3>{e(PROF[p])}</h3><ul>{"".join(f'<li><a href="{e(u)}">{e(PAR_URL[u]["titre"])}</a><small>{e(PAR_URL[u]["description"])}</small></li>' for u in urls)}</ul></div>"""
                 for p, urls in R["commencer"].items())
cat = "\n".join(f"""      <div class="rub" id="{k}" style="--c:var({RUB[k]['couleur']})"><h3>{e(RUB[k]['verbe'])}</h3><p class="st">{e(RUB[k]['sous_titre'])}</p><ul>{"".join(
    f'<li><a href="{e(x["url"])}">{e(x["titre"])}</a><span class="type">{e(TYPES[x["type"]])}</span><small>{e(x["description"])}</small></li>'
    for x in RES if x["rubrique"] == k and not x.get("parent"))}</ul></div>""" for k in ORDRE)
corps = f"""  <header>
    <p class="brand">FORM 2026</p>
    <h1>{e(TITRE)}</h1>
    <p class="sub">{e(SOUS)}</p>
    <p class="lede">FORM répertorie les démarches administratives, en ligne ou sur papier. Il évalue leur simplicité, ce que l'administration sait déjà, et ce que leur numérisation fait gagner. DÉMAT'IA, son moteur de recherche, les retrouve avec vos mots.</p>
    <nav aria-label="Sur cette page"><ul class="entrees">
      <li><a href="#une">À la une</a></li><li><a href="#commencer">Par où commencer</a></li><li><a href="#outils">Les outils et les données</a></li>
    </ul></nav>
  </header>

  <section class="entrees-permanentes" aria-labelledby="h-entree-1">
    <div class="perm-grille">
{entrees}
    </div>
  </section>

  <section id="une" aria-labelledby="h-une">
    <h2 id="h-une">À la une</h2>
    <div class="une">
{une}
    </div>
    <p class="tout"><a href="publications.html">Toutes les publications ({len(PUB)}) →</a></p>
  </section>

  <section aria-labelledby="h-chiffres">
    <h2 id="h-chiffres">En chiffres</h2>
    <div class="figures">
      <div class="fig"><b>{n(DE['demarches'])} démarches</b><span>dans le descriptif ouvert du {d(DE['date'])} : {n(pe['publiee']['demarches'])} publiées, {n(pe['close']['demarches'])} closes, {n(pe['depubliee']['demarches'])} dépubliées</span></div>
      <div class="fig"><b>{mio(DE['dossiers'])} M dossiers</b><span>déposés pour ces démarches, dont {mio(pe['publiee']['dossiers'])} M pour les démarches publiées</span></div>
      <div class="fig"><b>{round(GA['bas'] / 1e6)} à {round(GA['haut'] / 1e6)} M€</b><span>de gains cumulés, administration et usagers, sur {n(GA['demarches'])} démarches et {mio(GA['dossiers'])} M dossiers (activité au {d(GA['date'])}, paramètres version 10)</span></div>
    </div>
    <div class="figures deux">
      <div class="fig"><b>{CG['deposes_le_jour_meme_pct']} %</b><span>des dossiers sont déposés le jour même où ils sont commencés : la saisie n'est plus le problème</span></div>
      <div class="fig"><b>Environ {e(CG['part_des_differes_5_pieces'])}</b><span>des dépôts différés viennent des démarches à cinq pièces justificatives ou plus ({CG['differes_5_pieces_pct']} % de dépôts différés, contre {CG['differes_1_2_pieces_pct']} % avec une ou deux pièces)</span></div>
    </div>
    <p class="note">Trois sources, nommées et datées : le descriptif ouvert du {d(DE['date'])}, mis à jour chaque semaine et compté tel quel (démarches de test comprises) ; les gains, à la date de leur calcul (activité au {d(GA['date'])}), sur leur propre extraction ; <a href="note/">la note sur les gains</a> (section 5, données du {e(CG['donnees'])}). Les fiches ministères gardent leur extraction du {d(DE['date_fiches_ministeres'])}. <a href="compteur-roi.html">Les mêmes paramètres de gains, mis à jour en continu : le compteur →</a></p>
  </section>

  <section id="commencer" aria-labelledby="h-commencer">
    <h2 id="h-commencer">Par où commencer</h2>
    <div class="profils">
{prof}
    </div>
  </section>

  <section id="outils" aria-labelledby="h-outils">
    <h2 id="h-outils">Les outils et les données</h2>
    <div class="catalogue">
{cat}
    </div>
  </section>
  <section aria-labelledby="h-traj">
    <h2 id="h-traj">La trajectoire : de la pièce à la réponse</h2>
    <div class="traj">
      <div class="step"><span class="k">Aujourd'hui</span><b>La pièce</b><p>L'usager cherche, numérise et dépose un document ; l'agent l'ouvre et le vérifie.</p></div>
      <div class="step"><span class="k">Ensuite</span><b>La donnée</b><p>L'information est obtenue à la source, certifiée, sans rien demander à l'usager.</p></div>
      <div class="step"><span class="k">À terme</span><b>La réponse</b><p>Seule la condition est vérifiée (« sous le plafond : oui ») ; l'administration ne reçoit que le nécessaire.</p></div>
    </div>
  </section>

  <section aria-labelledby="h-about">
    <h2 id="h-about">À propos</h2>
    <div class="about">
      <div>
        <p>FORM est un outil développé en 2015 par Philippe Vrignaud sous FileMaker, dans le cadre du pilotage du programme « Dites-le-nous une fois », pour valoriser les travaux d'analyse des possibilités de simplification des démarches administratives par la donnée : suppression d'informations, échanges entre administrations, référentiels.</p>
        <p>FORM 2026 en reprend la logique à partir des données ouvertes : descriptif des démarches publiées sur Démarche Numérique, jeu de données du hackathon de la plateforme, référentiel de service-public.fr, et code source public de la plateforme.</p>
        <p>Sa réalisation a été effectuée avec le recours à l'intelligence artificielle, sous la direction de l'auteur, qui en a défini les objectifs, fourni ou orienté les éléments à analyser et à valoriser, et contrôlé les résultats.</p>
      </div>
      <div>
        <p class="note">Toutes les sources sont publiques, et les calculs, paramètres et résultats par démarche sont publiés pour être vérifiés et contestés. Paramètres des gains : version 10, décembre 2026.</p>
      </div>
    </div>
  </section>"""
# ---------- toutes les publications ----------
# Un outil cité ailleurs que dans sa carte « À la une » : la phrase reste, suivie du même bouton en version secondaire (contour).
def bouton_secondaire(x):
    return f'<p class="action"><a class="bouton secondaire" href="{e(x["url"])}">{e(x["bouton"]["libelle"])}</a></p>' if x.get("bouton") else ""
liste = "\n".join(f"""    <li><time datetime="{x['date']}">{d(x['date'])}</time> · <span>{e(libelle_pub(x))}</span>
      <h2><a href="{e(x['url'])}">{e(x['titre'])}</a></h2><p>{e(x['description'])}</p>{bouton_secondaire(x)}</li>""" for x in PUB)
corps2 = f"""  <header>
    <p class="brand"><a href="index.html">FORM 2026</a></p>
    <h1>Toutes les publications</h1>
    <p class="lede">Les publications du volet « {e(RUB['situer']['verbe'])} » ({e(RUB['situer']['sous_titre'])}) et les outils signalés comme publications, de la plus récente à la plus ancienne. Date : mise en ligne.</p>
  </header>
  <section aria-label="Publications">
  <ul class="liste">
{liste}
  </ul>
  </section>"""

PAGES = [(ROOT / "index.html", page(f"FORM 2026 · {TITRE}", f"{SOUS}. Publications, outils et données sur les démarches administratives, à partir des seules sources publiques.", SITE, None, corps, LICENCES)),
         (ROOT / "publications.html", page("FORM 2026 · Toutes les publications", "Les publications de FORM 2026, de la plus récente à la plus ancienne.", SITE + "publications.html", "situer", corps2))]
ecarts = [p for p, t in PAGES if not p.exists() or p.read_text(encoding="utf-8") != t]
if CHECK:
    if not ecarts: print("Accueil : à jour."); sys.exit(0)
    # Un épinglage arrivé à échéance n'est pas une erreur : si les pages correspondent à l'état d'avant l'échéance,
    # on avertit sans faire échouer la CI (les autres PR ne sont pas bloquées).
    expires = sorted(x["a_la_une"] for x in RES if x.get("a_la_une") and x["a_la_une"] < AUJOURDHUI)
    if expires and not os.environ.get("SYNC_ACCUEIL_DATE"):
        r = subprocess.run([sys.executable, __file__, "--check"], env={**os.environ, "SYNC_ACCUEIL_DATE": expires[-1]}, capture_output=True, text=True)
        if r.returncode == 0:
            print(f"::warning title=Épinglage expiré::un épinglage « À la une » a pris fin le {expires[-1]} : relancer python3 scripts/sync_accueil.py")
            print("Accueil : à jour, épinglage expiré (avertissement)."); sys.exit(0)
    sys.exit("Accueil à reconstruire (python3 scripts/sync_accueil.py) : " + ", ".join(p.name for p in ecarts))
for p, t in PAGES:
    if p in ecarts: p.write_text(t, encoding="utf-8")
print("Accueil : " + (", ".join(p.name for p in ecarts) + " écrit(s)" if ecarts else "déjà à jour") + f" ; à la une : {', '.join(x['url'] for x in UNE)}")
