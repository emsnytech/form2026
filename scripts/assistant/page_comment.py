#!/usr/bin/env python3
"""Produit trouver-sa-demarche-comment.html, la page « Comment ça marche » du répertoire des démarches.

    python3 scripts/assistant/page_comment.py           # écrit la page
    python3 scripts/assistant/page_comment.py --check   # n'écrit rien, sort en erreur (1) si la page diffère

La page réunit ce qui sert au lecteur averti et qui a quitté la page de recherche : le schéma des sources, ce qui manque
encore et la suite du projet, le fonctionnement de la recherche, la version avec assistant et son avertissement, les données
personnelles, l'appel à contribution. Aucun nombre n'y est écrit à la main : volumes et date de l'index viennent de
donnees/assistant/index_meta.json (build_index.py), le nombre de France services de france_services.json, les chiffres
d'Aides-territoires du rapport de la PR 69 (rapport_aides_territoires.md). Le cadre d'entrée est ensuite écrit par
scripts/sync_cadre.py entre ses marqueurs. Le nom du répertoire (nom affiché, titre, sous-titre, nom court) est relu dans
trouver-sa-demarche.html (bloc « nom-repertoire », seule constante du gabarit).
"""
import datetime, html, json, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
D = RACINE / "donnees" / "assistant"
PAGE = RACINE / "trouver-sa-demarche-comment.html"
DEPOT = "https://github.com/emsnytech/form2026"
# Note de projet : pièce jointe d'une release GitHub du dépôt (le PDF n'est pas versionné). Le lien répond une fois la
# release publiée par l'éditeur.
NOTE_PROJET = DEPOT + "/releases/download/trouver-sa-demarche-fiche-projet/Trouver_sa_demarche_fiche_projet.pdf"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def fmt(n):
    return f"{n:,}".replace(",", " ")


def date_court(iso):
    """« 22/11/2026 » (date d'export dans une boîte du schéma)."""
    return "/".join(reversed(iso.split("-"))) if iso else ""


def date_fr(iso):
    d = datetime.date.fromisoformat(iso)
    return f"{'1er' if d.day == 1 else d.day}&nbsp;{MOIS[d.month - 1]}&nbsp;{d.year}"


