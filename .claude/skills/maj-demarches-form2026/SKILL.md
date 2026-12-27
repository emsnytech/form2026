---
name: maj-demarches-form2026
description: "Contrat de PR de tout le dépôt form2026-site, à lire avant toute modification, branche ou PR dans ce dépôt, mise à jour des données ou non ; et mise à jour des données FORM 2026 : le répertoire « Où faire sa démarche ? » (index, fiches DILA, contacts, lieux, sélections de l'accueil, Services Publics+) et le catalogue des démarches (app_demarches, mix du compteur) à partir des exports data.gouv.fr. Utiliser avant tout travail dans le dépôt form2026-site (correctif, page, test, données, PR), et quand l'utilisateur demande la mise à jour du répertoire, de « Où faire sa démarche », la maj des référentiels ou des sources, la mise à jour hebdomadaire ou mensuelle, de rafraîchir ou actualiser le catalogue des démarches ou les démarches publiées, ou dit 'mise à jour mensuelle du catalogue' / 'maj demarches data.gouv' / 'maj.py'."
---

<!-- Copie de référence : form2026-site/.claude/skills/maj-demarches-form2026/SKILL.md (versionnée). La copie de
     ~/Documents/cartographie/.claude/skills/ doit lui rester identique : scripts/test_maj.py le vérifie (diff) quand elle existe. -->

## Contrat de PR (13 décembre 2026)

Règles que **toute** PR du dépôt suit, mise à jour des données ou non, sans que Philippe ait à les redire :

1. **Pas de force-push, pas de rebase.** La branche part de `main` à jour ; une PR ouverte se met à jour par `git merge origin/main`. Jamais de push sur `main`, jamais de merge : Philippe merge.
2. **Fichiers générés régénérés**, jamais écrits ni résolus à la main : l'index et les fichiers de données depuis l'export (`build_index.py`, `services_dn.py`, `regimes.py`, `lieux_departements.py`…), les pages assemblées depuis le gabarit (`assembler_page.py --depuis`, `page_comment.py`, `sync_*.py`).
3. **Aucun contact** : ni adresse électronique, ni téléphone, ni adresse hors des exceptions documentées (`retirer_contacts.py --check` vert) ; aucun texte de Services Publics+ non revu, les rapports n'en portent que les empreintes.
4. **`noindex` sur toute page nouvelle** : `<meta name="robots" content="noindex, nofollow, noarchive">` dans son `<head>` (`scripts/test_noindex.py`). Seules exceptions : celles que l'éditeur a décidées, nommées avec leur raison dans `EXCEPTIONS` de `test_noindex.py` (`dematia/index.html`, 21 décembre 2026).
5. **Captures avant/après** de tout changement visible, en 1280 et 390 px, jointes au rapport.
6. **Rapport** en Markdown dans `<carto>/assistant/rapports/<thème>/` : ce qui change, comment c'est vérifié, ce que Philippe doit décider.
7. **CI verte** (tous les jobs) avant de rendre le numéro de la PR.
8. **Pas de republication de l'artefact** : seulement sur demande explicite de Philippe, après le merge (§ Artefact).
9. **Aucun seuil ni attente de test modifié pour faire passer un blocage** : un blocage se signale, chiffres à l'appui.
10. **Charte** : aucune couleur en dur hors de la charte, aucun bouton redéfini (`.bouton` de `commun.css`, seule source, injectée dans l'artefact) ; `scripts/assistant/test_charte.py`. Toutes les pages HTML : `scripts/test_charte_pages.py` (jetons --paper, --surface, --ink, --accent, famille Arial, aucune police chargée ; ajouts déclarés dans `EXCEPTIONS_PAGES` ; pages hors charte dans l'inventaire `charte_inventaire.json`, à côté du script, écart mesuré, ni aggravé ni périmé ; une page nouvelle est conforme ou inscrite). Boutons de mode (15 décembre 2026) : toujours en paire et dans cet ordre, « Recherche simple (sans IA) » (loupe) puis « Assistant IA (test) » (étoile), même `.bouton secondaire`, seul le mode que l'on peut rejoindre affiché ; icône décorative, le libellé nomme le bouton, mention « (test) » obligatoire ; « Chercher » seul en `.bouton grand` (CH7 de `test_charte.py`).
11. **Vérifier la prémisse avant d'implémenter, et s'arrêter si elle ne tient pas** (17 décembre 2026). « Ne remesure pas mes chiffres » vaut pour les nombres, jamais pour le raisonnement qui les entoure : avant d'écrire, confronter le pourquoi de la consigne aux données (le champ existe-t-il déjà, la clé tient-elle, le fichier dit-il ce que la consigne suppose) ; si la prémisse ne tient pas, rien n'est écrit, et Philippe reçoit les chiffres qui la contredisent.
12. **« Non vérifié » n'est pas « faux »** (17 décembre 2026). Un contrôle qui n'a pas pu s'exécuter (serveur tiers injoignable, réseau, réponse absente) se signale sur sa propre ligne, « NON VÉRIFIÉ », distinct d'un contrôle qui a constaté une anomalie (« ÉCHEC »), et n'est pas compté comme un échec. Une dépendance tierce qui n'est pas l'objet du contrôle est simulée (échafaudage), et un relevé distinct, jamais bloquant, touche encore la source réelle et dit si elle a répondu, et dans quelle forme. L'inverse est interdit : un vrai échec ne se requalifie jamais en « non vérifié ».

## Déroulé court

Depuis `form2026-site/` (toutes les commandes ci-dessous en partent ; `<carto>` = `~/Documents/cartographie`).

1. **Branche** : `git checkout main && git pull --ff-only && git checkout -b maj-AAAAMMJJ` ; puis hygiène du gabarit : `python3 scripts/assistant/assembler_page.py --depuis <carto>/assistant/page.html --check` doit dire « identique » (sinon arrêter, voir § Artefact).
1 bis. **Preuve de reconstruction, avant toute mise à jour** : `python3 scripts/maj.py --reconstruction`. Elle rejoue `build_index.py`, `services_dn.py`, `regimes.py`, `lieux_departements.py` et `gisement_dila.py` sur l'export qui a construit l'index actuel (`date_export` de `index_meta.json`), dans une copie temporaire de `HEAD`, et compare `index.json`, `index_meta.json`, `services_dn.json`, `voisins_departements.json`, les fichiers par département et `gisement_dila.json` à ceux du dépôt (hors dates). **Si ce n'est pas identique, arrête-toi et signale ce qui diffère** à Philippe : la codification ne survivrait pas à la mise à jour. La lancer avant la collecte : les descriptions, champs et fiches DILA de `<carto>` ne sont pas datés et seront remplacés.
2. **À sec** : `python3 scripts/maj.py --a-sec` : lire quelles sources sont dues, et celles qui sont « manuel » (catalogue, Observatoire, Services Publics+) ou « actions » (compteur).
3. **Collecte** : `python3 scripts/maj.py --etage collecte` ; puis, s'ils sont dus, le catalogue (§ Catalogue) et Services Publics+ (§ SPP), à la main.
4. **Préparation** : `python3 scripts/maj.py --etage preparation` (index, détails, contacts des fiches, sélections, pages, mesure du jour).
5. **Contrôles** : `python3 scripts/maj.py --etage controles`, puis les tests de la CI absents du manifeste (§ Contrôles). Un blocage arrête tout.
6. **Rapport** : reprendre `<carto>/assistant/rapports/maj_AAAAMMJJ.md` (écrit par `compare_maj.py`) et y ajouter ce que Philippe doit valider (§ Validation éditoriale).
7. **PR** : une seule PR sur `main` pour toute la mise à jour, CI verte, rapport dans la description ; aucun push sur `main`, aucun force-push.
8. **Merge par Philippe**, jamais par Claude Code.
9. **Artefact** : seulement si Philippe le demande, après le merge (§ Artefact) ; c'est lui qui le publie sur claude.ai.
10. **En ligne** : attendre le build GitHub Pages, puis vérifier les pages (§ Vérification en ligne).

