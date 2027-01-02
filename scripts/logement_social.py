#!/usr/bin/env python3
"""Page « Demander un logement social sans livrer sa vie privée » (logement-social/index.html).

    python3 scripts/logement_social.py           # écrit la page depuis donnees/logement-social/*.csv
    python3 scripts/logement_social.py --check   # n'écrit rien, sort en erreur si la page diffère

Les trois CSV sont la source : données du formulaire, pièces de l'arrêté, questions proposées. Tous les nombres de la page
en sont calculés. La barre de navigation entre marqueurs est celle de sync_nav.py : elle est relue, jamais réécrite.
"""
import csv, html, re, sys
from collections import Counter, OrderedDict
from pathlib import Path

R = Path(__file__).resolve().parents[1]
D, PAGE = R / "donnees/logement-social", R / "logement-social/index.html"
e = html.escape
lire = lambda n: list(csv.DictReader((D / f"{n}.csv").open(encoding="utf-8"), delimiter=";"))
DON, PJ, QU = lire("donnees"), lire("pieces"), lire("questions")
CD, CP = Counter(r["demain"] for r in DON), Counter(r["demain"] for r in PJ)
NOMS = {"usager": "Dit par la personne", "identite": "Transmis à la connexion", "api": "Réduit par API",
        "question": "Remplacé par oui ou non", "supprime": "Plus demandé", "agent": "Vu par un agent, au cas par cas"}
NAV = ('<a href="../index.html">FORM 2026</a> · <a href="../index.html#mesurer">Mesurer</a> · <a href="../index.html#concevoir">Concevoir</a> · '
       '<a href="../index.html#situer" aria-current="page">Situer</a> · <a href="../index.html#donnees">Données</a>')

IDS = {q["id"] for q in QU}
for r in DON + PJ:
    assert r["demain"] in NOMS, r
    for q in re.findall(r"Q\d+", r["detail"]):
        assert q in IDS, r
    assert r["demain"] != "question" or r["detail"] in IDS, r


def lien(t):
    return re.sub(r"Q(\d+)", r'<a href="#q\1">question \1</a>', e(t))


def groupes(lignes, cle, champ):
    g = OrderedDict()
    for r in lignes:
        g.setdefault(r[cle], []).append(r)
    s = []
    for nom, L in g.items():
        corps = "".join(f'<tr><td>{e(r[champ])}</td><td><span class="et {r["demain"]}">{NOMS[r["demain"]]}</span></td><td>{lien(r["detail"])}</td></tr>' for r in L)
        s.append(f'<details><summary>{e(nom)} <span class="nb">{len(L)}</span></summary><table><thead><tr><th>Aujourd\'hui</th><th>Demain</th><th>Précision</th></tr></thead><tbody>{corps}</tbody></table></details>')
    return "\n".join(s)


def questions():
    s, moments = [], ["Au dépôt", "Selon le motif", "À l'attribution"]
    for m in moments:
        L = [q for q in QU if q["moment"] == m]
        s.append(f"<h3>{e(m)}</h3><ol class=\"qs\">")
        for q in L:
            etat = "Administration déjà dans la liste réglementaire" if q["etat"] == "prevu" else "Source ou donnée à ajouter à la liste"
            s.append(f'<li id="{q["id"].lower()}"><span class="num">{q["id"][1:]}</span><div><p class="q">{e(q["question"])}</p>'
                     f'<p class="det">Réponse : <b>{e(q["repond"])}</b>. Remplace : {e(q["remplace"] if q["remplace"][:2].isupper() else q["remplace"][0].lower() + q["remplace"][1:])}.</p>'
                     f'<p class="det etat">{etat}</p></div></li>')
        s.append("</ol>")
    return "\n".join(s)


def barre():
    ordre = ["usager", "identite", "api", "question", "supprime"]
    n = len(DON)
    seg = "".join(f'<li><span class="lib">{NOMS[k]}</span><span class="piste"><span class="val {k}" style="width:{CD[k]/max(CD.values())*100:.1f}%"></span></span><b>{CD[k]}</b></li>' for k in ordre)
    return f'<ul class="barres" aria-label="Devenir des {n} données du formulaire">{seg}</ul>'