def nom_repertoire():
    page = (RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8")
    return json.loads(re.search(r'<script type="application/json" id="nom-repertoire">(.*?)</script>', page, re.S)[1])


def icones():
    """Le sprite des icônes (Tabler, MIT), relu dans la page produite par le gabarit : une seule source."""
    page = (RACINE / "trouver-sa-demarche.html").read_text(encoding="utf-8")
    m = re.search(r'<svg id="icones".*?</svg>', page, re.S)
    return m[0] if m else ""


def ico(nom, cls=""):
    return f'<svg class="ico{(" " + cls) if cls else ""}" aria-hidden="true" focusable="false"><use href="#ti-{nom}"/></svg>'


def section_symboles(meta):
    spp = meta.get("spp") or {}
    obs = html.escape(meta.get("observatoire") or "", quote=False)
    p = (meta.get("acc_plateformes") or {}).get("dn") or {}
    acc_dn = (f'<a href="{html.escape(p["url"])}">{html.escape(p["statut"])}, {html.escape(p["taux"]).replace(" ", "&nbsp;")}, '
              f'déclaration mise à jour le {date_fr(p["mise_a_jour"])}</a>') if p else "déclaration non relue"
    modes = [("device-laptop", "En ligne", "Démarche Numérique : toujours ; fiche service-public : un cas « En ligne » ou « Sur internet », ou renvoie à un service en ligne."),
             ("file-type-pdf", "Formulaire à remplir", "La fiche a un cas « Formulaire », ou renvoie à un cerfa ou à un formulaire."),
             ("building", "Au guichet", "La fiche a un cas « Sur place » ou « Au guichet »."),
             ("calendar-event", "Sur rendez-vous", "La fiche a un cas « Sur rendez-vous », ou son texte dit « sur rendez-vous » ou « prendre rendez-vous »."),
             ("mailbox", "À envoyer par courrier", "La fiche a un cas « Par courrier »."),
             ("at", "À envoyer par courriel", "La fiche a un cas « Par courriel » ou « Par mail », ou son texte dit d'envoyer « par courriel »." )]
    lignes = "".join(f'<li>{ico(i)} <b>{t}</b>&nbsp;: {html.escape(d[0].lower() + d[1:], quote=False)}</li>' for i, t, d in modes)
    acc = [("tc", "Accessible", "déclaration totalement conforme"), ("pc", "Accessibilité partielle (72&nbsp;%)", "partiellement conforme, avec le taux de l'audit"),
           ("nc", "Non conforme", "non conforme"), ("inconnue", "Accessibilité non connue", "aucune déclaration trouvée pour cette fiche ; ce n'est pas affiché sur la carte, mais en dernière ligne de «&nbsp;Avant de commencer&nbsp;» quand ce bloc existe pour une autre raison, et sinon dans le détail (bouton «&nbsp;?&nbsp;»)")]
    lacc = "".join(f'<li><span class="acc acc-{c}">{ico("accessible")} {t}</span>&nbsp;: {d}.</li>' for c, t, d in acc)
    vig = [("hourglass", "Délais de réponse signalés", "critère « Réactivité »"), ("phone-off", "Difficile à joindre", "critère « Relation »"),
           ("help-circle", "Explications jugées peu claires", "critère « Information/Explication »")]
    lvig = "".join(f'<li><span class="vig">{ico(i)}</span> <b>{t}</b>&nbsp;: {d}.</li>' for i, t, d in vig)
    return f"""
  <h2 id="symboles">Les symboles</h2>
  <p>Dans la ligne grise sous le titre d'une démarche, des symboles suivis d'un libellé court disent comment elle se fait et ce qui la simplifie, puis viennent la source et, après un filet, les signaux. Le bouton «&nbsp;?&nbsp;» au bout de la ligne déplie le détail de ces symboles&nbsp;: une ligne par symbole, qui commence par lui, en quelques mots (pour «&nbsp;En ligne&nbsp;», le site du service, lu dans son adresse). La source, sa date et la limite de chaque ligne sont dans son infobulle et ci-dessous, pas sur la carte.</p>
  <h3>«&nbsp;Avant de commencer&nbsp;»</h3>
  <p><strong>Trois niveaux</strong> (décision du 29 novembre 2026)&nbsp;: la ligne sous le titre (canal, connexion, date limite, accessibilité&nbsp;; la description en une phrase juste au-dessus, dépliable en entier)&nbsp;; «&nbsp;Avant de commencer&nbsp;»&nbsp;; la fiche détaillée, à venir (adresse et horaires du service, vigilances des usagers — en attendant dans le «&nbsp;?&nbsp;»). Aux deux premiers niveaux, une information ne s'affiche que si elle existe pour la démarche&nbsp;; «&nbsp;non renseigné&nbsp;» n'apparaît jamais. Sous chaque démarche, en une ligne, le contact de son service (nom, téléphone, courriel, «&nbsp;Voir sur la carte&nbsp;»).</p>
  <p>«&nbsp;Avant de commencer&nbsp;», bloc replié sous le bouton de la démarche, d'après les données de la démarche seulement&nbsp;: {ico("stopwatch")} la durée de remplissage (celle affichée par la page publique de la démarche, sinon calculée selon la règle de la plateforme&nbsp;: 10&nbsp;s par champ, 1&nbsp;min pour un SIRET, un numéro RNA, un IBAN ou un texte long, 3&nbsp;min pour une pièce jointe ou une carte, lecture des explications à 140 mots par minute, un champ facultatif compte moitié)&nbsp;; {ico("users")} le public visé («&nbsp;À qui s'adresse la démarche&nbsp;?&nbsp;» de la page publique, sinon le public de la démarche dans FORM)&nbsp;; {ico("file-text")} l'aperçu des questions en PDF, à lire avant de commencer et non à remplir (la mention «&nbsp;non adapté aux lecteurs d'écran&nbsp;» vient de la déclaration d'accessibilité de Démarche Numérique)&nbsp;; {ico("paperclip")} le nombre de pièces à joindre, dont la liste exacte se déplie (champs du descriptif ouvert&nbsp;; pour une fiche service-public, les documents à préparer)&nbsp;; {ico("database-import")} les données que le formulaire récupère&nbsp;; {ico("map-pin")} la France services la plus proche, commune connue (elle n'est plus répétée dans «&nbsp;Où aller&nbsp;»)&nbsp;; {ico("clock")} le lien vers les délais constatés&nbsp;; en une ligne, les liens déclarés par l'organisme, repris tels quels, sans être vérifiés&nbsp;: {ico("scale")} le cadre juridique (descriptif&nbsp;; pour une fiche, ses références Légifrance), {ico("lock")} le DPO (seulement s'il est déclaré pour la démarche&nbsp;: le croisement avec la liste des organismes ayant désigné un DPO auprès de la CNIL est reporté), {ico("file-info")} le guide de la démarche (sa page, les liens de téléchargement de la plateforme expirant), {ico("world")} le site de l'organisme (sauf s'il renvoie à Démarche Numérique)&nbsp;; {ico("map")} la présence d'une carte à manipuler. Une information ne s'affiche qu'à un seul endroit&nbsp;: ce que ce bloc porte n'est pas répété dans le détail du «&nbsp;?&nbsp;». Pour une démarche passée en nationale, la carte affiche l'entité qui la publie (base Sirene) et le détail rappelle l'organisme déclaré sur Démarche Numérique.</p>
  <h3>Comment faire</h3>
  <p class="symb-ex">{ico("device-laptop")} En ligne <span class="ou">ou</span> {ico("file-type-pdf")} Formulaire {ico("mailbox")} Par courrier <span class="ou">ou</span> {ico("building")} Au guichet&nbsp;: en ligne, ou un formulaire à envoyer par courrier, ou au guichet. Les symboles côte à côte se suivent dans une même voie&nbsp;; «&nbsp;ou&nbsp;» sépare des voies possibles. Trois voies au plus&nbsp;: en ligne, formulaire, guichet ou rendez-vous d'abord.</p>
  <ul class="symb-l">{lignes}</ul>
  <p><strong>Source et limites&nbsp;:</strong> les cas de chaque fiche de service-public.gouv.fr (DILA, licence ouverte), lus tels qu'ils sont structurés. Quand une voie ne vient que du texte de la fiche (courriel, rendez-vous), le détail le dit&nbsp;: à vérifier sur la fiche. Sans cas ni lien, aucun symbole n'est affiché. Le téléphone n'a pas de symbole.</p>
  <h3>Ce qui simplifie la démarche</h3>
  <ul class="symb-l"><li>{ico("key")} <b>FranceConnect</b>&nbsp;: on peut se connecter avec un compte de l'État que l'on a déjà (impots.gouv, ameli, La Poste…). affiché pour une démarche de Démarche Numérique destinée aux particuliers (la plateforme le propose partout, mais il identifie des personnes)&nbsp;; rien pour une démarche réservée aux collectivités, entreprises ou associations&nbsp;; pour une fiche service-public, seulement quand l'Observatoire de la qualité des démarches en ligne ({obs}) le déclare pour la démarche rattachée. Une seule icône, une clé, pour toute la famille&nbsp;; le nom précis est écrit à côté («&nbsp;FranceConnect&nbsp;» ou «&nbsp;FranceConnect+&nbsp;», la version à sécurité renforcée). ProConnect ne s'affiche pas&nbsp;: les données ne permettent pas encore de l'établir démarche par démarche.</li>
  <li>{ico("database-import")} <b>Données récupérées pour vous</b>&nbsp;: le formulaire de la démarche, sur Démarche Numérique, va chercher une partie des informations chez une autre administration ou dans un répertoire public&nbsp;: les informations sur l'entreprise à partir du SIRET (API Entreprise), sur l'association à partir du numéro RNA, sur la fondation à partir de son numéro, les coordonnées d'un établissement scolaire dans l'annuaire de l'Éducation nationale. Le détail dit laquelle.</li></ul>
  <p><strong>Source et limites&nbsp;:</strong> ces signaux ne s'affichent que quand c'est vrai&nbsp;; leur absence ne dit pas qu'une démarche est compliquée. En gris, comme la façon de faire&nbsp;: ce sont des faits, pas des alertes. Ce ne sont pas les logos officiels. Ne comptent pas&nbsp;: un IBAN (son format est vérifié, rien n'est récupéré), une habilitation DataPass de l'organisme (elle dit qu'il a le droit d'utiliser un service, pas que cette démarche le fait), le score «&nbsp;Dites-le-nous une fois&nbsp;» de l'Observatoire (il compte ce qui pourrait encore être prérempli).</p>
  <h3>Accessibilité</h3>
  <ul class="symb-l">{lacc}</ul>
  <p><strong>Source et limites&nbsp;:</strong> la déclaration d'accessibilité de la démarche dans l'Observatoire de la qualité des démarches en ligne (DINUM, {obs}), pour les démarches rattachées une à une à l'Observatoire (table relue par l'éditeur). Ailleurs, pour une fiche service-public, l'accessibilité est «&nbsp;non connue&nbsp;». Pour une démarche de Démarche Numérique, il n'y a jamais de taux par démarche&nbsp;: le répertoire donne celui de la plateforme, lu sur sa déclaration d'accessibilité publiée ({acc_dn}), pour une démarche type. Le taux peut être un peu différent selon la démarche, par exemple si elle contient une carte à manipuler&nbsp;: c'est alors signalé à part. Ce taux n'est pas celui de la démarche&nbsp;: il ne s'affiche pas sur la carte. Il vient en dernière ligne de «&nbsp;Avant de commencer&nbsp;» quand ce bloc existe pour une autre raison, et sinon dans le détail (bouton «&nbsp;?&nbsp;»)&nbsp;: jamais aux deux endroits. La couleur ne suffit jamais&nbsp;: le texte l'accompagne. En accessibilité partielle ou non conforme, «&nbsp;Avant de commencer&nbsp;» renvoie vers la France services la plus proche.</p>
  <h3>Délais constatés</h3>
  <p>Pour une démarche de Démarche Numérique, le répertoire renvoie vers la page statistiques publique de la démarche, où la plateforme calcule en direct les délais de traitement constatés. Son adresse est celle de la démarche, avec «&nbsp;commencer&nbsp;» remplacé par «&nbsp;statistiques&nbsp;». Le répertoire n'affiche aucun chiffre de délai et n'en calcule aucun. Le lien est dans «&nbsp;Avant de commencer&nbsp;» quand ce bloc existe pour une autre raison, et sinon dans le détail (bouton «&nbsp;?&nbsp;»)&nbsp;: jamais aux deux endroits. Pour les fiches service-public, il n'y a pas de source&nbsp;: rien n'est affiché.</p>
  <h3>Points de vigilance</h3>
  <ul class="symb-l">{lvig}</ul>
  <p><strong>Source et limites&nbsp;:</strong> Services Publics + (DITP), retours publiés depuis le {date_fr(spp.get("debut", ""))} (fichier du {date_fr(spp.get("date", ""))}). Un symbole n'apparaît qu'à partir de {spp.get("seuil_retours", 20)} retours sur la démarche, ou, quand elle n'est pas nommée, sur un ensemble plus large que le détail précise&nbsp;: l'organisme qui la publie (pour une préfecture, sans les retours sur les étrangers si la démarche ne les concerne pas), le domaine de l'ANTS (immatriculation, permis de conduire, passeports et cartes d'identité) ou les titres de séjour (ANEF) vers lequel renvoie la fiche&nbsp;: les deux critères le plus souvent cochés par les usagers dans leurs retours négatifs, chacun dans au moins {spp.get("seuil_motif", 5)} retours, deux symboles au plus, toujours en orange. <strong>L'échantillon est spontané et non représentatif</strong>&nbsp;: ce sont les personnes qui ont choisi d'écrire. Aucun texte d'usager n'est lu ni affiché&nbsp;; seuls les critères qu'ils cochent sont comptés. Dans le détail du «&nbsp;?&nbsp;», le nombre entre parenthèses est celui des retours négatifs qui cochent le critère&nbsp;; l'infobulle dit sur combien de retours, depuis quand, et si c'est tout l'organisme qui est compté.</p>
"""


def chiffres():
    meta = json.loads((D / "index_meta.json").read_text(encoding="utf-8"))
    nfs = len(json.loads((D / "france_services.json").read_text(encoding="utf-8"))["structures"])
    rap = (D / "rapport_aides_territoires.md").read_text(encoding="utf-8")
    aides = int(re.search(r"Aides publiées relevées[^:]*: (\d+)", rap)[1])
    vers_dn = int(re.search(r"^\| Démarche Numérique \| (\d+) \|", rap, re.M)[1])
    return meta, nfs, aides, vers_dn


# Palette, police, anneau de focus et bouton unique : commun.css (charte FORM 2026), liée dans le <head>. Aucune couleur en dur
# hors de la charte, aucun bouton redéfini (scripts/assistant/test_charte.py). Accessibilité : les trois couleurs de la page
# du répertoire (--acc-*, --vig), gardées hors charte par décision du 13 décembre 2026.
CSS = """:root{--acc-tc:#1B6B36;--acc-pc:#A14A06;--acc-nc:#B42318;--vig:#A14A06}
*,*::before,*::after{box-sizing:border-box}
html{background:var(--paper)}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 var(--police)}
a{color:var(--accent)}a:hover{color:var(--accent-fonce)}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.l{max-width:1120px;margin:0 auto;padding:0 24px}
.tete{border-bottom:1px solid var(--line)}
.tete .l{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding-top:12px;padding-bottom:12px}
.marque{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.marque a.nom{font-weight:600;font-size:17px;color:var(--ink);text-decoration:none;min-height:44px;display:inline-flex;align-items:center}
.marque a.nom{gap:0 10px}.marque .nom-st{font-weight:400;font-size:15px;color:var(--muted)}
.badge-demo{font-size:13px;color:var(--muted);border:1px solid var(--line2);border-radius:999px;padding:2px 10px;text-decoration:none}
.tete nav{display:flex;gap:4px 20px;flex-wrap:wrap;font-size:15px}
.tete nav a{min-height:44px;display:inline-flex;align-items:center}
.tete nav a[aria-current]{color:var(--ink);font-weight:600;text-decoration:none}
main.l{max-width:820px;padding-top:40px}
h1{margin:0 0 12px;font-size:clamp(28px,4.5vw,40px);line-height:1.2;font-weight:600}
h2{margin:44px 0 10px;font-size:22px;font-weight:600}
h3{margin:22px 0 6px;font-size:17px;font-weight:600}
.chapo{font-size:18px;color:var(--muted);margin:0}
.retour{display:inline-flex;align-items:center;min-height:44px;font-size:15px}
ul{padding-left:1.2em}li{margin:.35em 0}
code,main a{overflow-wrap:anywhere}
.urg-filet-l{margin:12px 0 0}.urg-filet{display:inline-flex;align-items:center;min-height:var(--cible-tactile)}
.sommaire{margin:20px 0 0;padding:14px 18px;border:1px solid var(--line2);border-radius:12px;font-size:15px}
.sommaire ul{margin:4px 0 0;columns:2;column-gap:32px}.sommaire li{margin:0;break-inside:avoid}.sommaire a{display:inline-flex;min-height:44px;align-items:center}
.sources{display:grid;grid-template-columns:1fr auto 1fr auto 1fr;gap:10px;align-items:center;margin:14px 0}
.sc-col{display:flex;flex-direction:column;gap:7px}
.sc-h{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted);margin:0 0 3px;font-weight:600}
.sc-group{display:flex;flex-direction:column;gap:6px;margin-bottom:6px}
.sc-tag{font-size:13px;color:var(--muted)}
.sc-box{background:var(--surface);border:1px solid var(--line2);border-left:4px solid var(--line2);border-radius:6px;padding:7px 9px;font-size:14px;line-height:1.35}
.sc-box b{display:block}.sc-box span{color:var(--muted)}
.sc-box.adm{border-left-color:var(--admin)}.sc-box.usa{border-left-color:var(--accent)}.sc-box.acc{border-left-color:var(--warn)}.sc-box.out{border-left-color:var(--ink)}
.sc-box.sc-avenir{border-style:dashed;border-left-style:dashed;opacity:.85}
.sc-arrow{font-size:22px;color:var(--muted)}
.sc-legende{font-size:13px;color:var(--muted);margin:3px 0 10px}
.sc-avenir-ex{display:inline-block;width:1.4rem;height:.8rem;border:1px dashed var(--muted);border-radius:3px;vertical-align:middle;margin-right:.3rem}
.avert{border-left:4px solid var(--warn);background:var(--warn-doux);padding:12px 16px;border-radius:0 8px 8px 0}
.pied{border-top:1px solid var(--line);margin-top:56px}
.pied .l{display:flex;gap:8px 24px;flex-wrap:wrap;padding-top:20px;padding-bottom:28px;font-size:13px;color:var(--muted)}
.ico{width:22px;height:22px;vertical-align:-5px;color:var(--muted)}
.symb-l{list-style:none;padding:0}.symb-l li{margin:.5em 0}
.ou{font-size:12px;color:var(--muted)}
.acc{font-weight:500}.acc .ico{color:currentColor}.acc-tc{color:var(--acc-tc)}.acc-pc{color:var(--acc-pc)}.acc-nc{color:var(--acc-nc)}.acc-inconnue{color:var(--muted)}
.vig .ico{color:var(--vig)}
@media (max-width:599px){.marque a.nom{flex-direction:column;align-items:flex-start;justify-content:center;line-height:1.25}.marque .nom-st{font-size:13px}}
@media (max-width:720px){.l{padding:0 16px}main.l{padding-top:24px}.sources{grid-template-columns:1fr}.sc-arrow{transform:rotate(90deg);justify-self:center}.sommaire ul{columns:1}}
"""


def page():
    meta, nfs, aides, vers_dn = chiffres()
    # Lieux : justice.json, sites_collectivites/, rdv_solidarites.json (dates et volumes lus dans les fichiers).
    ju = json.loads((D / "justice.json").read_text(encoding="utf-8"))
    nju, dju, dco = len(ju["lieux"]), ju["sources"]["structures"]["date"], ju["sources"]["competences"]["date"]
    ncomp = sum(len(g[-1].split()) for g in ju["competences"])
    dsi = json.loads((D / "sites_collectivites" / "75.json").read_text(encoding="utf-8"))["date"]
    rdv = json.loads((D / "rdv_solidarites.json").read_text(encoding="utf-8"))
    nrdv, drdv = len(rdv["departements"]), rdv["date_extraction"]
    # Contacts publiés : contacts_dn/ (Démarche Numérique) et contacts_sp.json (« Où s'adresser » des fiches).
    cdn = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((D / "contacts_dn").glob("*.json"))]
    ncdn, dcdn = sum(len(x["demarches"]) for x in cdn), max(x["date_extraction"] for x in cdn)
    dcsp = json.loads((D / "contacts_sp.json").read_text(encoding="utf-8"))["date_export"]
    med = json.loads((D / "mediation_numerique.json").read_text(encoding="utf-8"))
    nmed, dmed = len(med["lieux"]), med["date"]
    lim = json.loads((D / "limites_dn.json").read_text(encoding="utf-8"))
    nlim, nintr, nclos, dlim = len(lim["limites"]), len(lim["introuvables"]), len(lim.get("closes", {})), lim["date_extraction"]
    # Comptes lus dans l'index (aucun chiffre écrit à la main) : cerfa, rattachements Observatoire, vigilances.
    idx = json.loads((D / "index.json").read_text(encoding="utf-8"))
    n = {"cerfa": sum(1 for r in idx if r.get("cerfa")), "obs": sum(1 for r in idx if r.get("obs")), "spp": sum(1 for r in idx if r.get("spp"))}
    # Parcourir par département : référentiel des services (services_dn.json, services_dn.py), comptes lus dans le fichier.
    sdn = json.loads((D / "services_dn.json").read_text(encoding="utf-8"))
    nsv = sum(1 for x in sdn["services"] if x[4] != "nat")
    nlx = sum(len(x[6]) for x in sdn["services"] if x[4] != "nat")
    nsl = sum(1 for x in sdn["services"] for e in x[7] if e[1] < 0)
    nsdem, dsdn = sum(len(x[7]) for x in sdn["services"]), sdn["date"]
    ndl = sum(1 for r in idx if r.get("dl"))   # démarches dont le moteur lit le département du lieu (champ dl, PR G)
    nom = {k: html.escape(v, quote=False) for k, v in nom_repertoire().items()}
    ndn, nsp, date = meta["demarches_en_ligne"], meta["fiches"], date_fr(meta["date_export"])
    date_dila = f", export du {date_fr(meta['date_export_dila'])}" if meta.get("date_export_dila") else ""
    avenir = '<span class="sr-only"> (étudié ou en cours d\'intégration)</span>'
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Comment ça marche — {nom['nom']}</title>
<meta name="description" content="{nom['sous_titre']} Ce que fait le répertoire, sources, limites, version avec assistant et données personnelles.">
<link rel="stylesheet" href="commun.css">
<style>
{CSS}</style>
</head>
<body>
<!-- Page produite par scripts/assistant/page_comment.py : ne pas modifier à la main. -->
{icones()}
<header class="tete"><div class="l">
  <div class="marque">
    <a class="nom" href="trouver-sa-demarche.html"><span class="nom-m">{nom['nom']}</span> <span class="nom-st">{nom['titre']}</span></a>
    <a class="badge-demo" href="./">Démonstrateur FORM 2026</a>
  </div>
  <nav aria-label="Liens du démonstrateur">
    <a href="trouver-sa-demarche.html">Chercher une démarche</a>
    <a href="trouver-sa-demarche-comment.html" aria-current="page">Comment ça marche</a>
    <a href="#contribuer">Contribuer</a>
  </nav>