`python3 scripts/maj.py` sans option enchaîne 3 (sources locales dues), 4 et 5. Il ne fait ni commit ni push.

## La chaîne : `maj.py` et `sources.json`

`scripts/maj.py` est un chef d'orchestre : il appelle les scripts existants, dans l'ordre et avec les arguments du manifeste `donnees/assistant/sources.json`, sans changer aucune règle (voir `scripts/assistant/MAJ.md`).

```
python3 scripts/maj.py                        # collecte (sources dues), préparation, contrôles
python3 scripts/maj.py --etage collecte       # sources dues selon leur fréquence (--toutes pour forcer)
python3 scripts/maj.py --etage preparation    # règles et fichiers lus par la page
python3 scripts/maj.py --etage controles      # contrôles du dépôt et comparaison avec --ref (rapport Markdown)
python3 scripts/maj.py --source justice       # une source (forcée), puis préparation et contrôles
python3 scripts/maj.py --a-sec                # dit ce qui serait fait, n'exécute rien
```

Options de chemin : `--carto` (défaut `~/Documents/cartographie`), `--gabarit` (défaut `<carto>/assistant/page.html`), `--observatoire` (défaut : l'ODS de la dernière édition trouvé dans `<carto>` ou `~/Downloads`), `--ref` (défaut `origin/main`), `--sortie` (défaut `<carto>/assistant/rapports/maj_AAAAMMJJ.md`).

`sources.json` donne, pour chaque source : script, fréquence (`quotidienne` 1 j, `hebdomadaire` 7, `mensuelle` 31, `edition` 92), mode (`local` : lancé par `maj.py` ; `manuel` : signalé, jamais lancé ; `actions` : GitHub Actions), où lire la date du dernier relevé (dans le fichier produit lui-même, ou la date du dernier commit), sorties. Une source est due quand sa date a plus que sa fréquence. Une collecte qui échoue garde les fichiers précédents et le signale ; la préparation s'arrête à la première erreur ; les contrôles sortent en erreur s'il y a un échec ou un blocage.

### Ce que produit chaque étape

**Collecte locale** (fréquences et durées : `MAJ.md` § 1.1 et § 2.2 ; durées estimées sauf mention)

| Source (`id`) | Fréquence | Durée | Script → sorties |
|---|---|---|---|
| `descriptif_dn` | hebdomadaire | ~5 min | téléchargement de l'export DN (data.gouv.fr) dans `<carto>/exports/AAAAMMJJ-demarches.json.gz`, puis `extraire_slim.py` (`<carto>/assistant/slim_AAAAMMJJ.jsonl`), `extraire_descriptions.py` (`descriptions_publiees.jsonl`), `extraire_champs.py` (`champs_export.jsonl`, `details_export.jsonl`). Ces scripts lisent le `.gz` tel quel. |
| `dila` | hebdomadaire | ~3 min (trois exports, ~36 Mo) | `maj_dila.py` (fiches pratiques, `<carto>/dila/`, `date_export_dila` dans `index_meta.json`), puis `actualite.py` avec les actualités du jour (`actualite_nationales.json`, `empreintes_dila.json`) |
| `france_services` | mensuelle | < 1 min | `france_services.py` → `france_services.json` |
| `mediation_numerique` | mensuelle | non mesurée | `mediation_numerique.py` → `mediation_numerique.json` |
| `communes` | mensuelle | ~1 min | `communes.py` (API Géo) → `communes.json` |
| `prefectures` | mensuelle | ~1 min | `prefectures.py` (Annuaire de l'administration) → `prefectures.json` |
| `justice` | mensuelle | ~3 min | `justice.py` (Annuaire et deux jeux du ministère) → `justice.json` |
| `sites_collectivites` | mensuelle | ~1 min | `sites_collectivites.py` (ANCT) → `sites_collectivites/<dép>.json` |
| `rdv_solidarites` | mensuelle | ~2 min (pause de 0,5 s) | `rdv_solidarites.py` → `rdv_solidarites.json` |
| `cerfa_registre` | hebdomadaire | < 10 s | `cerfa_registre.py` (registre CERFA de la DILA, chargé, joint à rien ; jamais de blocage : ALERTE, fichier précédent gardé) → `cerfa_registre.json` |
| `contacts_dn` | mensuelle (pages de plus de 25 jours) | ~3 h 30 par défaut ; ~1 h 15 avec `--fils 4 --pause 0.3` | `contacts_demarches.py --age 25` → `contacts_dn/<nn>.json`, `limites_dn.json` |
| `annuaire_siret` | mensuelle | ~30 s | `annuaire_siret.py` (Annuaire de l'administration) → `annuaire_siret.json` |
| `accessibilite`, `organismes_sirene` | à la demande | < 1 min (`organismes_sirene.py --stock <dossier>` : stocks Sirene du mois, 4 Go à télécharger, 1 min 30 de lecture ; jamais dans la chaîne hebdomadaire) | `accessibilite_plateformes.py`, `organismes_sirene.py` |

`contacts_dn` est la seule collecte longue : la lancer à part (`python3 scripts/maj.py --source contacts_dn`, ou en tâche de fond) et le dire dans le rapport.

**Sources signalées, jamais lancées par `maj.py`** : `catalogue` (manuel, mensuel, § Catalogue), `observatoire` (manuel, par édition, § SPP), `spp` (manuel, mensuel, § SPP), `compteur` (workflow `maj-compteur.yml`, mensuel).

**Préparation** (toujours en entier, ~15 s hors gabarit)

- `assembler_page.py --depuis <gabarit> --check` : hygiène du gabarit (§ Artefact) ; s'il diffère de la page de `origin/main`, la préparation s'arrête avant d'assembler.
- `codification_regles.py --carto <carto>` : champs par règle des démarches nouvelles (§ Codification des nouvelles) → `codification_nouvelles.json` ; ses alertes « N démarches nouvelles sans codification du public (M dossiers) », « N démarches nouvelles détectées comme tests » et « N démarches nouvelles douteuses » (avec leur liste) sont reprises dans le rapport, sans blocage.
- `build_index.py --form . --carto <carto> --slim <slim> --out donnees/assistant/index.json` : `index.json`, `index_meta.json`. Il applique `portees_corrigees.json` (portées corrigées à la main par l'éditeur, liste éditoriale, jamais de règle automatique ; ne jamais y ajouter une démarche sans décision de l'utilisateur), réécrit `retours_spp.json` depuis le réservoir et les verdicts (§ SPP), et vérifie en dernier que toutes les références de `exemples.json` existent encore. Vérifier qu'il annonce quelque 12 000 démarches en ligne (« DN … »).
- `services_dn.py --carto <carto>` : référentiel des services (carte par département), `services_dn.json` et champ `sv` de l'index, juste après `build_index.py` ; ses lignes « ALERTE » (variation du nombre de services, part sans lieu, SIRET fermés nouveaux, SIRET sans nature juridique : `organismes_sirene.py --nouveaux N`, hors chaîne) vont au rapport. Le slim doit avoir sa 10e colonne (nom du service, `extraire_slim.py` depuis le 9 décembre 2026). La ligne « ALERTE : … clé(s) de operateurs_nationaux.json ne désignent aucun service » (liste éditoriale, PR C) va aussi au rapport, pour que l'éditeur corrige la liste.
- `regimes.py` : champ `rg` de l'index (« etr » étrangers, « asi » asile), juste après `services_dn.py` (il lit la famille du service désigné). Contrôlé par `regimes.py --check`.
- `cerfa_titres.py` : `cerfa_titres.json`, titre officiel et lien des CERFA du registre absents de l'index, après l'index ; lu par la page quand un numéro saisi n'a pas de fiche (jamais « Votre démarche »). Contrôlé par `cerfa_titres.py --check`.
- `lieux_departements.py` : **génère** les fichiers par département (`france_services/<dép>.json`, `mediation_numerique/<dép>.json`, `_sans_dep.json`) et `voisins_departements.json` depuis les fichiers complets et `communes.json`, à chaque préparation (après les collectes `france_services`, `mediation_numerique`, `communes`). Contrôlé par `lieux_departements.py --check`.
- `details_demarches.py` → `details_dn/` ; `gisement_dila.py --carto <carto>` → `gisement_dila.json` (six balises des ressources R de l'export DILA : PivotLocal, NbEtapes, Cout, Delai, Calendrier, Recours ; **aucune page ne le lit** ; OuSAdresser et OuSAdresserSupport jamais lus, chaînes passées par `masquer_donnees()` ; une valeur de PivotLocal hors des 71 relevées le 8 décembre 2026 est une ALERTE ; `--check` reconstruit et compare ; tests G1 à G7 de `test_gisement_dila.py`) ; `contacts_fiches.py` → `contacts_sp.json`.
- `selections.py --observatoire <édition>` : `plus_demandees.json`, `a_la_une.json`, en gardant les champs `editeur`.
- `page_comment.py` → `trouver-sa-demarche-comment.html` ; `assembler_page.py --depuis <gabarit>` → `trouver-sa-demarche.html` et la version avec assistant dans `<carto>/assistant/artefact/` (§ Artefact).
- `journal_publications.py --carto <carto> --slim <slim>` (dernière étape de la préparation : il ne lit que les slims, `sources.json` et sa sortie, et ne bloque jamais ; une colonne inconnue du slim donne une ALERTE et la règle B la nomme) : un relevé de l'export dans `donnees/assistant/journal_publications.json` (total, publiées, dépubliées, closes, dossiers, organismes par SIRET, types ; écarts avec le slim précédent, gardé dans `<carto>/assistant/` ou `_archives/` ; rythme ramené à la semaine ; points à retenir par les règles A à F, seuils `journal_publications` de `sources.json`). Fichier produit : une date déjà relevée est remplacée, jamais doublée ; `--reconstruire` refait le journal entier depuis les slims archivés (ne jamais supprimer un slim d'`_archives/`). Lu par l'onglet « Statistiques » d'`explorer.html` (tableau de bord, trois zones) ; contrôles TB1 à TB5 de `test_tableau_de_bord.py`.
- `mesure.js --historique` : score du jour dans `historique_mesure.json`.
- `scripts/noms_organismes.py --slim <slim>` : noms de « Gains par organisme » (décisions du 27 décembre 2026). Rejoue la table éditoriale `donnees/organismes/noms_organismes.json` (nom d'origine et SIREN → nom affiché ; cas tranchés démarche par démarche) sur `app_organismes_gains.json`, SIREN relus dans l'export ; aucun montant ne change. SIREN absent de Sirene (liste `siren_absents` de la table) : le nom est suivi de « (organisme déclaré) ». Un nom douteux absent de la table (sans valeur, porté par plusieurs SIREN, variante d'un autre, accents compris) est une ligne « ALERTE » du rapport, **jamais corrigé ni inventé** : Philippe décide, puis une ligne s'ajoute à la table. Avant `sync_accueil.py`, qui recopie le nombre de noms. Contrôles NO1 à NO9 de `scripts/test_noms_organismes.py`.
- `chiffres_accueil.py --carto <carto>` puis `sync_accueil.py` : bandeau « En chiffres » de l'accueil (`index.html`, `publications.html`). Le bloc descriptif suit le slim le plus récent de `<carto>/assistant/` (date du nom du fichier, open data compté tel quel, démarches de test comprises) ; le script s'arrête si le slim manque ou a plus de 14 jours (relancer la collecte, jamais écrire un chiffre à la main). Gains (CSV v10, activité au 28 septembre 2026) et charge (note) ne changent pas. Les fiches ministères gardent leur extraction du 21 octobre 2026. Contrôles A1 et A2 de `test_maj.py`.

## Contrôles

**Lancés par `maj.py --etage controles`** (liste `controles` de `sources.json`) : `test_moteur.js`, `test_selections.py`, `test_donnees.py`, `test_services.py`, `lieux_departements.py --check`, `regimes.py --check`, `cerfa_titres.py --check`, `test_noindex.py`, `test_noms_organismes.py`, `test_mutations.py` (~5 min), `test_carte_departements.py` (~1 min 30, Playwright), `test_charte.py` (charte, ~1 min, Playwright), `test_tableau_de_bord.py` (journal des publications et onglet Statistiques, ~10 s, Playwright), `retirer_contacts.py --check`, `assembler_page.py --check`, `page_comment.py --check`, `sync_nav.py --check`, `sync_cadre.py --check`, `sync_indicateurs.py --check`, `sync_accueil.py --check`, `controle_fiches.py`, `classement_cerfa.py --check`, `verifier_liens.py --portee pages` ; puis `scripts/compare_maj.py --ref origin/main --sortie <rapport>`, qui lance lui-même `node scripts/assistant/mesure.js --index-avant origin/main` (même moteur, index de la référence puis index actuel, sur les questions de référence et celles de l'Annuaire).

**À lancer en plus avant la PR** (dans la CI, pas dans le manifeste) :

```
python3 scripts/test_maj.py                     # manifeste, seuils, garde-fous, reconstruction, ce skill
python3 scripts/assistant/test_version_ia.py    # liens de la version avec assistant en nouvel onglet
node scripts/assistant/test_parcours_ia.js      # parcours assistant ↔ recherche simple (Chrome sans interface)
python3 -u scripts/assistant/test_regimes.py --ref origin/main --demarches 40 --questions 40   # régimes (Playwright)
```

`test_regimes.py` n'est pas dans le manifeste parce qu'il est **lent** : ~9 min en CI (job « regimes » à part, 30 min), davantage avec `--demarches 300 --questions 244` (rejeu complet, à lancer quand une PR touche `ou_aller.js`, `regimes.py` ou l'index des démarches de régime). Il rejoue « Où aller » contre `origin/main` dans Chromium.

**Ce qui bloque** (rien ne se publie, le dire à l'utilisateur) — seuils validés le 29 novembre 2026, écrits dans `sources.json` (« seuils ») et appliqués par `compare_maj.py` :

| Contrôle | Alerte | Blocage |
|---|---|---|
| Démarches retirées (part de l'index précédent) | 1 % | 5 % |
| Démarches ajoutées | 3 % | 10 % |
| Dossiers en baisse (compteur cumulé d'une démarche DN) | dès 1 démarche | 1 % des démarches |
| Contacts perdus (par fichier de contacts ou de lieux) | 2 % | 10 % |
| Variation du nombre total d'entrées de l'index (`test_donnees.py`, 1er décembre) | 2 % | 5 % en baisse, 10 % en hausse |
| Questions de référence (`mesure.js --index-avant`) | — | toute baisse (une question juste qui ne l'est plus, ou un score juste ou proche en baisse) |
| Source non rafraîchie | au-delà de sa fréquence | au-delà de 2 fois sa fréquence, ou date qui recule |

Bloquent aussi : tout test en échec (`test_moteur.js` doit afficher « Toutes les situations de référence passent », R4 peut rester « en attente » ; `test_selections.py` « tous les tests passent » ; `retirer_contacts.py --check` vert) ; la fin de `build_index.py` en erreur (« RÉFÉRENCES DISPARUES ») : remettre `git checkout -- donnees/assistant/index.json`, et signaler les exemples à revoir avec les références disparues.

**Ce qui alerte** : à reporter dans la PR, avec une explication (ex. variantes sorties, démarches closes).

**Ce qu'on ne fait jamais** : modifier un seuil (`sources.json`, protégé par `test_maj.py` M3), une situation de référence, un cas témoin ou une attente de test pour faire passer un blocage ; réécrire soi-même le texte des réponses préparées (`exemples.json`) ; publier malgré un blocage. Un blocage se signale, avec les chiffres, et la décision revient à Philippe.

### Garde-fous de la codification (`compare_maj.py`, contrôle 6 ; seuils « codification » de `sources.json`)

Valeurs proposées le 11 décembre 2026, à valider par Philippe ; jamais modifiées pour faire passer un blocage (`test_maj.py` M10). Sur les démarches présentes dans l'index de référence **et** dans le nouveau :

| Garde-fou | Alerte | Blocage |
|---|---|---|
| (a) `rg` « etr » ou « asi » perdu ou changé, titre et organisme inchangés (liste nominative) | 1 démarche | 10 |
| (b) `dl` perdu ou changé, même règle | 1 démarche | 10 |
| (c) nombre de démarches avec `rg`, avec `dl`, avec `sv`, sans ministère | 1 % | 5 % |
| service désigné changé : comparé par son **identité (département, nom, SIRET)**, jamais par le numéro `sv`, qui bouge à chaque ajout de service | dès 1 | — |
| (d) correction de `portees_corrigees.json` dont la démarche a disparu (par numéro) ; correction de `services_corrections.json` sans démarche ou sans service (lignes « ALERTE » de `services_dn.py`) | dès 1 | — |
| (e) libellé de ministère absent de `ministeres.json` | — | arrête `services_dn.py`, donc la préparation : ajouter une ligne à `ministeres.json`, sur décision de Philippe |
| (f) démarche de préfecture ou de sous-préfecture (titre ou organisme), non nationale, sans département (règle S2 étendue) ; les nouvelles sont nommées | dès 1 | — |

Une démarche dont le titre ou l'organisme change n'est pas une perte : elle est comptée à part, et passe par (c).

## Pérennité de la codification (11 décembre 2026)

Ce qui a été codifié du 9 au 11 décembre 2026 doit survivre aux mises à jour des bases. Tout se **régénère** depuis l'export et les fichiers éditoriaux ; rien ne se corrige à la main dans un fichier généré. Inventaire et fichiers éditoriaux : `scripts/assistant/MAJ.md` § 5.

- **`dl`** (département du lieu, sous-ensemble « local ») : écrit par `services_dn.py` (`champ_dl`) ; la page lit `dl`, sinon `dep` (`Moteur.depEffectif`).
- **`sv`** (service désigné) : rang du service dans `services_dn.json`, écrit par `services_dn.py`. Ce numéro change à chaque service ajouté : ne jamais comparer deux versions par `sv`, toujours par l'identité du service (département, nom, SIRET).
- **`rg` et régimes** : écrit par `regimes.py` après `services_dn.py` ; « etr » : points d'accueil numériques de la préfecture, lien de la préfecture, formulaire de l'ANEF, mention datée, ni France services ni lieu d'accompagnement ; « asi » : préfecture seule. L'ordre `build_index` → `services_dn` → `regimes` est nécessaire : chacun réécrit son champ en fin d'enregistrement.
- **Codes ministère** : `services_dn.json` porte, pour chaque démarche du référentiel, le ou les rangs de sa famille dans `ministeres.json` (table éditoriale). Un libellé déclaré inconnu arrête `services_dn.py` : ajouter une ligne à `ministeres.json` (décision de Philippe), jamais retirer le contrôle.
- **Points d'accueil numériques (PAN)** : source **figée**, liste du ministère de l'Intérieur du 28 mars 2019, copie hors dépôt (`<carto>/assistant/sources/points-numeriques-pref-28-03-2019.ods`). `maj.py` ne la rafraîchit jamais (source `points_numeriques`, « figee » dans `sources.json`). On ne la met à jour (`scripts/assistant/points_numeriques.py`) que sur décision de Philippe ; la cohérence de `points_numeriques_prefectures.json` reste vérifiée par `test_donnees.py` P1 à P5.
- **Fichiers par département et voisinage** : `lieux_departements.py`, R = 50 km, marge 2 km ; générés à chaque préparation, contrôlés par `lieux_departements.py --check`, L1 à L5 de `test_donnees.py` et `test_carte_departements.py`.
- **`carte.js`** : module commun des cartes Leaflet (« Où aller », « Parcourir ») ; formes et couleurs des marqueurs (dont la maison #8A1C3B des points d'accueil numériques), recopié dans la page par `assembler_page.py` (contrôle `assembler_page.py --check`).
- **Non-référencement** : toute page HTML suivie porte `<meta name="robots" content="noindex, nofollow, noarchive">` dans son `<head>`. Toute nouvelle page et tout générateur de page (`assembler_page.py`, `page_comment.py`, `sync_accueil.py`…) la porte ; `test_noindex.py` le vérifie (manifeste et CI).
- **CI** : les jobs « carte » et « regimes » sont épinglés sur `ubuntu-24.04` (Playwright) ; « regimes » est un job à part, 30 min (le job « carte » est limité à 10 min). Les autres jobs restent sur `ubuntu-latest`.
- **Artefact** : 348 fichiers ; une publication en envoie 256 au plus ; la republication peut être partielle (seuls les fichiers changés). Toujours sur demande de Philippe.

## Catalogue (mensuel, manuel)

Rafraîchir les champs bruts (état, nombre de dossiers déposés, date de publication) des démarches déjà connues du corpus FORM 2026, ajouter les démarches nouvellement publiées, et recalculer les deux constantes de mix codées en dur dans `compteur-roi.html` — sans jamais retoucher la classification, le niveau de complexité ou les gains déjà calculés pour les démarches enrichies. Cadence : mensuelle, ou à la demande (décision prise avec l'utilisateur début octobre 2026 : pas d'automatisation quotidienne). `maj.py` le signale quand il est dû (source `catalogue`, date du dernier commit de `app_demarches_0.json`) ; il ne le lance pas.

### `scripts/update_demarches_catalog.py`
1. Télécharge l'export complet du jour depuis data.gouv.fr (`https://www.data.gouv.fr/api/1/datasets/r/666211e9-6226-4fad-8d2f-5a4135f40e47`, jeu `descriptif-des-demarches-publiees-sur-demarche-numerique-gouv-fr`, mis à jour quotidiennement). N'écrit rien si le téléchargement ou la décompression échoue.
2. Décode l'identifiant de chaque démarche (base64 → `Procedure-NNNNN`).
3. Pour les démarches déjà dans `<carto>/app/app_demarches.json` : met à jour uniquement `etat`, `nb_dossiers`, `date_publication`. Retire celles qui ont disparu ou ne sont plus publiées/closes.
4. Pour les démarches nouvelles : les ajoute avec leurs seuls champs bruts, et marque `enrichissement_en_attente: true` ; une trentaine de champs d'enrichissement (classification, `niveau_brut`, gains v7…) sont laissés à `null` — **à traiter séparément, jamais par ce script**. `a_siret` et `a_rna` y sont calculés comme pour les démarches enrichies : présence d'un champ de type `Siret` (resp. `RNA`) dans le formulaire, blocs répétables compris — **jamais le SIRET de l'organisme** (`service.siret`), erreur corrigée le 6 décembre 2026 (`--corriger-siret-rna`, démarches en attente seulement ; tests `scripts/test_catalogue.py`). `type_organisme` est écrit en **code brut** (`svc.get("typeOrganisme")` : `administration_centrale`, `service_deconcentre_de_l_etat`, `operateur_d_etat`, `collectivite_territoriale`, `autre`, `etablissement_enseignement`, `association`, ou `None`) — **jamais un libellé français traduit**. Un libellé traduit (ex. « État central ») casse le regroupement par valeur brute dans l'explorateur et crée des doublons apparents ; c'est ce qui s'est produit du 4 au 11 octobre 2026 (bug `TYPE_ORG_MAP`, corrigé, 1 475 des 1 477 démarches concernées réparées par `repair_type_organisme.py`, 2 laissées en l'état faute d'être retrouvées dans l'export du jour du correctif).
   Le titre de chaque nouvelle démarche passe par `nettoyer_titre()` (retire adresse électronique et téléphone français, règle de confidentialité du projet — voir `donnees/gains/LISEZMOI_gains.md`) avant d'être écrit. Elle absorbe aussi les crochets ou parenthèses qui entourent l'adresse ou le numéro d'origine, pour éviter les doubles crochets (ex. une adresse entre crochets devient `[adresse électronique retirée]`, pas `[[adresse électronique retirée]]`). Après toute modification de `nettoyer_titre`, relancer `python3 scripts/update_demarches_catalog.py --selftest` (cinq cas figés en `assert`) avant tout dry-run ou passage réel.
   **Règle d'inclusion à respecter impérativement** (c'est la même que celle du corpus d'origine, vérifiée empiriquement — l'oublier a déjà produit 8 803 fausses « nouvelles » démarches dans une version précédente de ce script) : exclure toute démarche publiée avant le 1ᵉʳ janvier 2026 avec moins de 10 dossiers déposés.
5. Réécrit `<carto>/app/app_demarches.json` (source fusionnée) puis le redécoupe en 4 parts contiguës égales (`app_demarches_0.json` à `_3.json` du dépôt).
6. Recalcule `mix_dossiers` et `mix_demarches` dans `compteur-roi.html` (celui du dépôt et la copie de `<carto>`), à partir du sous-ensemble déjà enrichi (`gain_admin_central_v7` non nul) : `mix_dossiers` = part des dossiers par `niveau_brut_v7`, `mix_demarches` = nombre de démarches par `niveau_brut_v7`.
7. Ne fait **aucun commit**. Toute valeur écrite passe par `masquer_donnees()` (ni adresse ni téléphone, quel que soit le champ).

**PLAT n'est plus touché par ce script.** Jusqu'au 8 octobre 2026, `PLAT` (coût de la plateforme par dossier, utilisé par le simulateur et la grille de cadrage) était recalculé chaque mois à partir du corpus (`14 000 000 / total dossiers enrichis`). Depuis l'alignement sur la référence 2025 (commit `b650180`), `PLAT` est une **constante externe fixe** (`1 600 000 / 4 300 000`, bilan 2025 de la plateforme, sans rapport avec le nombre de dossiers du corpus FORM). L'ancienne fonction `patch_plat()` a été retirée le 11 octobre 2026. Ne changer `PLAT` qu'à la main, le jour où Démarche Numérique publie un nouveau bilan annuel — jamais en l'inférant du corpus.

### `scripts/update_compteur_parametres.py`
Télécharge trois séries mensuelles publiées par la plateforme sur data.gouv.fr et régénère `compteur-parametres.json` (activité mensuelle, `ratio_pub`). Préserve `plateforme_annuel` et `plateforme_annuel_libelle` existants (ne les écrase jamais). Tourne chaque mois dans GitHub Actions (`maj-compteur.yml`, une PR automatique) ; à la main : `python3 scripts/update_compteur_parametres.py --publier`.

### Passage
0. La copie de travail doit porter les gains du CSV publié : le script s'arrête sinon, sans rien écrire. Contrôle : `python3 scripts/gains_v10.py --copie-de-travail <carto>/app/app_demarches.json` ; correction : la même commande avec `--propager`.
1. `python3 scripts/update_demarches_catalog.py --dry-run` (depuis le dépôt, sur la branche de la mise à jour) : télécharge et calcule tout (démarches ajoutées/retirées/rafraîchies, répartition `type_organisme` des nouvelles, titres nettoyés, mix), journalise avec le préfixe `[DRY-RUN]`, n'écrit rien. Lire le log en entier ; un avertissement « type_organisme inconnu du corpus existant » signale un code non documenté, à examiner avant d'aller plus loin.
2. Si le dry-run est sain : `python3 scripts/update_demarches_catalog.py`. Lire `<carto>/update_demarches_catalog.log` (avertissements, ex. motif `mix_*` non trouvé).
3. `git diff` : rien ne régresse (un `compteur-parametres.json` plus ancien n'écrase jamais une version déjà déployée plus récente — déjà arrivé une fois), le nombre de nouvelles démarches est plausible, les démarches ajoutées sont bien de 2026. **Fourchette à recalibrer** : « quelques centaines à ~1 500 par mois » vient du rattrapage de 2026 ; le dry-run du 11 octobre (7 jours après le dernier passage réel) donnait 194 nouvelles démarches, et le catalogue du 1er décembre en a ajouté 1 348.
4. Le catalogue va dans la même PR que le reste de la mise à jour.
5. Puis la codification des nouvelles (§ suivant). Elle est **obligatoire** après le catalogue : le gain administration et le gain de dématérialisation estimé des démarches en attente se calculent sur leur nombre de dossiers, que le catalogue vient de rafraîchir (K19 échoue tant que `codification_regles.py` puis `codification_catalogue.py` n'ont pas tourné).

## Codification des nouvelles (règles chaque semaine, public chaque mois)

Consigne du 6 décembre 2026 (phase 1), étendue par la partie A de la consigne « l'explorateur » (7 décembre 2026). **Toutes** les démarches `enrichissement_en_attente: true` du catalogue (2 813 au 7 décembre 2026) reçoivent une codification dans `donnees/assistant/codification_nouvelles.json` : `{"DN-<n>": {champ: {"valeur", "source": "regle" | "claude_code" | "editeur", "date", ["regle"]}}}`. Lue en secours par le répertoire (`build_index.py`) et **reportée dans le catalogue** par `codification_catalogue.py` (ci-dessous).

- **Jamais d'écrasement** : un champ enrichi du catalogue n'est jamais remplacé ; une démarche enrichie ne lit rien du fichier et n'y figure pas (elle en est retirée quand elle devient enrichie) ; une passe des règles ne touche jamais un champ `claude_code` ou `editeur`.
- **Par règle, chaque semaine** (`codification_regles.py`, dans la préparation de `maj.py`, avant `build_index.py`) : `nb_champs`, `nb_pj`, `nb_infos_api_isable`, `nb_pj_api_isable`, `loc_siege_redondante`, `a_siret`, `a_rna`, `for_individual`, `region`, `cerfa_numeros`, `fiches_dila` — les règles SQL de `<carto>/classification/` reprises telles quelles (identité vérifiée sur les 43 572 démarches de la base de septembre). Plus deux règles de la partie A : **E1** `essentielle` (citée par l'Observatoire, `<carto>/app/app_essentielles.json` ; 99,9 % sur le catalogue enrichi) et **M1** `ministere` **estimé** (`regle: "M1"` : ministère commun à toutes les démarches enrichies du même organisme, au moins 3 ; 98,2 % sur l'échantillon de 500, 97,3 % sur le stock ; sinon rien). Idempotent.
- **Report dans le catalogue, chaque semaine** (`codification_catalogue.py --carto <carto>`, préparation de `maj.py`, juste après `codification`) : écrit les champs codés dans `app_demarches_0..3.json` **et** dans la copie de travail `<carto>/app/app_demarches.json`, pour les démarches en attente seulement. **Marqueur d'état** : `enrichissement_en_attente` reste `true` (niveau d'origine, typologie, durées, gain usagers non calculés) ; chaque démarche reçoit `codification: {champ: "regle" | "regle M1" | "claude_code" | "editeur"}`. Abandon sans rien écrire si une démarche enrichie devait changer ; idempotent (rien d'écrit si rien ne change). L'explorateur lit le marqueur : repère « codé », « estimé » (ministère M1), « relu » (éditeur), « nouv. » sur la ligne ; catégorie `personne_morale` affichée ; filtre Ministère « dont n estimés ».
- **Catalogue mensuel et valeurs codifiées** : `update_demarches_catalog.py` ne touche que état, dossiers et date d'une démarche connue (`fusionner_export`), saute un champ codifié dans `--corriger-siret-rna`, et abandonne si une valeur codifiée d'une démarche gardée a changé (`codifiees_intactes`). Une démarche nouvelle arrive sans marqueur : ordre du mois **catalogue → `codification_regles.py` → jugement et `verser` → `codification_catalogue.py` → `build_index.py`**. Depuis le report, `ch` de l'index (nombre de champs) d'une démarche en attente compte les titres de section, comme pour une enrichie.
- **Public (`categorie`), règles d'abord, jugement ensuite** (consigne du 6 décembre 2026, PR 2) :
  1. **Règles, chaque semaine** : `codification_regles.py` applique `donnees/assistant/codification_regles_public.json` (règles lisibles, datées, graine 20261206 notée) aux seules démarches en attente : `source: "regle"`, `regle: "P1, …"`, seulement quand les règles qui s'appliquent s'accordent. Garde-fous (`regle_admise`, contrôlés par K6/K7) : précision stricte ≥ 95 % sur le stock enrichi **et** sur l'échantillon de test de 500, support ≥ 30 — ne jamais abaisser ces seuils ; aucune règle ne produit `agent_public` ; jamais une démarche enrichie. Réapprentissage à la main : `python3 scripts/assistant/apprendre_regles_public.py --echantillon <carto>/assistant/rapports/codification_20261206/echantillon_500.csv` (types de champs seulement, aucun texte, aucun réseau). Le niveau 0 (`a_siret = 1` → `personne_morale`, `a_rna = 1` → `association`) est sous le seuil : il n'est pas appliqué, il sert d'indice au jugement.
  2. **Jugement, chaque mois, du reste seulement** : `python3 scripts/assistant/codification_jugement.py lots` (lots de 100, de la plus lourde à la plus légère, hors dépôt dans `<carto>/assistant/codification_lots/`), jugés avec `donnees/assistant/codification_conventions.md` et `classification/prompt_template.txt` (une ligne « DN-n TAB catégorie TAB motif »), puis `codification_jugement.py verser <verdicts.tsv>` (`source: "claude_code"`, journal `verses.tsv` hors dépôt). Corrections de l'éditeur : `verser --editeur` (`source: "editeur"`, jamais rejugées). Puis `build_index.py`, et `selections.py` si l'accueil cite une démarche sortie.
  3. Valeurs : `particulier`, `entreprise`, `association`, `collectivite`, `mixte`, `indetermine`, `personne_morale` (public professionnel non précisé : filtres entreprise, association, collectivité), et `agent_public` (jugement seulement : la démarche **sort du répertoire**, liste relue par l'éditeur). Doute → `indetermine`.
  `maj.py` alerte tant qu'il reste des démarches sans public, ne lance pas le jugement. `build_index.py` lit `categorie` et `evenement` du fichier s'ils sont codés ; sinon le repli (`forIndividual` : particulier ou personne morale).
- **Niveau estimé et gains** (consigne « niveau estimé et gains », décembre 2026 ; `scripts/assistant/niveau_estime.py`, règles dans `donnees/assistant/niveau_estime.json`), chaque semaine par `codification_regles.py`, démarches en attente hors test seulement, **dans des champs à part** — jamais `niveau_brut_v7`, `niveau_brut`, `niveau_net` ni un `gain_*_v7`, que lisent le mix, le bloc D de l'explorateur et le compteur :
  - `niveau_estime` : **R1** `nb_pj ≥ 8` → complexe, **R2** `nb_champs + 5 × nb_pj ≤ 33` et `nb_champs ≤ 19` → simple ; ailleurs, rien (« — »). Chaque passage revérifie la précision stricte sur les démarches enrichies **et** sur l'échantillon de 500 (ids dans le fichier) : une règle sous 95 % n'est pas appliquée (ALERTE dans le rapport) ; **ne jamais abaisser le seuil**.
  - `gain_admin_{bas,central,haut}_calcule` (règle `GA`, exact sans niveau : dossiers du catalogue × 6,79 / 8,96 / 10,70 €) ; `gain_demat_{bas,haut}_estime` (règle du niveau) seulement là où un niveau estimé existe. Paramètres lus dans `donnees/gains/parametres_v10.csv`, mêmes formules et même arrondi que le CSV v10 (reproduit au centime, K18) ; ni le CSV ni ses paramètres ne changent.
  - Le **gain usagers du préremplissage** n'est pas calculé (durées par champ tirées d'un script absent) : « — ».
  - Marqueur : « regle R1 », « regle R2 », « regle GA ». Explorateur : niveau estimé avec contour en pointillé et repère « estimé » dans la colonne « Niveau » (le tri ne lit que le niveau d'origine) ; fiche « Gains estimés » : encadré « Gains calculés hors totaux » (administration « calculé », dématérialisation « estimé », préremplissage « non calculé »). Aucun total, décompte, filtre ni tri ne les lit (K20, K21).
- **Non codés, restent « en attente »** : niveau d'origine (`niveau_brut_v7`, `niveau_brut`), gain usagers du préremplissage, typologie, durées, `categories_detail`, opportunités, `evenement` (hors consigne : ne change aucune question de référence). Le mix du compteur reste celui des seules démarches enrichies.
- Tests : `scripts/assistant/test_codification.py` (K1 à K8 : forme du fichier et valeurs du public, règles, jamais d'écrasement, secours de `build_index.py`, garde-fous des règles du public, « [Qualif …] » ; K9 catalogue et marqueur, K10 totaux, K11 idempotence et abandon du report, K12 explorateur, K13 règles E1 et M1, K14 à K17 démarches de test, K18 à K21 niveau estimé et gains : définition et précision, écriture, totaux inchangés, explorateur), `scripts/test_catalogue.py` (C4 fusion mensuelle, C5 `--corriger-siret-rna`), cas faux dans `test_mutations.py`.
- **Démarches de test** (consigne du 7 décembre 2026) : une seule définition, `scripts/assistant/demarches_test.py` (`est_demarche_test(titre, organisme, dossiers, état, id)`), motifs, protections, seuil et décisions dans `donnees/assistant/demarches_test.json`. Utilisée par `codification_regles.py`, `codification_catalogue.py`, `build_index.py` ; l'explorateur lit `demarche_test` dans le catalogue. Trois niveaux : **test certain** (« test » en tête, isolé par un séparateur en fin de titre, entre crochets, code de service suivi de TEST, « formulaire / démarche / procédure de test », « [Qualif …] », préprod, staging, démo, brouillon, bac à sable, fictif, « [DEV] ») écarté **sous 30 dossiers** ; à 30 ou plus, gardé et présenté un par un ; **vraie démarche protégée** (« test d'aptitude », « de natation », « de positionnement », « de connaissance », « psychotechnique », « inscription au test », « résultats de test », « essai clinique »…) jamais écartée ; **douteux** (le mot « test » seul ailleurs, « essai », « clone ») jamais écarté seul. Le mot « test » est toujours cherché entier (jamais « attestation », « testament »). Exception sans seuil : « [Qualif …] » avec d'autres mots dans les crochets (éditeur, 6 décembre 2026).
  - **Décisions de l'éditeur** : `tests_confirmes` et `vraies_demarches` (identifiant, décision, `source: "editeur"`, date) l'emportent sur tous les motifs et ne sont jamais réécrites automatiquement ; une démarche tranchée n'est plus présentée.
  - **Marquer, ne pas supprimer** : aucune ligne retirée du catalogue (37 119). Une démarche en attente reconnue test porte `demarche_test: true` et `test_motif` (fichier de codification, `source: "regle"` ou `"editeur"`, puis catalogue) et **sort de la codification** : plus de public, de champs ni de règle ; le report remet ses champs à l'état non codé (`null`, `for_individual` retiré, `a_siret` et `a_rna` gardés). Elle sort du répertoire et est masquée par défaut dans l'explorateur (pastille « 🧪 Tests »). Les démarches enrichies ne sont jamais marquées ni modifiées.
  - **Chaque semaine** : `maj.py` reprend dans le rapport « N démarches nouvelles détectées comme tests » (seulement les nouvelles, avec la liste : identifiant, motif, dossiers, titre, organisme) et « N démarches nouvelles douteuses » (non tranchées). L'éditeur corrige en ajoutant l'identifiant à `vraies_demarches` ou `tests_confirmes` ; ne jamais retoucher un motif pour faire passer un cas.
  - Tests : K14 (définition : positifs, vraies démarches dont « test de connaissance du français », « test psychotechnique », « Testament », seuil, douteux, décisions), K15 (marquage), K16 (répertoire), K17 (explorateur) dans `test_codification.py`, cas faux dans `test_mutations.py`.

## Services Publics+ (mensuel) et Observatoire (par édition)

Deux sources distinctes dans `sources.json` : `spp` (mensuelle, date `spp.date` de `index_meta.json`) et `observatoire` (par édition, ~92 jours, date tirée du libellé « édition N (mois AAAA) » de `qualite.json`). `qualite.py` lit toujours les deux fichiers : un mois sans nouvelle édition, on le relance avec l'ODS de l'édition courante et le nouvel export SPP ; à une nouvelle édition, avec le dernier export SPP. Procédure de `MAJ.md` § 2.5 :

1. **Export** : télécharger « Liste des expériences partagées par les usagers » (DITP, data.gouv.fr) dans `<carto>/qualite_spp/export_AAAAMMJJ/` — **jamais dans le dépôt** (pseudonymes et textes complets). Si les colonnes ont changé, `qualite.py` s'arrête et le dit.
2. **Régénération** : `python3 scripts/assistant/qualite.py --observatoire <édition.ods> --edition "édition N (mois AAAA)" --spp <export-experiences.csv> --date-spp AAAA-MM-JJ` écrit `qualite.json` et le réservoir hors dépôt (`candidats_spp.json`, à côté de l'export) ; puis `build_index.py` (ou `python3 scripts/maj.py --etage preparation`) réécrit entièrement `retours_spp.json` : un retour retiré de l'export n'y reste pas, même s'il a un verdict.
3. **Revue d'identifiabilité** (par Claude Code, dans la session) : `python3 scripts/assistant/revue_spp.py lots` prépare les lots des seuls nouveaux candidats (hors dépôt) ; lire chaque texte et rendre un verdict A (rien d'identifiant), B (réserve : détail isolé non identifiant) ou C (écarté) avec une raison générale, sans citer le texte ; `python3 scripts/assistant/revue_spp.py verdicts <fichier.json>` les verse ; relancer `build_index.py`, puis `lots`, jusqu'à « Rien à revoir ». Un texte non revu ne s'affiche jamais ; un texte déjà jugé n'est jamais rejugé. `revue_spp.py etat` dit où en est la revue. Verdicts de l'éditeur (son fichier de lot : `{lot, revu_le, verdicts: [{empreinte, verdict}]}`, empreintes et niveaux, sans texte) : même commande ; raison générale du niveau, lot et date au journal « revues » du fichier (14 décembre 2026, lot_01). Ordre d'affichage : A d'abord, puis B, chacun du plus récent au plus ancien (`revue_spp.selection`, contrôles R5 et R13).
4. **Contrôle par l'éditeur** : tirer au hasard 10 extraits affichés (graine notée dans le rapport) et les mettre dans la PR ; Philippe les relit avant le merge.
5. **Signalements** : un extrait signalé (formulaire « Signaler un extrait », étiquette `signalement-extrait` : `gh issue list --label signalement-extrait`) reçoit le verdict C (`revue_spp.py verdicts`, avec `"remplace": true`) et sort à la mise à jour suivante au plus tard.

## Validation éditoriale : Claude Code propose, Philippe décide

- **Accueil** : `selections.py` reconstruit `plus_demandees.json` et `a_la_une.json` en gardant les champs `editeur`. Lister dans la PR les dix candidates de chaque groupe des « plus demandées » et, pour « À la une », les six retenues et les six suivantes ; reporter toute sortie « editeur.ajout … sorti de la colonne ».
- **Démarches nationales d'actualité** : `actualite.py` propose dix démarches notées (`actualite_nationales.json`) ; rien ne monte dans la colonne sans que Philippe recopie une proposition dans `editeur.ajout` de `plus_demandees.json` (position, `jusqua`, `raison`). Reporter toute ligne « À voir : nouvelle candidate notée … ».
- **Échéances** : `echeances.json` n'est jamais rempli par Claude Code. Une date non publiée reste vide ; ne jamais en inventer. Reporter toute ligne « À valider : la fiche … publie une date … », pour décision.
- **Exemples** (`exemples.json`, réponses préparées) : jamais réécrits. Si une référence disparaît, le signaler avec la référence ; Philippe revoit l'exemple.
- **Extraits suspendus** (`retours_spp_suspendus.json`, décision du 11 décembre 2026) : liste éditoriale des cibles dont les extraits Services Publics+ ne s'affichent pas avant la revue A, B ou C de Philippe (vigilance en chiffres seulement). Seul Philippe ajoute ou retire une ligne ; ne jamais lever une suspension sans sa revue. Levée du 14 décembre 2026 : « Formalités des entreprises » (SP-R61572), après la revue du lot_01 ; liste vide depuis. Une cible inconnue donne une ALERTE de `build_index.py` ; tests GF1 à GF3 de `test_donnees.py`. Liste des fichiers éditoriaux : `scripts/assistant/MAJ.md` § 5.4.
- **Portées corrigées** (`portees_corrigees.json`) : seulement sur décision de Philippe ; une référence disparue de l'export est signalée par `build_index.py`.
- **Exclusions de l'éditeur** (`donnees/assistant/exclusions_editeur.json`, décision du 24 décembre 2026, sur le modèle des portées corrigées) : démarches écartées de l'index, une entrée par démarche (`id`, `motif`, `date`, rien d'autre : `exclusions_editeur.py` refuse toute forme de règle). Liste éditoriale, jamais de règle automatique : seul Philippe ajoute ou retire une ligne ; Claude Code propose, dans le rapport. `build_index.py` écarte les démarches listées, et elles seules, affiche « Écartées par l'éditeur » dans son journal et signale toute référence absente de l'export (« ATTENTION exclusions de l'éditeur sans démarche dans l'export »). Contrôles X1 (forme, aucune démarche listée dans l'index) et X2 (seules les listées sont écartées, cas faux) de `test_donnees.py`. Première entrée : DN-165986, webinaire de France Titres destiné aux agents (publiée après le dernier catalogue, donc hors de `codification_nouvelles.json`, où `agent_public` ne peut pas s'écrire).
- **France services** : reporter le taux de rapprochement avec l'Annuaire affiché par `france_services.py`, et le nombre (jamais la liste) de courriels d'allure nominative. `france_services.json` est le seul fichier exclu du contrôle des contacts (`EXCEPTIONS` de `retirer_contacts.py`).
- **Fiches DILA** : reporter le nombre de fiches nouvelles et disparues ; mettre à jour dans `donnees/assistant/LISEZMOI_assistant.md` la date de l'export et les nombres affichés par `build_index.py` ; toute nouvelle règle d'exclusion s'y note aussi.

## Artefact (version avec assistant)

- **Chemin** : `~/Documents/cartographie/assistant/artefact/version_ia.html`, écrit par `assembler_page.py --depuis`, avec à côté les fichiers qu'il charge, sous les mêmes noms (liste `FICHIERS_IA` de `scripts/assistant/assembler_page.py`) : `index.json`, `index_meta.json`, `exemples.json`, `plus_demandees.json`, `a_la_une.json`, `types_guichets.json`, `communes.json`, `france_services.json`, `besoins.json`, `titres_identite.json`, `sigles.json`, `prefectures.json`, `rdv_solidarites.json`, `contacts_sp.json`, `limites_dn.json`, `services_dn.json`, `mediation_numerique.json`, `details_sp.json`, `retours_spp.json`, `contacts_dn/00.json` à `19.json`, `details_dn/00.json` à `99.json`. Le script écrit aussi `artefact/LISEZMOI.txt` (tailles).
- **Hygiène du gabarit** : le gabarit `<carto>/assistant/page.html` n'est pas versionné et peut contenir du code en cours (le 3 décembre 2026, le chargement de `reformulations.json`, qui n'était pas sur `main`). Avant tout assemblage ou build d'artefact : `python3 scripts/assistant/assembler_page.py --depuis <carto>/assistant/page.html --check` doit dire que la page produite est **identique** à `trouver-sa-demarche.html` de `origin/main` (`--ref` pour une autre référence). Sinon : ne rien assembler, ne rien publier, et le dire à Philippe avec les lignes affichées. `maj.py` fait ce contrôle en tête de la préparation.
- **Publication** : seulement sur demande explicite de Philippe, après le merge ; c'est lui qui publie le dossier `artefact/` sur claude.ai. Depuis le 10 décembre 2026, ce dossier contient aussi `services_dn.json` (liste « Parcourir ») : à republier avec le reste quand une mise à jour l'a changé. Le dossier compte 348 fichiers ; une publication en accepte 256 au plus : publier en deux fois, ou republier seulement les fichiers changés (republication partielle). Claude Code ne republie jamais l'artefact de lui-même.

## Vérification en ligne

Attendre le build GitHub Pages (`gh api repos/emsnytech/form2026/pages/builds -q '.[0].status'` jusqu'à `built`), puis `python3 scripts/verifier_deploiement.py` (le site en ligne correspond à `main` ; il tourne aussi chaque matin dans Actions). Vérifier `trouver-sa-demarche.html` (une question de référence), et, après un passage du catalogue, que `compteur-roi.html` affiche les nouveaux `mix_dossiers`/`mix_demarches` sans régression sur le simulateur ni la grille de cadrage.

## Ce qu'il ne faut jamais faire

- Ne jamais recalculer `niveau_brut`, la classification (`categorie`) ou les gains (`gain_*`) des démarches déjà enrichies : aucun pipeline fiable n'existe pour ça (reconstruction empirique tentée et abandonnée — chevauchement des scores entre niveaux de complexité faute de connaître les règles de dérogation d'origine).
- Ne jamais réintroduire un recalcul de `PLAT` à partir du corpus.
- Ne jamais écrire la codification des nouvelles dans `app_demarches_*.json` ou `explorer.html`, ni laisser une règle remplacer un champ jugé (`claude_code`, `editeur`) ou un champ enrichi du catalogue.
- Ne jamais traiter les démarches `enrichissement_en_attente: true` comme si elles avaient des gains calculés : le sous-ensemble enrichi (`gain_admin_central_v7` non nul) les exclut déjà.
- Ne jamais écrire un libellé français pour `type_organisme` : toujours le code brut.
- Ne jamais modifier un seuil ni une attente de test pour passer un blocage.
- Ne jamais pousser sur `main`, ni fusionner, ni force-pousser ; ne jamais pousser sans revue du diff.
- Ne jamais mettre dans le dépôt un export de Services Publics+, un pseudonyme ou un texte non revu ; ni adresse ni téléphone hors des exceptions documentées (`retirer_contacts.py --check`).
- Ne jamais republier l'artefact sans demande explicite.
- Ne jamais retirer `rg`, `dl`, `sv`, les codes ministère ni les fichiers par département pour faire passer une comparaison.
- Ne jamais supprimer une balise `noindex`, sauf exception décidée par l'éditeur et inscrite dans `EXCEPTIONS` de `test_noindex.py`.
- Ne jamais résoudre à la main un conflit d'un fichier généré (`index.json`, `services_dn.json`, fichiers par département, `voisins_departements.json`, pages assemblées) : fusionner `main` (jamais de rebase ni de force-push sur une PR ouverte), puis régénérer depuis l'export.
- Ne jamais lancer une mise à jour si `maj.py --reconstruction` n'est pas identique.

## Nommage à connaître

`niveau_brut_v7` (champ JSON) correspond à la colonne `niveau_brut` du CSV v10 des gains (`donnees/gains/demarches_gains_v10.csv`) — le nom ne s'est pas mis à jour avec la version du CSV, c'est normal, ne pas « corriger ». Le champ `niveau_brut` (sans suffixe) du JSON est une classification différente, plus ancienne : 6 804 démarches ont une valeur différente entre les deux champs. Ne pas chercher à les faire coïncider sans une décision explicite de l'auteur.

## Points ouverts — décision de l'auteur en attente (ne rien implémenter sans son feu vert)

*Notés le 11 octobre 2026, toujours ouverts au 6 décembre 2026.*

a. `nb_dossiers` est rafraîchi chaque passage, mais pas les `gain_*` qui en dérivent (gain admin = coût unitaire × nombre de dossiers, voir `donnees/gains/LISEZMOI_gains.md`) : ces gains dérivés se décalent donc progressivement du vrai volume de dossiers. `app_organismes_gains.json` et les données embarquées dans `explorer.html` ne sont pas régénérés par ce script non plus.
b. Mix : le site affiche aujourd'hui `11139/34185` (figé dans le CSV des gains publié), alors que ce script recalcule le mix sur le catalogue courant (34 172 démarches enrichies au 11 octobre) et écrasera cette valeur au prochain passage réel. À clarifier : faut-il republier le CSV des gains en même temps, ou geler le mix affiché indépendamment du script ?

**Cas ouverts de la codification** (11 décembre 2026, à trancher par Philippe, rien à faire sans décision) :
- DN-104637 : service au SIRET fictif 12345678911111 ; l'Annuaire la rattache à la sous-préfecture de Meaux (77). Hors de la règle S2 (`SP_A_PART` de `test_donnees.py`), signalée par le garde-fou (f).
- 7 démarches de préfecture à portée inconnue, sans département (garde-fou (f)) : DN-13840 (91 ?), DN-14283 (34 ?), DN-49218 (75 ?, action sociale des agents), DN-141790 (Nouvelle-Aquitaine), DN-126275 (Île-de-France), DN-5577 (Pays de la Loire, pas la Loire), DN-10381 (inconnu). Détail : `<carto>/assistant/rapports/rapport_sous_prefectures.md` § 5.

## Périmètre — ce que ce skill ne couvre pas (encore)

La codification des nouvelles démarches au-delà du public (`niveau_brut`, gains, typologie, moments de vie), l'extraction des champs (`champs_shards`), le rapprochement API (`app_donnees_ids.json`), le croisement service-public, ni la régénération d'`explorer.html`. Deux étapes s'ajouteront ici une fois leur chantier fusionné sur `main`, pas avant : les reformulations d'usager (démarches ajoutées ou modifiées sans reformulation, régénération par lots ; `CONSIGNE_CLAUDE_CODE_reformulations_en_secours.md`, PR 2) et la codification des nouvelles démarches (`CONSIGNE_CLAUDE_CODE_codification_nouvelles_demarches.md`).

## Lien obligations SVA → démarches (dépendance en aval, pas couverte automatiquement)

`cartographie/obligations-sva/scripts/03_lien_demarches.py` lit `form2026-site/app_demarches_*.json` pour produire `liens_obligations_dn_AAAA-MM-JJ.csv` (page `obligations-sva/`). Ce script n'est **pas** relancé automatiquement — après une mise à jour réelle du catalogue, si on veut que la page « Obligations SVA » reflète les démarches à jour, relancer à la main `python3 03_lien_demarches.py` (depuis `cartographie/obligations-sva/scripts/`), vérifier que les 4 démarches de référence du test de validation sont toujours retrouvées (102322 guide-conférencier, 77412 et 64844 professeur de danse, 89138 CCF), puis republier `liens_obligations_dn_AAAA-MM-JJ.csv` dans `form2026-site/donnees/obligations-sva/` avec la date du jour (ne jamais écraser une version déjà publiée). La précision mesurée (~28 %/~36 %, voir `NOTE_RESULTATS_*.md`) n'a pas vocation à être recalculée à chaque passage — seulement si le périmètre ou la méthode change.