CSS = """*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font:17px/1.55 var(--police);margin:0;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:0 64px}
.wrap{max-width:960px;margin:0 auto}
.topnav{font-size:.9rem;color:var(--muted);margin:0;padding-top:2rem}
.col{max-width:68ch}
header.top{padding-block:1.2rem 28px;border-bottom:1px solid var(--line)}
h1{font:800 clamp(2rem,4.6vw,2.75rem)/1.15 var(--police);margin:.2rem 0 .6rem;max-width:24ch;text-wrap:balance}
.sub{font-size:1rem;color:var(--muted);margin:0 0 1.2rem}
.chapeau{font-size:1.12rem;max-width:66ch;margin:0 0 14px}
h2{font:800 1.4rem/1.25 var(--police);margin:0 0 1rem;text-wrap:balance}
h3{font:700 1.08rem/1.3 var(--police);margin:28px 0 8px}
section{padding-block:36px 24px;border-bottom:1px solid var(--line)}
section:last-of-type{border-bottom:0}
p{margin:0 0 14px}
a{color:var(--accent)}
.avap{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin:24px 0 8px}
.avap>div{background:var(--surface);border:1px solid var(--line2);border-radius:var(--radius-lg);padding:20px 24px}
.avap .t{font-weight:700;margin:0 0 8px}
.avap ul{list-style:none;margin:0;padding:0}
.avap li{padding:8px 0;border-top:1px solid var(--line);display:flex;gap:12px;align-items:baseline}
.avap li b{font-size:1.7rem;line-height:1.1;min-width:2.2ch}
.avap .ap{border:2px solid var(--accent)} .avap .ap b{color:var(--accent)}
.media{margin:16px auto 8px;max-width:420px;text-align:center}
.media video{display:block;width:100%;height:auto;aspect-ratio:1080/1350;background:var(--surface);border:1px solid var(--line);border-radius:10px}
.media figcaption{font-size:14px;color:var(--muted);margin-top:8px}
.barres{list-style:none;margin:16px 0 24px;padding:0}
.barres li{display:grid;grid-template-columns:13.5rem minmax(0,1fr) 2.5rem;gap:12px;align-items:center;padding:6px 0}
.barres .piste{display:block;height:22px;background:var(--doux);border-radius:4px;overflow:hidden}
.barres .val{display:block;height:100%;background:var(--accent)} .barres .val.supprime{background:var(--muted)}
.barres b{text-align:right}
details{background:var(--surface);border:1px solid var(--line2);border-radius:var(--radius-sm);margin:0 0 8px}
summary{min-height:var(--cible-tactile);padding:10px 16px;font-weight:700;cursor:pointer}
summary .nb{color:var(--muted);font-weight:400}
table{width:100%;border-collapse:collapse;font-size:15px}
th{font-size:14px;color:var(--muted);font-weight:400;text-align:left}
th,td{padding:8px 16px;border-top:1px solid var(--line);vertical-align:top}
td:first-child{width:42%}
.et{font-weight:700;color:var(--accent)} .et.supprime{color:var(--muted);font-weight:400} .et.usager,.et.agent{color:var(--ink);font-weight:400}
.qs{list-style:none;margin:0;padding:0}
.qs li{display:flex;gap:16px;padding:14px 0;border-top:1px solid var(--line);scroll-margin-top:16px}
.qs li:target{background:var(--pastille-fond)}
.num{flex:0 0 32px;height:32px;border-radius:50%;background:var(--accent);color:var(--surface);font-weight:700;display:grid;place-items:center}
.qs .q{font-weight:700;margin:2px 0 4px} .det{margin:0;font-size:15px;color:var(--muted)} .det b{color:var(--ink)} .etat{font-size:14px}
.fiche{background:var(--surface);border:1px solid var(--line2);border-radius:var(--radius-lg);margin:16px 0;overflow:hidden}
.fiche p{margin:0;padding:12px 16px;font-size:15px;color:var(--muted)}
.fiche td.r{font-weight:700;color:var(--accent)}
.points{margin:0;padding:0;list-style:none;display:grid;gap:12px}
.points li{padding-left:20px;position:relative;max-width:72ch}
.points li::before{content:"";position:absolute;left:0;top:.6em;width:8px;height:8px;border-radius:2px;background:var(--accent)}
.defile{overflow-x:auto}
.mention{font-size:15px;color:var(--muted);max-width:72ch}
footer{margin-top:2.8rem;border-top:1px solid var(--line);padding-top:1rem;font-size:.88rem;color:var(--muted)}
@media (max-width:640px){.avap{grid-template-columns:1fr}.barres li{grid-template-columns:minmax(0,1fr) 2.5rem}.barres .lib{grid-column:1/-1;margin-bottom:-6px}
 details thead{display:none}details tr{display:block;border-top:1px solid var(--line);padding:8px 16px}details td{display:block;border:0;padding:1px 0;width:auto!important}details td:empty{display:none}}
"""