</div></header>

<main class="l">
  <h1>Comment ça marche</h1>
  <p class="chapo">{nom['sous_titre']}</p>
  <p><a class="retour" href="trouver-sa-demarche.html">← Revenir à la recherche</a></p>

  <h2 id="role">Ce que fait le répertoire, et ce qu'il ne fait pas</h2>
  <ul>
    <li><strong>Ce que fait le répertoire&nbsp;:</strong> il recense les démarches en ligne de l'État, des opérateurs et, quand elles y sont publiées, des collectivités&nbsp;; il les situe (nationale, départementale)&nbsp;; il indique le guichet compétent et la France services la plus proche&nbsp;; il est mis à jour depuis les données ouvertes (index du {date}).</li>
    <li><strong>Ce qu'il ne fait pas&nbsp;:</strong> il ne dit pas si vous avez droit à une aide&nbsp;; il ne calcule ni montant ni condition de ressources&nbsp;; il ne choisit pas à votre place quand il n'est pas sûr.</li>
    <li id="utiliser-avec-votre-ia"><strong>Pour une réponse contextualisée&nbsp;:</strong> les assistants d'IA expliquent mieux une situation. Ce répertoire leur sera bientôt accessible, pour qu'ils trouvent le bon formulaire au lieu de le deviner. <a id="lien-votre-ia" hidden>Utiliser avec votre IA</a></li>
  </ul>
  <p class="urg-filet-l"><a class="urg-filet" href="trouver-sa-demarche.html#numeros-utiles">Victime ou témoin de violences&nbsp;?</a></p>

  <nav class="sommaire" aria-label="Sur cette page"><b>Sur cette page</b><ul>
    <li><a href="#role">Ce que fait le répertoire</a></li>
    <li><a href="#sources">Sources et limites</a></li>
    <li><a href="#symboles">Les symboles</a></li>
    <li><a href="#recherche">Comment la recherche fonctionne</a></li>
    <li><a href="#parcourir">Parcourir par département</a></li>
    <li><a href="#ia">La version avec assistant</a></li>
    <li><a href="#donnees">Données personnelles</a></li>
    <li><a href="#contribuer">Contribuer</a></li>
  </ul></nav>

  <h2 id="sources">Sources et limites</h2>
  <p><strong>Ce que le répertoire couvre&nbsp;:</strong> il relie, pour chaque recherche, les démarches en ligne publiées par l'administration et les lieux où s'adresser près de chez vous.</p>
<figure class="sources" aria-labelledby="sources-titre">
  <figcaption id="sources-titre" class="sr-only">Schéma des sources de données du répertoire, de gauche à droite : sources ouvertes, traitement FORM, ce que vous obtenez</figcaption>
  <div class="sc-col">
    <h3 class="sc-h">Sources ouvertes</h3>
    <div class="sc-group">
      <span class="sc-tag">Les démarches</span>
      <div class="sc-box adm"><b>Démarche Numérique</b><span>{fmt(ndn)} démarches en ligne publiées (DINUM) · {date_court(meta["date_export"])}</span></div>
      <div class="sc-box adm"><b>service-public.gouv.fr</b><span>{fmt(nsp)} fiches et ressources, dont {fmt(n["cerfa"])} cerfa, et actualités (DILA) · {date_court(meta.get("date_export_dila", ""))}</span></div>
      <div class="sc-box adm"><b>Base FORM 2026</b><span>champs, pièces à joindre, pré-remplissage</span></div>
    </div>
    <div class="sc-group">
      <span class="sc-tag">La qualité de service</span>
      <div class="sc-box adm"><b>Observatoire de la qualité (DINUM)</b><span>{fmt(n["obs"])} démarches rattachées · accessibilité, FranceConnect · {html.escape(meta.get("observatoire", ""))}</span></div>
      <div class="sc-box adm"><b>Services Publics + (DITP)</b><span>{fmt(n["spp"])} démarches avec vigilance · retours d'usagers sur deux ans</span></div>
      <div class="sc-box adm sc-avenir"><b>Habilitations DataPass (DINUM)</b><span>FranceConnect, API : étudiées, non affichées</span>{avenir}</div>
    </div>
    <div class="sc-group">
      <span class="sc-tag">Les lieux</span>
      <div class="sc-box usa"><b>Annuaire de l'administration (DILA)</b><span>guichets, horaires, contacts officiels · en direct</span></div>
      <div class="sc-box usa"><b>France services (ANCT) · API Géo</b><span>{fmt(nfs)} structures d'accompagnement · communes</span></div>
      <div class="sc-box usa"><b>Structures de la Justice (ministère de la Justice)</b><span>{fmt(nju)} lieux de justice · juridiction compétente par commune · {date_court(dju)}</span></div>
      <div class="sc-box usa"><b>Présence numérique des territoires (ANCT)</b><span>site officiel des collectivités · {date_court(dsi)}</span></div>
    </div>
    <div class="sc-group">
      <span class="sc-tag">Les financeurs</span>
      <div class="sc-box adm sc-avenir"><b>Aides-territoires (ANCT)</b><span>financeurs des collectivités</span>{avenir}</div>
    </div>
  </div>
  <div class="sc-arrow" aria-hidden="true">→</div>
  <div class="sc-col">
    <h3 class="sc-h">Traitement FORM</h3>
    <div class="sc-box acc"><b>Nettoyage</b><span>démarches de test, fermées ou réservées aux agents écartées&nbsp;; contacts personnels masqués</span></div>
    <div class="sc-box acc"><b>Portée</b><span>nationale, départementale ou locale&nbsp;; corrections validées</span></div>
    <div class="sc-box acc"><b>Comment faire</b><span>modes lus dans les fiches : en ligne, formulaire, courrier, guichet…</span></div>
    <div class="sc-box acc"><b>Qualité rattachée</b><span>accessibilité, vigilances, simplicité : seuils et validations</span></div>
    <div class="sc-box acc"><b>Actualité</b><span>échéances et nouveautés proposées, puis validées par l'éditeur</span></div>
    <div class="sc-box acc"><b>Recherche</b><span>vos mots traduits en vocabulaire administratif</span></div>
  </div>
  <div class="sc-arrow" aria-hidden="true">→</div>
  <div class="sc-col">
    <h3 class="sc-h">Ce que vous obtenez</h3>
    <div class="sc-box out"><b>La démarche</b><span>et comment la faire, d'un coup d'œil</span></div>
    <div class="sc-box out"><b>Avant de commencer</b><span>questions, pièces, «&nbsp;rien à faire&nbsp;»</span></div>
    <div class="sc-box out sc-avenir"><b>Règle de réponse</b><span>silence vaut accord ou rejet</span>{avenir}</div>
    <div class="sc-box out"><b>Ce qui simplifie</b><span>FranceConnect, données récupérées pour vous</span></div>
    <div class="sc-box out"><b>Points d'attention</b><span>accessibilité connue, vigilances signalées</span></div>
    <div class="sc-box out"><b>La fiche officielle</b><span>pour comprendre ses droits</span></div>
    <div class="sc-box out"><b>Où aller</b><span>guichet compétent, France services la plus proche, carte</span></div>
    <div class="sc-box out"><b>Les démarches d'actualité</b><span>sur l'accueil, avec leur date de sortie</span></div>
    <div class="sc-box out"><b>Délais constatés</b><span>lien vers les statistiques de la démarche</span></div>
  </div>