def film():
    """Section du film, seulement si le fichier est là. Le film affiche les nombres de données, de pièces et de questions :
    retiré le 2 janvier 2027, ses nombres (84 et 30) ne sont plus ceux de la page. Le remettre suppose de le refaire."""
    if not (PAGE.parent / "logement_social_oui_non.mp4").exists():
        return ""
    return """
<section id="film">
  <h2>La démarche revisitée, en une minute</h2>
  <p class="col" id="desc-film">Nadia, personnage fictif, demande un logement pour son foyer. Elle se connecte, dit où elle veut vivre et avec qui. Le système pose ses questions aux administrations, qui répondent par oui ou par non. Le dossier ne garde que la réponse, sa date et sa source. Quand une réponse est « non », Nadia la voit, la conteste, et un agent tranche. Le film est sans son.</p>
  <figure class="media">
    <video controls preload="none" playsinline poster="logement_social_oui_non_vignette.jpg" aria-describedby="desc-film" width="1080" height="1350">
      <source src="logement_social_oui_non.mp4" type="video/mp4">
      <a href="logement_social_oui_non.mp4">Film · @@DUREE@@</a>
    </video>
    <figcaption>Film · @@DUREE@@ · données fictives</figcaption>
  </figure>
</section>
"""


def page():
    nd, np, nq = len(DON), len(PJ), len(QU)
    restent = CD["usager"]
    plus = np - CP["agent"]
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>FORM 2026 · Le logement social par oui ou par non</title>
<meta name="description" content="{nd} données et {np} pièces aujourd'hui, {nq} questions posées aux administrations demain : ce que pourrait devenir la demande de logement social.">
<meta property="og:type" content="article">
<meta property="og:locale" content="fr_FR">
<meta property="og:site_name" content="FORM 2026">
<meta property="og:title" content="Le logement social par oui ou par non">
<meta property="og:description" content="{nd} données et {np} pièces aujourd'hui, {nq} questions posées aux administrations demain.">
<meta property="og:url" content="https://emsnytech.github.io/form2026/logement-social/">
<meta name="twitter:card" content="summary">
<link rel="stylesheet" href="../commun.css">
<style>
/* Charte FORM 2026 : commun.css. Page produite par scripts/logement_social.py depuis donnees/logement-social : ne pas modifier à la main. */
{CSS}</style>
</head>
<body>
<div class="wrap">
<p class="topnav" data-rubrique="situer"><!-- nav:début -->{NAV}<!-- nav:fin --></p>
<header class="top">
  <h1>Demander un logement social sans livrer sa vie privée</h1>
  <p class="sub">Étude de cas · 2 janvier 2027 · proposition, aucun service de ce type n'existe à ce jour</p>
  <p class="chapeau">Pour attribuer un logement social, l'administration n'a pas besoin de connaître le revenu d'un foyer. Elle a besoin de savoir s'il est sous le plafond. Cette page prend la demande actuelle, donnée par donnée et pièce par pièce, et montre ce qu'elle deviendrait si l'on posait des questions aux administrations au lieu de réunir des documents.</p>
  <div class="avap">
    <div><p class="t">Aujourd'hui</p><ul><li><b>{nd}</b><span>données prévues par le formulaire</span></li><li><b>{np}</b><span>types de pièces, selon les situations</span></li></ul></div>
    <div class="ap"><p class="t">Demain</p><ul><li><b>{restent}</b><span>informations que seule la personne connaît</span></li><li><b>{CD["identite"] + CD["api"]}</b><span>données transmises : identité et taille du foyer</span></li><li><b>{nq}</b><span>questions au plus, avec un oui ou un non en réponse</span></li></ul></div>
  </div>
  <p class="mention">Personne ne remplit les {nd} données ni ne fournit les {np} pièces : tout dépend de la situation du foyer. Les nombres comparent ce que les deux modèles peuvent demander.</p>
</header>
{film()}
<section id="aujourdhui">
  <h2>Aujourd'hui, une démarche massive et un dossier très complet</h2>
  <p class="col">La demande de logement social est le Cerfa 14069*05. Son PDF a été téléchargé 990 657 fois en un an, à fin 2024 : c'est le cinquième formulaire le plus téléchargé. Le service en ligne national a reçu 747 916 demandes initiales et 1 445 685 renouvellements, selon l'Observatoire, édition du 15 octobre 2026.</p>
  <p class="col">Les pièces sont fixées par un arrêté. Elles sont enregistrées dans le système national, puis mises à disposition des acteurs qui ont accès aux données nominatives : bailleurs, collectivités, services de l'État. Ce partage évite de les redemander. Il constitue aussi un stock de documents personnels.</p>
  <p class="col">Une partie du chemin est faite : la pièce d'identité n'est plus exigée de la personne connectée par FranceConnect, et le numéro de sécurité sociale permet déjà des échanges avec l'administration fiscale.</p>
  <h3>Ce que deviendraient les {nd} données du formulaire</h3>
  {barre()}
  <p class="col">Les {CD["question"]} données « remplacées par oui ou non » le sont par {len({r["detail"] for r in DON if r["demain"] == "question"})} questions seulement : les seize lignes de ressources mensuelles, par exemple, tiennent en une seule.</p>
  <h3>Les données, rubrique par rubrique</h3>
  {groupes(DON, "rubrique", "donnee")}
  <h3>Les pièces, groupe par groupe</h3>
  <p class="col">{plus} types de pièces sur {np} ne seraient plus demandés. Les {CP["agent"]} autres relèvent de cas particuliers, à regarder par un agent.</p>
  {groupes(PJ, "groupe", "piece")}
</section>

<section id="demain">
  <h2>Demain, {nq} questions posées à ceux qui savent déjà</h2>
  <p class="col">La personne se connecte, puis déclare ses souhaits, la composition de son foyer et le motif de sa demande. Chaque adulte du foyer se connecte lui-même. Le système ne pose que les questions utiles à ce motif, toujours les mêmes, et publiées.</p>
  {questions()}
  <h3>Ce que l'API transmettrait encore</h3>
  <p class="col">Une réponse par oui ou non ne suffit pas pour choisir la taille du logement. {CD["api"]} données resteraient donc transmises, mais réduites : le nombre de personnes et des tranches d'âge, sans nom ni date de naissance des enfants.</p>
</section>

<section id="sans-base-centrale">
  <h2>Quand il n'y a pas de base centrale : le cas du handicap</h2>
  <p class="col">Les décisions sur le handicap sont prises dans chaque département, par la maison départementale des personnes handicapées (MDPH). Aucune base nationale ne peut donc répondre à la question 9. Le modèle reste possible à une condition : que chaque département sache répondre, lui-même, à la même question.</p>
  <ol class="qs">
    <li><span class="num">1</span><div><p class="q">La personne se connecte et indique son département</p><p class="det">Elle précise aussi le département qui a pris la décision, si elle a déménagé.</p></div></li>
    <li><span class="num">2</span><div><p class="q">La question est envoyée à ce seul département</p><p class="det">Un annuaire national donne l'adresse du service à interroger. Il ne contient aucune donnée personnelle.</p></div></li>
    <li><span class="num">3</span><div><p class="q">Le département cherche dans sa propre base</p><p class="det">Il expose une interface, par exemple une API, qui n'accepte que la question publiée.</p></div></li>
    <li><span class="num">4</span><div><p class="q">Il répond oui ou non</p><p class="det">La donnée n'est jamais sortie du département, et aucune base centrale du handicap n'est créée.</p></div></li>
  </ol>
  <p class="col" style="margin-top:16px">Le terrain est préparé : les MDPH partagent un référentiel commun, avec des logiciels labellisés, et échangent déjà avec les Caf et avec l'Imprimerie nationale pour la carte mobilité inclusion. Définir la question une fois dans ce référentiel éviterait de réaliser autant de développements que de départements.</p>
  <ul class="points">
    <li><b>L'identifiant.</b> FranceConnect attribue à une personne un identifiant différent pour chaque service. Il ne peut donc pas servir de clé commune. La recherche se ferait sur l'identité vérifiée (nom, prénoms, date et lieu de naissance) ou avec l'autorisation donnée au moment de la connexion.</li>
    <li><b>La technique.</b> Une API suffit pour une question fixe. Un serveur MCP, conçu pour les assistants d'IA, pourrait exposer la même question, à condition qu'il donne la même réponse à chaque fois.</li>
    <li><b>L'absence de réponse.</b> « Inconnu dans ce département » n'est pas un non. Le système doit distinguer les deux.</li>
  </ul>
  <p class="col" style="margin-top:16px">Le même principe vaut pour toute information détenue localement : des données qui restent où elles sont, et une question commune.</p>