</figure>
  <p class="sc-legende"><span class="sc-avenir-ex" aria-hidden="true"></span> En pointillés&nbsp;: étudié ou en cours d'intégration. Chiffres de l'index du {date}.</p>
  <p><strong>Ce qui manque encore&nbsp;:</strong> les démarches des autres sites publics, celles qui restent sur papier ou par courriel, et celles qu'aucune fiche ne présente. Pour les aides aux collectivités, la plupart des financeurs passent par leur propre portail&nbsp;: sur {fmt(aides)} aides recensées par Aides-territoires, {fmt(vers_dn)} renvoient vers Démarche Numérique.</p>
  <p><strong>La suite du projet&nbsp;:</strong> indexer les services publics en ligne, d'abord ceux de l'État et de ses opérateurs, puis ceux des collectivités.</p>
  <!-- cadre:début -->
  <!-- cadre:fin -->

{section_symboles(meta)}
  <h2 id="recherche">Comment la recherche fonctionne</h2>
  <ul>
    <li><strong>Recherche&nbsp;:</strong> une recherche locale (BM25, dans votre navigateur) interroge le répertoire. Dans la version avec assistant, l'IA (Claude) reformule votre situation en vocabulaire administratif, lance plusieurs recherches, ouvre le détail des résultats et rédige une réponse. Chaque élément cité renvoie à sa source&nbsp;; aucune adresse n'est inventée. Sans assistant, la recherche simple donne les mêmes cartes, le même «&nbsp;Où aller&nbsp;» et les mêmes liens&nbsp;; elle ne cite qu'une phrase tirée de la fiche officielle, jamais un texte rédigé.</li>
    <li><strong>Ce qui est propre à FORM&nbsp;:</strong> pour une démarche en ligne, le nombre de champs, les pièces justificatives demandées, les données préremplies (SIRET, RNA, IBAN, quotient familial…) et le volume de dossiers déposés&nbsp;; le rattachement aux moments de vie&nbsp;; le lien entre fiche service-public et formulaire en ligne quand il existe.</li>
    <li><strong>Limites&nbsp;:</strong> le répertoire ne couvre que ce qui est publié en open data. Les téléservices des autres sites publics (impots.gouv, CAF, ANTS…) n'y figurent que lorsqu'une fiche service-public y renvoie, et les démarches encore sur papier ou par courriel n'y sont pas. Une démarche locale n'est pertinente que pour son territoire. Le répertoire oriente&nbsp;; il ne dit pas si vous avez droit à une aide.</li>
    <li><strong>Où aller&nbsp;:</strong> votre code postal donne votre commune (API Géo de l'État). Le service local compétent pour votre commune vient de l'Annuaire de l'administration (DILA), interrogé avec le code de la commune et le type de guichet&nbsp;; la France services la plus proche, de la liste des structures labellisées (ANCT). Les téléphones et adresses électroniques affichés sont ceux que ces deux sources publient pour chaque service.</li>
    <li><strong>Données&nbsp;:</strong> descriptif des démarches publiées sur demarche.numerique.gouv.fr (data.gouv.fr, extraction du {date}), base FORM&nbsp;2026 (champs et pièces justificatives, codification des publics et moments de vie), fiches de service-public.gouv.fr (DILA, licence ouverte{date_dila}). Les adresses électroniques et numéros de téléphone sont retirés de l'index.</li>
    <li><strong>Accueil&nbsp;:</strong> «&nbsp;Les plus demandées&nbsp;» croise l'Observatoire de la qualité des démarches en ligne (DINUM) et les volumes de dossiers du descriptif, variantes départementales regroupées&nbsp;; «&nbsp;À la une&nbsp;» réunit les démarches publiées depuis moins de 30&nbsp;jours et celles de saison, classées par urgence, dossiers déposés et échéance. Les deux listes sont proposées par la mise à jour, puis validées par l'éditeur.</li>
  </ul>

  <h2 id="lieux">Où aller, contacts utiles et carte</h2>
  <ul>
    <li><strong>Contact de la démarche&nbsp;:</strong> dans le bloc de chaque démarche («&nbsp;Votre démarche&nbsp;», «&nbsp;Démarches possibles&nbsp;»), le contact publié pour elle&nbsp;: pour une démarche de Démarche Numérique, le service qui la gère, tel que sa page publique l'affiche (nom, adresse, page de contact, courriel, téléphone, horaires&nbsp;; {fmt(ncdn)} démarches, relevé du {date_court(dcdn)})&nbsp;; pour une fiche service-public, sa rubrique «&nbsp;Où s'adresser&nbsp;» (DILA, export du {date_court(dcsp)}). Les contacts sont repris tels que publiés, sauf les noms d'agents précédés d'une civilité, les valeurs de remplissage (huit derniers chiffres identiques, ou suite de paires), les courriels d'un domaine d'exemple ou «&nbsp;ne-pas-repondre&nbsp;» et les adresses sans code postal ni voie. Une adresse avec code postal est placée sur la carte quand le géocodage de la Géoplateforme (IGN) est sûr (score d'au moins 0,6, même code postal)&nbsp;: «&nbsp;Voir sur la carte&nbsp;» dans le bloc.</li>
    <li><strong>Contacts utiles&nbsp;:</strong> ensuite, le guichet de l'Annuaire de l'administration pour votre commune (pour une démarche nationale, même quand elle publie son contact&nbsp;; une démarche locale qui publie le sien n'en a pas). Le lien vers la recherche de l'Annuaire ne vient qu'en dernier recours, quand aucun contact n'est publié.</li>
    <li><strong>Date limite de dépôt&nbsp;:</strong> lue sur la page publique de la démarche («&nbsp;Date limite&nbsp;: …&nbsp;», saisie par l'administration&nbsp;; {fmt(nlim)} démarches, relevé du {date_court(dlim)})&nbsp;: «&nbsp;Dépôt jusqu'au JJ/MM/AAAA&nbsp;». La démarche disparaît de la page dès la date passée, ou dès que sa page publique la dit close ou introuvable ({fmt(nclos)} closes et {fmt(nintr)} introuvables au dernier relevé), sans attendre la mise à jour suivante. Le descriptif ouvert ne publie pas cette date (seulement la date de fermeture, une fois la démarche close). Les fiches service-public n'ont pas de date limite ni de période de dépôt structurée.</li>
    <li><strong>Service compétent&nbsp;:</strong> celui que l'Annuaire de l'administration (DILA) donne pour votre commune, selon le type de guichet de la démarche (table <a href="{DEPOT}/blob/main/donnees/assistant/types_guichets.json">types_guichets.json</a>). Une démarche de la préfecture, de la Caf, de la CPAM ou du département n'est jamais envoyée vers le département voisin, même plus proche&nbsp;: la compétence vient de l'Annuaire, pas de la distance. Les France services, elles, sont les plus proches à vol d'oiseau, sans limite de département.</li>
    <li><strong>Se faire aider&nbsp;:</strong> à côté des France services, le lieu d'accompagnement au numérique le plus proche de votre commune (tous ne sont pas des lieux de médiation numérique au sens strict), sans limite de département, parmi ceux qui aident aux démarches administratives ({fmt(nmed)} lieux, Cartographie nationale des lieux de médiation numérique, {date_court(dmed)}), hors France services&nbsp;; Aidants Connect, prise de rendez-vous, lieu itinérant ou payant quand la source le dit.</li>
    <li><strong>Lieux de justice&nbsp;:</strong> tribunal judiciaire, tribunal de proximité et conseil de prud'hommes compétents pour votre commune selon la liste du ministère de la Justice ({fmt(ncomp)} communes, {date_court(dco)})&nbsp;; adresse, coordonnées et téléphone des données géocodées des structures de la Justice ({fmt(nju)} lieux, {date_court(dju)})&nbsp;; lien vers la fiche de l'Annuaire. Les maisons de justice et du droit et les points-justice de votre commune viennent de l'Annuaire, qui ne publie pas leur adresse&nbsp;: ils sont listés, sans point sur la carte. Les points-justice des établissements pénitentiaires ne sont pas proposés.</li>
    <li><strong>Site de la collectivité&nbsp;:</strong> pour une démarche de la commune, de l'intercommunalité ou du département, le nom du service mène au site officiel déclaré dans les données de la présence numérique des territoires (ANCT, {date_court(dsi)})&nbsp;; sans site déclaré, à la fiche de l'Annuaire.</li>
    <li><strong>Rendez-vous en ligne&nbsp;:</strong> pour une démarche du département, un lien vers le parcours public de RDV Solidarités, quand le département y propose un motif qui s'y rapporte ({nrdv} départements, relevé du {date_court(drdv)}). Les lieux de RDV Service Public et de RDV Solidarités ne sont pas affichés&nbsp;: la plateforme ne publie pas les motifs reçus par chaque lieu.</li>
    <li><strong>Carte&nbsp;:</strong> bouton «&nbsp;Voir sur la carte&nbsp;» à la fin de «&nbsp;Contacts utiles&nbsp;», dès que votre commune est connue&nbsp;; votre code postal se donne sous la question, seul endroit où il est demandé. Elle reprend les lieux listés qui ont des coordonnées (guichets de l'Annuaire, lieux de justice, CCAS, France services), avec votre commune comme repère&nbsp;; le contact publié par une démarche n'y figure pas, faute de coordonnées. Fond&nbsp;: Plan IGN de la Géoplateforme (IGN), OpenStreetMap si le Plan IGN ne répond pas&nbsp;; bibliothèque Leaflet, chargée à l'ouverture de la carte. La liste reste la référence. La version avec assistant n'a pas de carte&nbsp;: son bouton «&nbsp;Voir sur la carte&nbsp;» ouvre cette page dans un nouvel onglet, avec la démarche et la commune déjà choisies. Seuls le numéro de la démarche et le code de la commune passent dans l'adresse, au clic (par exemple <code>trouver-sa-demarche.html#d=DN-69348&amp;c=44109</code>).</li>
    <li><strong>Téléphones et adresses électroniques&nbsp;:</strong> ceux que ces sources publient en données ouvertes pour chaque service, jamais écrits à la main.</li>
  </ul>

  <h2 id="parcourir">Parcourir par département, et carte des services</h2>
  <ul>
    <li><strong>Services&nbsp;:</strong> «&nbsp;Parcourir les démarches de mon département&nbsp;» regroupe les démarches en ligne locales ({fmt(nsdem)} démarches, descriptif du {date_court(dsdn)}) par service ({fmt(nsv)} services), puis par lieu, puis par démarche&nbsp;; l'intitulé que l'administration a saisi reste écrit sous chaque démarche. Un service, c'est l'organisme identifié par son SIRET quand celui-ci est sûr (Annuaire de l'administration, DILA&nbsp;; Sirene, INSEE), sinon par l'intitulé de la démarche, dans le département de son lieu. Quand l'intitulé, le nom du service saisi et l'adresse contredisent ensemble le SIRET, ils l'emportent&nbsp;; quelques cas sont tranchés à la main (<a href="{DEPOT}/blob/main/donnees/assistant/services_corrections.json">services_corrections.json</a>).</li>
    <li><strong>Département&nbsp;:</strong> celui de l'adresse publiée (code postal, ou point sur la carte), jamais celui de l'établissement du SIRET&nbsp;: une démarche d'un service régional apparaît dans le département où il siège. Les pastilles «&nbsp;Service régional&nbsp;» et «&nbsp;Plusieurs départements&nbsp;» disent que le service sert un territoire plus large&nbsp;; le filtre «&nbsp;Zone&nbsp;» les isole. Les opérateurs et administrations centrales dont le siège est dans le département sont dans un bloc replié, hors de la carte&nbsp;; les opérateurs nationaux que les données ne distinguent pas d'un service local y portent la pastille «&nbsp;Opérateur national&nbsp;» (liste relue par l'éditeur, <code>donnees/assistant/operateurs_nationaux.json</code>). Les démarches dont la portée n'est pas déterminée sont listées à part.</li>
    <li><strong>Département du lieu, dans la recherche&nbsp;:</strong> pour {fmt(ndl)} démarches locales, le département déclaré par Démarche Numérique (celui de l'établissement du SIRET) n'est pas celui du service qui les traite&nbsp;; la recherche, le filtre «&nbsp;Dans mon département&nbsp;» et «&nbsp;Où aller&nbsp;» retiennent alors le département du lieu du service, quand il est sûr (service identifié par son SIRET, adresse publiée par la démarche, ni service régional ou national, ni titre qui nomme l'autre département).</li>
    <li><strong>Filtre «&nbsp;Ministère&nbsp;»&nbsp;:</strong> le ministère que l'administrateur de chaque démarche a déclaré dans Démarche Numérique (catalogue FORM et zones du descriptif), regroupé par la table éditoriale <code>ministeres.json</code>&nbsp;: les intitulés de gouvernements successifs forment une seule famille, une démarche qui déclare plusieurs ministères compte pour chacun, et rien n'est déduit quand il manque («&nbsp;Non renseigné&nbsp;»). La carte de France suit le filtre, en démarches ou en dossiers déposés.</li>
    <li><strong>Lieux&nbsp;:</strong> le point vient, dans l'ordre, de l'adresse publiée par la démarche (géocodage de la Géoplateforme, IGN), de la même adresse publiée ailleurs, du lieu principal du service, de l'Annuaire de l'administration, puis de Sirene (établissement ouvert seulement). Les lieux d'un service à moins de 200&nbsp;m sont réunis&nbsp;; sur la carte, un marqueur réunit les lieux à moins de 80&nbsp;m ({fmt(nlx)} lieux de services). Une adresse de gestion (TSA, centre de traitement, boîte CS d'un autre département) n'a pas de point&nbsp;: ces démarches, et celles sans adresse, sont dans «&nbsp;Adresse non localisée&nbsp;» ({fmt(nsl)} démarches).</li>
    <li><strong>Cartes&nbsp;:</strong> la carte de France est un dessin (un lien par département, encarts pour les outre-mer et la petite couronne)&nbsp;; une seule teinte, plus foncée quand le département a plus de démarches (aucune, 1 à 25, 26 à 75, 76 à 150, plus de 150), double le nombre de démarches que dit le nom de chaque lien, et «&nbsp;aucune démarche&nbsp;» est hachuré. La carte du département s'ouvre à la demande&nbsp;: fond Plan IGN de la Géoplateforme, OpenStreetMap si le Plan IGN ne répond pas&nbsp;; bibliothèque Leaflet, chargée à l'ouverture. Chaque marqueur se choisit au clavier (Tab, puis Entrée) et affiche ses services et leurs démarches à côté de la carte&nbsp;; sa forme dit l'échelon (cercle&nbsp;: départemental ou local&nbsp;; losange&nbsp;: régional ou plusieurs départements&nbsp;; triangle&nbsp;: établissement&nbsp;; carré numéroté&nbsp;: plusieurs services au même lieu). Les contacts publiés par les démarches se lisent à la demande. La liste reste la référence&nbsp;; la version avec assistant n'a pas de carte et renvoie à cette page (par exemple <code>trouver-sa-demarche.html#carte-45</code>).</li>
  </ul>

  <h2 id="ia">La version avec assistant</h2>
  <p><strong>Version de test&nbsp;: un assistant d'IA (Claude) interroge le répertoire pour vous.</strong> L'IA reformule votre question et rédige la réponse&nbsp;; les démarches, les liens et les guichets viennent du répertoire. À vérifier auprès de l'organisme cité.</p>
  <p>L'assistant fonctionne pour l'instant avec Claude, le modèle d'Anthropic. Il faut un compte Claude&nbsp;: vos questions sont traitées par Anthropic sous votre propre compte, selon ses conditions d'utilisation et vos réglages de confidentialité, exactement comme si vous posiez la question directement à Claude. FORM 2026 ne reçoit ni ne conserve vos questions. L'objectif est que chacun puisse choisir son assistant d'IA&nbsp;: le répertoire est ouvert et pourra être interrogé par n'importe quel assistant (Albert, Mistral, Claude…). La recherche simple et les exemples préparés ne font appel à aucune IA.</p>
  <ul>
    <li>C'est une version de test, publiée hors du site FORM, sur claude.ai.</li>
    <li>L'assistant fonctionne avec Claude, le modèle d'Anthropic&nbsp;: il faut un compte Claude, et vos questions sont décomptées de ce compte, selon les <a href="https://www.anthropic.com/legal/consumer-terms" target="_blank" rel="noopener">conditions d'utilisation d'Anthropic</a>.</li>
    <li>Vos questions sont envoyées au modèle&nbsp;: n'y indiquez ni nom, ni numéro de dossier, ni coordonnées.</li>
    <li>L'assistant oriente et peut se tromper&nbsp;: vérifiez toujours sur la fiche ou la démarche citée. Il ne dit pas si vous avez droit à une aide.</li>
    <li>Sur claude.ai, la page ne peut appeler aucun service extérieur&nbsp;: la commune est reconnue dans votre question, «&nbsp;Où aller&nbsp;» donne les France services les plus proches et un lien vers l'Annuaire de l'administration pour votre commune, sans code postal.</li>
    <li>Le nombre de questions libres est limité par visite. La recherche simple et les exemples préparés restent disponibles sans IA, ici comme là-bas.</li>
  </ul>
  <p class="avert"><strong>Avertissement.</strong> Ce démonstrateur est expérimental et fourni à titre d'information. Ses réponses ne sont ni un conseil juridique ni une décision administrative&nbsp;: vérifiez-les auprès de la source officielle citée. L'éditeur du démonstrateur ne saurait être tenu responsable de l'usage qui est fait des réponses, ni du traitement des questions par le fournisseur d'IA.</p>

  <h2 id="donnees">Données personnelles</h2>
  <ul>
    <li>Décrivez votre situation sans donnée personnelle&nbsp;: ni nom, ni numéro (sécurité sociale, titre de séjour, IBAN, téléphone), ni adresse précise, ni information de santé. Une commune suffit&nbsp;: n'indiquez ni votre adresse ni votre nom. Les numéros et adresses électroniques reconnus sont retirés avant l'envoi.</li>
    <li>La recherche simple fonctionne dans votre navigateur&nbsp;: le texte de votre question n'est jamais envoyé.</li>
    <li>Pour trouver votre commune, le code postal que vous tapez est envoyé à l'API Géo de l'État.</li>
    <li>Pour trouver les guichets, le code de votre commune (celle du code postal, ou celle que nomme votre question) et le type de guichet déduit de votre question (mairie, préfecture, gendarmerie…) sont envoyés à l'Annuaire de l'administration (DILA).</li>
    <li>Quand un encart d'urgence s'affiche (violences) ou le bloc sur un enfant perdu ou introuvable, rien n'est envoyé à ces deux services à partir de votre question. Dans l'encart sur les violences, si vous cliquez sur «&nbsp;Voir les lieux d'aide près de chez vous&nbsp;», puis sur «&nbsp;Chercher&nbsp;», votre commune ou votre code postal leur est transmis, avec toujours les trois mêmes types de lieux&nbsp;: commissariat, gendarmerie et centre d'information sur les droits des femmes et des familles.</li>
    <li>Quand vous ouvrez une carte, la zone affichée est envoyée à l'IGN (Géoplateforme), ou à OpenStreetMap si l'IGN ne répond pas. Le programme qui dessine la carte (Leaflet) est téléchargé depuis cdnjs (Cloudflare), qui ne reçoit ni votre question ni la zone.</li>
    <li>Dans la version avec assistant, vos questions sont traitées par Anthropic sous votre compte Claude&nbsp;; FORM 2026 ne les reçoit ni ne les conserve.</li>
  </ul>

  <h2 id="contribuer">Contribuer</h2>
  <p>Le répertoire est ouvert&nbsp;: le code, l'index et les listes de l'accueil sont publiés dans le dépôt du projet. Une démarche mal classée, un guichet erroné, une démarche de saison oubliée, une situation que la recherche ne comprend pas&nbsp;: signalez-le, ou proposez une correction.</p>
  <p><a class="bouton" href="{DEPOT}/issues" target="_blank" rel="noopener">Signaler ou proposer une correction</a></p>
  <p><a href="{NOTE_PROJET}">Note de projet (PDF)</a></p>
  <p>Une démarche en ligne manque&nbsp;? <a href="{DEPOT}/issues/new?template=signaler-demarche.yml" target="_blank" rel="noopener">Signalez-la</a>&nbsp;: nom de la démarche, organisme et lien suffisent.</p>
  <p>Pour un service, le contact affiché sous un guichet a son propre lien «&nbsp;Signaler une erreur&nbsp;», vers la source officielle qui le publie.</p>
</main>

<footer class="pied"><div class="l">
  <span>Démonstrateur indépendant, non officiel. Vérifiez toujours auprès de l'organisme cité.</span>
  <a href="#sources">Sources et limites</a>
  <a href="#donnees">Données personnelles</a>
</div></footer>
</body>
</html>
"""


def main():
    nouveau = page()
    actuel = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    # Le cadre d'entrée appartient à sync_cadre.py : la comparaison porte sur le reste de la page.
    sans_cadre = lambda t: re.sub(r"<!-- cadre:début -->.*?<!-- cadre:fin -->", "<!-- cadre -->", t, flags=re.S)
    if sans_cadre(nouveau) == sans_cadre(actuel):
        print(f"{PAGE.name} : à jour."); return 0
    if "--check" in sys.argv:
        print(f"{PAGE.name} : diffère de ce que produit scripts/assistant/page_comment.py"); return 1
    if "<!-- cadre:début -->" in actuel:
        cadre = re.search(r"<!-- cadre:début -->.*?<!-- cadre:fin -->", actuel, re.S)[0]
        nouveau = re.sub(r"<!-- cadre:début -->.*?<!-- cadre:fin -->", lambda m: cadre, nouveau, flags=re.S)
    PAGE.write_text(nouveau, encoding="utf-8"); print(f"écrit : {PAGE.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