</section>

<section id="dossier">
  <h2>Ce que le dossier conserverait</h2>
  <div class="fiche defile"><p>Exemple fictif</p><table><thead><tr><th>Question</th><th>Réponse</th><th>Source</th><th>Date</th></tr></thead><tbody>
  <tr><td>Ressources sous le plafond ?</td><td class="r">OUI</td><td>Impôts</td><td>4 janv. 2027</td></tr>
  <tr><td>Nationalité ou séjour ?</td><td class="r">OUI</td><td>Intérieur</td><td>4 janv. 2027</td></tr>
  <tr><td>Handicap reconnu dans le foyer ?</td><td class="r">OUI</td><td>MDPH</td><td>4 janv. 2027</td></tr>
  </tbody></table></div>
  <p class="col">Ni montant, ni avis d'imposition, ni diagnostic. Si ce dossier était volé, il en dirait encore trop sur une personne, mais sans commune mesure avec des copies de documents. Et ce qui n'est pas dans le dossier n'est pas non plus dans les exports qui en sont tirés.</p>
</section>

<section id="limites">
  <h2>Ce que le oui ou non ne règle pas</h2>
  <ul class="points">
    <li><b>Un « non » n'est pas un refus.</b> La personne voit la réponse et sa source, peut la contester, et un agent décide. Une pièce reste acceptée si l'administration interrogée ne répond pas.</li>
    <li><b>L'urgence s'apprécie.</b> Violences familiales, logement indigne, séparation en cours : ces situations restent examinées par une personne, jamais par une interrogation automatique.</li>
    <li><b>Une réponse vieillit.</b> L'attente peut durer des années : les questions sont posées au dépôt, puis de nouveau avant l'attribution.</li>
    <li><b>Des questions libres en diraient trop.</b> Interroger avec des seuils différents permettrait de reconstituer un revenu. Les questions et les seuils doivent être fixes et publics.</li>
    <li><b>Un « oui » peut rester sensible.</b> Savoir qu'un handicap est reconnu est déjà une information de santé : cette question n'est posée que si la personne demande un logement adapté.</li>
    <li><b>Les administrations sources restent à protéger.</b> Leurs bases demeurent, et les traces des interrogations doivent être limitées dans le temps.</li>
  </ul>
</section>

<section id="textes">
  <h2>Les textes à faire évoluer</h2>
  <ul class="points">
    <li><b>Code des relations entre le public et l'administration, article L. 114-8.</b> Il limite déjà les échanges aux données strictement nécessaires. Il pourrait préciser que, lorsqu'il suffit de vérifier une condition, seule l'indication qu'elle est remplie ou non est échangée.</li>
    <li><b>Même code, article D. 114-9-1.</b> Il liste qui communique quoi. L'administration fiscale, les organismes sociaux et France Travail y figurent. Il faudrait y ajouter les sources manquantes, dont les MDPH, et la forme « réponse ».</li>
    <li><b>Code de la construction et de l'habitation, article L. 441-2-1.</b> Il organise l'enregistrement des pièces dans le système national. Il pourrait n'y conserver que la réponse, sa date et sa source.</li>
    <li><b>Même code, articles R. 441-2-2 et R. 441-2-4, et arrêté du 22 décembre 2020.</b> La liste des pièces deviendrait une liste de questions.</li>
  </ul>
  <p class="col" style="margin-top:16px">Il existe un précédent. En Belgique, pour une prime liée au tarif social de l'énergie, la Banque Carrefour de la sécurité sociale indique seulement si une personne du ménage a un statut qui y ouvre droit, sans dire lequel ni de qui il s'agit.</p>
</section>

<section id="methode">
  <h2>Méthode et sources</h2>
  <p class="col">Les {nd} données viennent du Cerfa 14069*05 et de son annexe handicap. Le découpage est celui de FORM : une identité complète compte pour une ligne, chaque ressource mensuelle aussi. Les {np} types de pièces viennent de l'annexe de l'arrêté du 22 décembre 2020, regroupés, dans sa version issue des arrêtés du 19 avril 2022, du 20 avril 2023 et du 15 janvier 2026. Le devenir de chaque ligne et les {nq} questions sont une proposition de FORM, pas un projet de l'administration.</p>
  <p class="col">Le service en ligne national n'a pas été parcouru : il peut demander moins que le formulaire, ou le présenter autrement.</p>
  <ul class="points">
    <li><a href="../donnees/logement-social/donnees.csv" download>Données du formulaire (CSV)</a>, <a href="../donnees/logement-social/pieces.csv" download>pièces (CSV)</a>, <a href="../donnees/logement-social/questions.csv" download>questions (CSV)</a></li>
    <li><a href="https://www.formulaires.service-public.gouv.fr/cerfas/14069/05">Cerfa 14069*05</a> et <a href="https://sne.info.application.logement.gouv.fr/media/87/download">arrêté du 22 décembre 2020</a>, dont l'annexe a été <a href="https://www.drihl.ile-de-france.developpement-durable.gouv.fr/IMG/pdf/annexe_5.pdf">remplacée le 19 avril 2022</a>, puis modifiée en 2023 et 2026</li>
    <li><a href="https://www.anil.org/aj-numero-unique-demande-logement-social/">Données du système national d'enregistrement, analyse de l'ANIL</a></li>
    <li><a href="https://www.cnil.fr/sites/default/files/2025-11/logement_social-fiche04.pdf">CNIL, fiche sur l'instruction des demandes de logement social</a>, qui rappelle que la nature du handicap ne peut pas être collectée</li>
    <li><a href="https://esante.gouv.fr/produits-services/mdph">Système d'information commun des MDPH</a> et <a href="https://next.ink/news/97892-lidentite-numerique-a-francaise-didenum-a-franceconnect.htm">fonctionnement de l'identifiant FranceConnect</a></li>
    <li><a href="https://www.ksz.fgov.be/sites/default/files/assets/protection_des_donnees/deliberations/24_162_f332.pdf">Belgique, délibération n° 24/162 du 1er octobre 2024</a></li>
  </ul>
</section>
<footer>FORM 2026 · données publiques uniquement · aucune donnée au niveau du dossier</footer>
</div>
</body>
</html>
""".replace("@@DUREE@@", (D / "duree_film.txt").read_text(encoding="utf-8").strip())


if __name__ == "__main__":
    s = page()
    if PAGE.exists():  # la barre de navigation appartient à sync_nav.py
        m = re.search(r"<!-- nav:début -->.*?<!-- nav:fin -->", PAGE.read_text(encoding="utf-8"), re.S)
        if m:
            s = re.sub(r"<!-- nav:début -->.*?<!-- nav:fin -->", lambda _: m.group(0), s, flags=re.S)
    if "--check" in sys.argv:
        if not PAGE.exists() or PAGE.read_text(encoding="utf-8") != s:
            sys.exit("ÉCHEC : logement-social/index.html diffère de ses données (lancer scripts/logement_social.py)")
        print("logement-social/index.html : à jour")
    else:
        PAGE.write_text(s, encoding="utf-8")
        print(f"écrit : {len(DON)} données {dict(CD)}, {len(PJ)} pièces {dict(CP)}, {len(QU)} questions")
