# Chaîne de mise à jour du répertoire « Où faire sa démarche ? » : inventaire et proposition

*Proposition du 29 novembre 2026, en réponse à la consigne « réorganiser la chaîne : mise à jour, préparation, affichage ». Décisions du même jour : seuils validés (§ 2.3), index en GitHub Actions en PR 5. **PR 1 faite** : `scripts/maj.py`, `scripts/compare_maj.py`, `donnees/assistant/sources.json`, `scripts/test_maj.py` (CI), option `--index-avant` de `mesure.js`. Les autres étages restent à migrer (§ 4).*

Trois étages visés :

1. **Collecte** : télécharger ou relire chaque source, avec sa date.
2. **Préparation** : appliquer toutes les règles, une fois, et produire les fichiers lus par la page.
3. **Affichage** : la page lit ces fichiers et ne décide plus de rien, sauf de ce qui dépend de la question ou de la commune.

## 1. Inventaire actuel

### 1.1 Scripts, sources, fréquences, durées, sorties

**Fréquence réelle** : constatée dans l'historique git de `main`.

**Durée** :
- « mesurée » : chronométrée le 29 novembre 2026 sur le poste de l'éditeur ;
- « estimée » : non chronométrée ;
- « débit » : réglée par le script lui-même.

**Collecte** (une source → un fichier brut ou un fichier du dépôt)

| Script | Source | Fréquence réelle | Durée | Sorties | Lieu |
|---|---|---|---|---|---|
| (téléchargement à la main) | Descriptif des démarches publiées, data.gouv.fr (quotidien) | export du 3 nov., puis 20 et 22 nov. | ~2 min, estimée (160 Mo .gz) | `cartographie/…-demarches.json.gz` | local |
| `extraire_slim.py` | export ci-dessus | à chaque index | ~1 min, estimée | `cartographie/assistant/slim_AAAAMMJJ.jsonl` | local |
| `extraire_descriptions.py` | export ci-dessus | à chaque index | ~1 min, estimée | `cartographie/assistant/descriptions_publiees.jsonl` | local |
| `maj_dila.py` | 3 exports « Fiches pratiques » DILA (~36 Mo) | une fois (23 nov.) ; prévue chaque semaine | ~3 min, estimée | `cartographie/dila/` (raw, jsonl), `export_dila.json` | local |
| `update_demarches_catalog.py` | export DN | mensuelle prévue ; dernière le 6 oct. | ~5 min, estimée | `app_demarches_0..3.json`, mix de `compteur-roi.html` | local |
| `update_compteur_parametres.py` | séries d'utilisation DN, data.gouv.fr | mensuelle (Actions, le 1er et le 2) ; colonnes lues par leur nom, voir `test_compteur.py` | < 1 min | `compteur-parametres.json` | **GitHub Actions** |
| `france_services.py` | France services, ANCT | une fois (20 nov.) | < 1 min, estimée | `france_services.json` | local |
| `communes.py` | API Géo | une fois (20 nov.) | ~1 min, estimée | `communes.json` | local |
| `prefectures.py` | API Annuaire DILA | une fois (26 nov.) | ~1 min, estimée | `prefectures.json` | local |
| `justice.py` | Annuaire DILA et deux jeux du ministère de la Justice | une fois (29 nov.) | ~3 min, estimée | `justice.json` | local |
| `sites_collectivites.py` | Présence numérique des territoires, ANCT (quotidien) | une fois (29 nov.) | ~1 min, estimée | `sites_collectivites/<dép>.json` | local |
| `rdv_solidarites.py` | pages publiques RDV Solidarités (101) | une fois (29 nov.) | ~2 min (pause de 0,5 s) | `rdv_solidarites.json` | local |
| `cerfa_registre.py` | registre CERFA du co-marquage (DILA, `cerfas.xml`, régénéré chaque nuit) | hebdomadaire (depuis le 16 déc.) | < 10 s | `cerfa_registre.json` (attribution en en-tête ; LISEZMOI_cerfa_registre.md) | local |
| `cerfa_titres.py` | `cerfa_registre.json` et `index.json` | à chaque préparation, après l'index | < 1 s | `cerfa_titres.json` (titres officiels des CERFA sans fiche ; lu par la page « Où faire sa démarche ? ») | local |
| `contacts_demarches.py` | pages publiques des 12 606 démarches DN (contact, date limite, introuvables) | deux fois (29 nov.) | ~3 h 30 par défaut (2 fils, pause de 0,5 s) ; ~1 h 15 avec 4 fils | `contacts_dn/<nn>.json` (cache hors dépôt) | local |
| `accessibilite_plateformes.py` | déclaration d'accessibilité DN | une fois (25 nov.) | < 1 min | `accessibilite_plateformes.json` | local |
| `organismes_sirene.py` | base Sirene (API) ; `--stock` : stocks Sirene du mois (data.gouv.fr) pour le référentiel des services | une fois (25 nov.) ; stock le 9 déc. | < 1 min ; stock : 1 min 30 de lecture (4 Go à télécharger) | `organismes_sirene.json` | local, à la demande |
| `annuaire_siret.py` | Annuaire de l'administration (DILA), export des fiches avec SIRET | mensuelle (9 déc.) | ~30 s, mesuré | `annuaire_siret.json` | local |
| `journal_publications.py` (dernière étape de la préparation ; jamais de blocage : colonne inconnue → ALERTE, règle B) | slim de l'export (`<carto>/assistant/slim_AAAAMMJJ.jsonl`) et le slim précédent (`<carto>/assistant/` ou `_archives/`) ; seuils `journal_publications` de `sources.json` | à chaque préparation | ~2 s | `journal_publications.json` (fichier produit : un relevé par export, une date relevée deux fois n'en fait qu'un ; `--reconstruire` depuis les slims archivés), lu par l'onglet « Statistiques » d'`explorer.html` ; points à retenir (règles A à F) ; TB1 à TB5 de `test_tableau_de_bord.py` | local |
| `services_dn.py` (préparation) | index, slim (nom du service), contacts DN, Annuaire, Sirene, `services_corrections.json`, `operateurs_nationaux.json`, `ministeres.json`, catalogue (`app_demarches_*.json`, ministère) | à chaque préparation | ~5 s | `services_dn.json` (copié dans l'artefact, `FICHIERS_IA`), champs `sv` et `dl` de `index.json` ; alertes : variation des services, part sans lieu, SIRET fermés, SIRET sans nature, clé d'opérateur sans service | local |
| `qualite.py` | Observatoire DINUM (ODS, par édition), Services Publics+ (`export-experiences.csv` de data.gouv.fr, gardé hors dépôt dans `~/Documents/cartographie/qualite_spp/` : pseudonymes et textes complets) | 23 et 25 nov., 3 déc. | 20 s, mesurée | `qualite.json` ; réservoir des extraits hors dépôt (`candidats_spp.json`), d'où `build_index.py` tire `retours_spp.json` selon les verdicts de `retours_spp_revue.json` (section 2.5) | local |
| `telechargements_dila.py` | fichier DILA reçu (xlsx) | à la demande | < 1 min | `donnees/gains/telechargements_dila.csv` | local |

**Préparation** (règles appliquées, fichiers lus par la page)

| Script | Entrées | Fréquence réelle | Durée | Sorties |
|---|---|---|---|---|
| `build_index.py` (+ `departements.py`, `modes_dila.py`) | slim, descriptions, DILA, `app_demarches`, `qualite.json`, tables relues (`portees_corrigees`, `grands_espaces`, `spp_rattachement`…) | 15 fois du 19 au 29 nov. | **10 s, mesurée** | `index.json`, `index_meta.json` |
| `contacts_fiches.py` | XML DILA, `index.json` | une fois (29 nov.) | **0,5 s, mesurée** | `contacts_sp.json` |
| `selections.py` | `index.json`, Observatoire, champs de l'éditeur | 6 fois (20 au 23 nov.) | < 1 min, estimée | `plus_demandees.json`, `a_la_une.json` |
| `actualite.py` | exports DILA, `echeances.json` | une fois (23 nov.) | < 1 min, estimée | `actualite_nationales.json`, `empreintes_dila.json` |
| `page_comment.py` | fichiers ci-dessus (dates, volumes) | à chaque PR | **0,2 s, mesurée** | `trouver-sa-demarche-comment.html` |
| `assembler_page.py` | gabarit `cartographie/assistant/page.html`, `moteur.js`, `ou_aller.js` | à chaque PR | < 1 s | `trouver-sa-demarche.html`, `artefact/` |
| `formulaires_dn.py --carto <carto>` | `details_export.jsonl`, `index.json` | chaque semaine, préparation de `maj.py` (2 janvier 2027) ; `--check` dans les contrôles et la CI | ~1 s | `formulaires_dn.json` | local |
| `chiffres_rida_form.py --ecrire` | index, catalogue, champs, registre CERFA, Observatoire, sources de lieux et de contacts | chaque semaine, dernière étape de la préparation de `maj.py` (30 décembre 2026) ; `--check` dans les contrôles et la CI | ~2 s | colonne FORM d'`explorer.html#rida` (chiffres et dates seulement) | local |
| `chiffres_accueil.py --carto <carto>`, puis `sync_accueil.py` | slim le plus récent (bloc descriptif, arrêt au-delà de 14 jours), CSV v10 des gains, PDF de la note | chaque semaine, fin de la préparation de `maj.py` (décembre 2026) | < 2 s | `donnees/chiffres-accueil.json`, `index.html`, `publications.html` |
| `sync_cadre.py`, `sync_nav.py` | ressources du site | à la demande | < 1 s | pages du site |
| `sync_indicateurs.py` | `donnees/indicateurs/` (source unique, éditée à la main) | à chaque modification de la source | < 1 s | `indicateurs-services-en-ligne.html`, `donnees/accessibilite/accessibilite_services_form2026.csv`, description de la page dans `ressources.json`, titre et totaux de `CORRECTIONS_accessibilite.md` |

**Contrôles existants**

| Contrôle | Où | Durée |
|---|---|---|
| `test_moteur.js` | CI (fiches) | **19 s, mesurée** |
| `test_selections.py` | CI | < 1 s |
| `mesure.js --avant origin/main` (202 + 45 questions) | à la main, à chaque PR | ~1 min |
| `retirer_contacts.py --check` | CI (contacts) | < 1 min |
| `assembler_page.py --check`, `sync_*.py --check`, `controle_fiches.py`, `classement_cerfa.py --check` | CI | < 1 min |
| `verifier_liens.py --portee pages` | CI (liens) ; hebdomadaire avec 200 démarches | ~3 min |
| `verifier_deploiement.py` | Actions, chaque matin | < 1 min |
| contrôle des références de `exemples.json` | fin de `build_index.py` | inclus |

**Constats**
- Il n'existe aucune commande unique : l'ordre est décrit dans le skill et dans le LISEZMOI.
- Les fréquences prévues (index hebdomadaire, DILA hebdomadaire, catalogue mensuel) ne sont pas tenues. Le catalogue `app_demarches` date du 6 octobre.
- Les collectes du 29 novembre (justice, sites, RDV, contacts) n'ont encore jamais été rejouées.
- Il n'y a pas de comparaison automatique avec la version précédente : le nombre d'ajouts et de retraits est relevé à la main dans les PR.
- Les dates de source sont éparpillées dans chaque fichier ; `page_comment.py` les relit une à une.

### 1.2 Règles calculées aujourd'hui dans la page, à déplacer en préparation

**Restent dans la page** :
- ce qui dépend de la question : recherche, `choisir`, `sure`, `pertinence`, `analyse`, `corriger`, `lieux`, `besoins`, `titreSaisi`, `departementConnu`, `casParticulier(r, q)`, `departementsEnLigne` ;
- ce qui dépend de la commune : code postal → commune, services de l'Annuaire en direct, France services la plus proche, lieux de justice compétents, site de la collectivité, carte.

Chaque règle ci-dessous ne dépend que de la démarche : elle peut être calculée une fois.

| Règle | Où aujourd'hui | Champ préparé proposé |
|---|---|---|
| FranceConnect (particulier ou mixte seulement) | `moteur.js` `simplicite` | `fc` dans l'index, pour DN comme pour les fiches |
| Public de la démarche (réservée aux professionnels, variante employeur, collectivités) | `moteur.js` `RESERVEE_PROS`, `VARIANTE_EMPLOYEUR`, `TITRE_PUBLIC`, `pourCollectivites` | `pub` (particulier, entreprise, association, collectivité, mixte) |
| Titre d'identité (mairie équipée au choix) | `moteur.js` `titreIdentite` (`titres_identite.json`) | `ti: 1` |
| Variantes d'une même démarche (jumelles) | `moteur.js` `build` → `jumelles`, `MODELES` | `jum` : identifiants des variantes |
| Territoire du titre, hors territoire | `moteur.js` `lieuTitre`, `titreSansTerritoire` (partie démarche) | `tt` : titre sans territoire ; `dep` déjà préparé |
| Portée et département | `moteur.js` `porteeDe`, `depDe` ; `ou_aller.js` `portee` (repli quand `po` manque) | `po` et `dep` obligatoires, sans repli dans la page |
| PDF non adapté, lignes « Avant de commencer » (questions, pièces, données récupérées, lien des délais) | `moteur.js` `avantDeCommencer`, `pdfNonAccessible`, `RECUPERE`, `statsUrl` | `av` : lignes déjà composées (clé, texte court, lien) |
| Libellés des ressources, liens de connexion | `moteur.js` `libellesUniques`, `libelleRessource`, `boutonsConnexion` | `lib`, `lc` et `ls` (en partie déjà préparés) |
| Type de guichet de la démarche (indices de `types_guichets.json` dans l'organisme, le titre et le thème) | `ou_aller.js` `regle` | `gu` : clé de la règle |
| Contact publié (a) et types de guichet de la fiche (pivots) ; écart entre guichet et contact | `ou_aller.js` `contactsPublies` | `contacts.json` : par démarche, (a) déjà ordonné et filtré, plus les pivots |
| Rendez-vous en ligne du département (motif RDV × règle) | `ou_aller.js` `ligneRdv` | `rdv` : par règle, la liste des départements concernés |
| Démarche locale ou nationale pour l'ordre des contacts | `ou_aller.js` `contactsUtiles` (`portee(tete)`) | lu dans `po` |
| Réponse d'une ligne de l'accueil (un seul territoire, public de collectivités : pas de question) | `moteur.js` `reponseLigne` | `selections.py` écrit `question` et `principal` dans `a_la_une.json` et `plus_demandees.json` |
| Libellé du type, territoire affiché, « Et si je n'ai pas Internet ? » (pas pour un professionnel), nom de l'organisme (`on`, `oa`) | gabarit `typeLib`, `territoire`, `enLigne`, `nomOrg`, `ligneSymboles` | `aff` : libellés d'affichage préparés |

## 2. Chaîne proposée

### 2.1 Ordre et dépendances

```
collecte                                  préparation                              contrôles
───────────────────────────────           ──────────────────────────────           ─────────────────────────
DN export ──┬─ slim, descriptions ──────► build_index ──┬─► contacts_fiches     ─► tests, mesure,
            └─ catalogue (mensuel)        (qualite,     ├─► contacts (a) + gu      comparaison,
DILA (hebdo) ───────────────────────────► DILA modes)   ├─► selections             contrôles du dépôt
Observatoire, SPP ─► qualite ───────────►               ├─► actualite
France services, communes, préfectures,   ──────────────┴─► page_comment, assembler_page
justice, sites, RDV, accessibilité,
Sirene ─────────────────────────────────► (lus tels quels par la page)
pages DN (contacts, mensuel, local) ────► contacts (a)
Annuaire (SIRET), Sirene (à la demande) ─► services_dn (après build_index) : services_dn.json, sv, dl
```

**Règles d'enchaînement**
- Une collecte qui échoue garde le fichier précédent et le signale ; la suite tourne quand même.
- La préparation s'exécute toujours en entier : elle prend 15 s.
- Rien n'est publié si un contrôle échoue.

### 2.2 Fréquences et modes

| Source | Fréquence | Durée | Mode |
|---|---|---|---|
| Descriptif DN → index | **hebdomadaire** (lundi), et à la demande en cas d'actualité | ~5 min | local, puis GitHub Actions quand les entrées hors dépôt seront versées (§ 4) |
| Fiches DILA | hebdomadaire, avec l'index | ~3 min | local, puis Actions |
| Catalogue `app_demarches`, mix | mensuelle | ~5 min | local (skill) |
| Codification des nouvelles : champs par règle (`codification_regles.py`) | hebdomadaire, dans la préparation, avant `build_index` | ~6 s | local (`maj.py`) |
| Codification des nouvelles : report dans le catalogue (`codification_catalogue.py`) | hebdomadaire, dans la préparation, après la codification | ~5 s | local (`maj.py`) |
| Codification des nouvelles : public (`categorie`), règles puis jugement du reste | règles hebdomadaires ; jugement mensuel, après le catalogue | lots de 100 | local (skill, Claude Code) ; `maj.py` alerte seulement |
| Séries d'utilisation DN | mensuelle | < 1 min | Actions (inchangé) |
| France services, présence numérique, communes, préfectures | mensuelle | ~3 min en tout | Actions possible (sources ouvertes, sorties dans le dépôt) |
| Justice (deux jeux du ministère, Annuaire) | mensuelle | ~3 min | Actions possible |
| RDV Solidarités | mensuelle | ~2 min | local (pages publiques, débit modéré) |
| Pages DN (contacts, date limite, introuvables) | **mensuelle**, relecture des pages de plus de 25 jours ; hebdomadaire envisageable pour les dates limites | ~1 h 15 à 3 h 30 | **local**, débit modéré |
| Observatoire, Services Publics+ (`qualite.py`) | à chaque édition de l'Observatoire ; SPP mensuelle | ~2 min | local |
| Accessibilité DN, Sirene | à la demande (changement de déclaration, nouvelle portée corrigée) | < 1 min | local |

### 2.3 Contrôles après chaque mise à jour

Seuils validés le 29 novembre 2026, écrits dans `sources.json` (« seuils ») et appliqués par `compare_maj.py` (alerte / blocage) :

| Contrôle | Alerte | Blocage |
|---|---|---|
| Démarches retirées (part de l'index précédent) | 1 % | 5 % |
| Démarches ajoutées | 3 % | 10 % |
| Dossiers en baisse (compteur cumulé d'une démarche DN) | dès 1 démarche | 1 % des démarches |
| Contacts perdus (par fichier de contacts ou de lieux) | 2 % | 10 % |
| Questions de référence | — | toute baisse |
| Source non rafraîchie | au-delà de sa fréquence | au-delà de 2 fois sa fréquence ; ou date qui recule |

1. **Questions de référence** : `mesure.js --index-avant <référence>`, même moteur (l'actuel), index de la référence puis index actuel, sur les 202 questions (dont le Gard et les troubles urbains) et les 45 de l'Annuaire. Bloquant à toute baisse : une question juste qui ne l'est plus, ou un score « juste » ou « juste ou proche » en baisse.
2. **Contrôles du dépôt** :
   - `test_moteur.js`, `test_selections.py` ;
   - `retirer_contacts.py --check` ;
   - `assembler_page.py --check`, `page_comment.py --check`, `sync_*.py --check` ;
   - `controle_fiches.py`, `classement_cerfa.py --check` ;
   - `verifier_liens.py --portee pages`.
3. **Comparaison avec la version précédente** (`compare_maj.py`) :
   - démarches ajoutées, retirées, modifiées (portée, département, titre), avec les 20 ajouts les plus récents ;
   - volumes par fichier : France services, contacts, lieux de justice, sites, départements RDV.
   - les écarts anormaux, selon les seuils ci-dessus ; le rapport Markdown va dans `<carto>/assistant/rapports/maj_AAAAMMJJ.md`, à reprendre dans la PR.
4. Fin de `build_index.py`, inchangée : si une référence de `exemples.json` disparaît, rien n'est publié.

### 2.4 Commandes

```
python3 scripts/maj.py                         # tout : collecte, préparation, contrôles (sans commit ni push)
python3 scripts/maj.py --etage collecte        # sources dues selon leur fréquence (--toutes pour forcer)
python3 scripts/maj.py --etage preparation     # règles et fichiers de la page
python3 scripts/maj.py --etage controles       # contrôles et comparaison, rapport Markdown pour la PR
python3 scripts/maj.py --source justice        # une source, puis préparation et contrôles
python3 scripts/maj.py --a-sec                 # dit ce qui serait fait, n'écrit rien
```

`maj.py` n'est qu'un chef d'orchestre : il appelle les scripts existants dans l'ordre ci-dessus, avec les arguments du manifeste `donnees/assistant/sources.json` (pour chaque source : script, fréquence, mode, où lire la date du dernier relevé, sorties). Le manifeste ne recopie aucune date : chacune est lue dans le fichier produit par la source (ou, à défaut, dans la date de son dernier commit). Aucun commit, aucun push : la suite (relecture, PR) reste au skill. La note « Comment ça marche » lira ses dates dans ce manifeste en PR 2.

### 2.5 Extraits de Services Publics+ sous les vigilances (mensuel, consigne du 3 décembre 2026)

Deux couches : un filtre automatique (listes fermées de `qualite.py`, `texte_publiable`) constitue le réservoir ; une revue
d'identifiabilité, faite par Claude Code dans la session de mise à jour, décide de ce qui s'affiche. Un texte non revu ne
s'affiche jamais. Les verdicts (`donnees/assistant/retours_spp_revue.json`) sont les seules données qui dépendent du jugement.

1. **Export** : télécharger « Liste des expériences partagées par les usagers » (DITP, data.gouv.fr) dans
   `~/Documents/cartographie/qualite_spp/export_AAAAMMJJ/` (jamais dans le dépôt : pseudonymes et textes complets ; `.gitignore`,
   contrôle R8). Si les colonnes ont changé, `qualite.py` s'arrête et le dit.
2. **Régénération** : `qualite.py … --spp <export> --date-spp AAAA-MM-JJ` écrit `qualite.json` et le réservoir hors dépôt
   (`candidats_spp.json`, à côté de l'export : les 30 plus récents qui passent le filtre, par cible). Puis `build_index.py`
   réécrit entièrement `retours_spp.json` à partir de ce réservoir : **purge à la source**, un retour retiré de l'export n'y reste
   pas, même s'il a un verdict (contrôle R11).
3. **Revue** : `revue_spp.py lots` prépare les lots des seuls nouveaux candidats (hors dépôt) ; Claude Code les lit et rend un
   verdict A, B ou C par texte avec une raison générale ; `revue_spp.py verdicts <fichier>` les verse (refus si une raison cite le
   texte) ; relancer `build_index.py`, puis `lots`, jusqu'à « Rien à revoir ». Un texte déjà jugé n'est jamais rejugé. Charge
   mesurée au 3 décembre 2026 (première revue, rien en cache) : 931 textes, 16 tours, 30 lots de 50 au plus.
   Verdicts de l'éditeur (son fichier de lot : `{lot, revu_le, verdicts: [{empreinte, verdict}]}`, empreintes et niveaux, sans texte) : même commande ; raison générale du niveau, lot et date au journal « revues » du fichier (14 décembre 2026, lot_01). Ordre d'affichage : A d'abord, puis B, chacun du plus récent au plus ancien (`revue_spp.selection`, contrôles R5 et R13).
4. **Contrôle par l'éditeur** : 10 extraits affichés tirés au hasard (graine notée), relus avant le merge.
5. **Signalement** : un extrait signalé (formulaire « Signaler un extrait », étiquette `signalement-extrait`) reçoit le verdict C
   (`revue_spp.py verdicts`, avec `"remplace": true`) et sort à la mise à jour suivante au plus tard.

### 2.6 Codification des démarches nouvelles (consigne du 6 décembre 2026, phase 1)

Toutes les démarches du catalogue en attente d'enrichissement (depuis la partie A de la consigne « l'explorateur », 7 décembre
2026 ; avant, seulement celles d'au moins 10 dossiers ou de l'index) sont codées dans `donnees/assistant/codification_nouvelles.json`,
lu par `build_index.py` en secours (une démarche enrichie n'en lit jamais rien) et reporté dans le catalogue par
`codification_catalogue.py` (point 6).

1. **Après le catalogue** (mensuel) : le catalogue ajoute les démarches nouvelles, en attente.
2. **Règles, chaque semaine** : `codification_regles.py` (préparation, avant `build_index`) applique à l'export du jour les
   règles SQL de `classification/` reprises telles quelles : comptes de champs et de pièces, informations et pièces récupérables
   par API, siège redondant, `a_siret`, `a_rna`, `for_individual`, région, numéro CERFA, fiche service-public liée ; et deux
   règles de la partie A : E1 `essentielle` (Observatoire, 99,9 %) et M1 `ministere` estimé (`regle: "M1"`, organisme dont
   les démarches enrichies, au moins 3, ont toutes le même ministère ; 97 à 98 %). `source: "regle"`, idempotent, jamais
   par-dessus un champ jugé.
3. **Public (`categorie`) en cascade, règles d'abord, jugement ensuite** (consigne du 6 décembre 2026, PR 2) :
   - **règles, chaque semaine** : `codification_regles.py` lit `donnees/assistant/codification_regles_public.json` (règles
     lisibles, datées, graine de l'échantillon de test notée) et code `source: "regle"` (avec `regle`: P1…) les seules démarches
     en attente où les règles admises s'accordent ; jamais une enrichie, jamais `agent_public`, jamais par-dessus un champ jugé.
     Une règle n'est admise (`regle_admise`) qu'avec une précision stricte d'au moins 95 % sur le stock enrichi **et** sur les
     500 démarches de l'échantillon de test (graine 20261206), et un support d'au moins 30 : seuils à ne pas abaisser. Les
     règles sont réapprises à la main avec `apprendre_regles_public.py --echantillon <echantillon_500.csv>` (stock enrichi hors
     échantillon, types de champs seulement, aucun texte, aucun appel réseau) ;
   - **jugement, chaque mois, sur le reste seulement** : `codification_jugement.py lots` (démarches sans public, de la plus
     lourde à la plus légère, lots de 100 hors dépôt, avec l'indice des règles de niveau 0 non appliquées : `a_siret = 1` →
     `personne_morale`, `a_rna = 1` → `association`), jugés par Claude Code avec `codification_conventions.md` et
     `classification/prompt_template.txt`, puis `codification_jugement.py verser <verdicts.tsv>` (`source: "claude_code"`) ;
     les corrections de l'éditeur avec `--editeur` (`source: "editeur"`, jamais rejugées). Un jugement peut préciser une
     règle ; il est alors écrit en `claude_code`.
   - `personne_morale` (public professionnel non précisé) est une valeur permise : le moteur la rend trouvable par les filtres
     entreprise, association et collectivité, pas par le filtre particulier. `agent_public` fait sortir la démarche du
     répertoire (`build_index.py`) : jamais par règle, jamais en cas de doute (`indetermine`).
   Tant qu'il reste des démarches sans public, `maj.py` reprend dans le rapport l'alerte « N démarches nouvelles sans
   codification du public (M dossiers) », sans blocage ; il ne lance pas le jugement.
4. **Non codés** (restent « en attente ») : niveau d'origine, gain usagers du préremplissage, typologie, durées,
   `categories_detail`, opportunités, moment de vie. Le mix du compteur reste celui des démarches enrichies. Niveau estimé et
   gains calculés : point 8.
5. **Contrôles** : `test_codification.py` (K1 à K21 : forme et valeurs, règles, jamais d'écrasement, secours, garde-fous des
   règles du public, qualification, catalogue et marqueur, totaux, report, explorateur, règles E1 et M1, démarches de test,
   niveau estimé et gains), `test_catalogue.py`
   (C4, C5 : valeurs codifiées jamais effacées ni recalculées) et leurs cas faux dans `test_mutations.py`.
6. **Report dans le catalogue** (`codification_catalogue.py --carto <carto>`, préparation de `maj.py`, après la codification) :
   champs codés écrits dans `app_demarches_0..3.json` et dans la copie de travail `<carto>/app/app_demarches.json`, démarches
   en attente seulement ; `enrichissement_en_attente` reste vrai, marqueur `codification: {champ: source}` (« regle »,
   « regle M1 » pour le ministère estimé, « claude_code », « editeur ») lu par l'explorateur (repères « codé », « estimé »,
   « relu », « nouv. »). Abandon si une démarche enrichie devait changer ; idempotent. `update_demarches_catalog.py` ne les
   efface ni ne les recalcule (`fusionner_export`, `codifiees_intactes`, `--corriger-siret-rna` qui saute un champ codifié).
   Ordre du mois : catalogue → règles → jugement et `verser` → report → `build_index`.
7. **Démarches de test** (consigne du 7 décembre 2026) : définition unique `scripts/assistant/demarches_test.py`
   (`est_demarche_test`), motifs, protections, seuil (30 dossiers) et décisions de l'éditeur (`tests_confirmes`,
   `vraies_demarches`, jamais réécrites) dans `donnees/assistant/demarches_test.json`. Test certain sous le seuil ou confirmé :
   écarté ; au-dessus du seuil ou douteux : gardé et présenté ; protégé (objet d'évaluation réel) : gardé. Une démarche en
   attente reconnue test est marquée (`demarche_test`, `test_motif`) dans le fichier de codification puis le catalogue, sort de
   la codification (champs remis à l'état non codé), du répertoire (`build_index.py`) et des vues par défaut de l'explorateur.
   Aucune ligne n'est retirée du catalogue ; aucune démarche enrichie n'est marquée. Rapport de `maj.py` : alertes « N
   démarches nouvelles détectées comme tests » et « N démarches nouvelles douteuses », avec leur liste. Contrôles K14 à K17.
8. **Niveau estimé et gains** (consigne « niveau estimé et gains », décembre 2026) : `scripts/assistant/niveau_estime.py`,
   règles, seuil (95 %) et échantillon de 500 dans `donnees/assistant/niveau_estime.json`, paramètres lus dans
   `donnees/gains/parametres_v10.csv`. `codification_regles.py` écrit, pour les démarches en attente hors test et dans des
   champs à part, `niveau_estime` (R1 : `nb_pj ≥ 8` → complexe ; R2 : `nb_champs + 5 × nb_pj ≤ 33` et `nb_champs ≤ 19` →
   simple ; précision revérifiée à chaque passage sur les enrichies et l'échantillon, règle sous le seuil non appliquée avec
   ALERTE), `gain_admin_{bas,central,haut}_calcule` (règle GA, exact sans niveau) et `gain_demat_{bas,haut}_estime` (là où
   le niveau est estimé) ; jamais `niveau_brut_v7` ni un `gain_*_v7`. Gains calculés sur les dossiers du catalogue : relancer
   la codification après chaque mise à jour du catalogue. Le gain usagers du préremplissage n'est pas calculé. Aucun total
   (mix, bloc D, compteur) ne les lit. Contrôles K18 à K21.

## 3. Lien avec le skill `maj-demarches-form2026`

*Fait le 6 décembre 2026 : le skill est versionné dans le dépôt (`.claude/skills/maj-demarches-form2026/SKILL.md`), décrit `maj.py` et ce qui reste manuel ; `scripts/test_maj.py` vérifie qu'il cite des commandes qui existent. La source `qualite` est séparée en `observatoire` (par édition) et `spp` (mensuelle). Ci-dessous, l'état d'avant.*

**Ce qu'il couvre déjà**
- le catalogue mensuel : `update_demarches_catalog.py`, mix, `update_compteur_parametres.py` ;
- l'index du répertoire (étape 5) : slim, descriptions, `build_index`, France services, `selections`, `actualite`, communes, assemblage, tests, contrôle des contacts ;
- les fiches DILA chaque semaine.

**Ce qui manque**
- les collectes du 26 au 29 novembre : préfectures, justice, sites des collectivités, RDV Solidarités, contacts des pages DN, contacts des fiches ;
- la mesure sur les questions de référence et la comparaison avec la version précédente ;
- la carte : vérification des tuiles IGN et de Leaflet (SRI) ;
- la fiche démarche (maquette hors dépôt, `fiches.py`), à brancher sur le même export quand elle entrera dans le dépôt ;
- une règle à reprendre du skill : l'artefact ne se publie que sur demande explicite.

**Proposition**
- L'étape 5 du skill devient une seule commande : `python3 scripts/maj.py`.
- Le skill garde ce qui demande un jugement : lecture du rapport, validation des sélections de l'accueil, échéances, PR.
- Le catalogue mensuel reste une étape à part, mais `maj.py --etage collecte` le signale quand il est dû.

## 4. Plan de migration (5 PR, sans rien casser en ligne)

| PR | Contenu | Garde-fou |
|---|---|---|
| 1 (faite) | `maj.py` (orchestration des scripts existants), `sources.json`, `compare_maj.py`, `test_maj.py`, ce fichier. Aucun changement de règle ni de page. | Vérifié : la préparation rejouée sur les entrées du 22 novembre redonne les mêmes fichiers, sauf `plus_demandees.json`, déjà en retard sur l'index (voir ci-dessous) ; CI verte. |
| 2 | Dates des sources lues dans `sources.json` par `page_comment.py`. | Page « Comment ça marche » identique, hors dates. |
| 3 | Préparation des champs par démarche (`fc`, `pub`, `ti`, `jum`, `tt`, `gu`, `av`, `aff`) dans l'index. La page les lit, avec un repli sur l'ancien calcul pendant une PR. | Test d'égalité ancien et nouveau sur les 19 677 démarches ; `mesure.js` : 0 question ne change. |
| 4 | Contacts (a) et RDV préparés (`contacts.json`) ; `ou_aller.js` ne garde que la partie qui dépend de la commune. Retrait des replis. | Égalité des « Contacts utiles » sur un échantillon de 500 démarches × 3 communes ; mesure inchangée. |
| 5 | Skill mis à jour. Collectes courtes en GitHub Actions (mensuelles, une PR automatique par mise à jour, jamais de merge automatique). | Une PR de test sur une branche ; rien ne s'écrit sur `main`. |

**Garde-fous communs**
- L'artefact n'est republié qu'à la demande de l'éditeur, après la PR 4.
- Entre deux PR, la page en ligne reste celle de `main`, qui fonctionne seule.

**Entrées encore hors dépôt** : slim, descriptions, XML DILA, `app_demarches` source. Elles empêchent la mise à jour de l'index en GitHub Actions. Deux voies sont possibles, à décider :
- (a) Actions télécharge l'export et les fiches DILA, puis extrait slim et descriptions dans le runner, comme `maj_dila.py` ;
- (b) on garde l'index en local.

Décision du 29 novembre 2026 : (a), en PR 5.

**Constat de la PR 1** : `selections.py`, rejoué sur l'index actuel avec l'édition 15 de l'Observatoire, change 12 lignes de `plus_demandees.json` (organisme affiché d'une démarche à variantes, quatre fiches proposées). Le fichier n'a pas été régénéré depuis le 22 novembre, alors que l'index a changé. Ce n'est pas corrigé dans la PR 1 (aucune donnée ne change) : la prochaine mise à jour le régénérera, à valider comme toujours par l'éditeur.

## 5. Pérennité de la codification (chantier du 11 décembre 2026)

La codification des 9 au 11 décembre 2026 (`dl`, `sv`, `rg`, codes ministère, portées corrigées, fichiers par département, points d'accueil numériques) doit survivre aux mises à jour des bases. Principe : **tout fichier généré se régénère depuis l'export et les fichiers éditoriaux**, jamais à la main ; un conflit de fusion sur un fichier généré ne se résout pas à la main (fusionner `main`, sans rebase ni force-push, puis régénérer).

### 5.1 Inventaire : où naît chaque élément, qui le lit, ce qui le réécrit

| Élément | Naît dans | Lu par | Réécrit à la prochaine mise à jour par | Contrôle |
|---|---|---|---|---|
| `dl` (index) | `services_dn.py` (`champ_dl`) | `moteur.js` (`depEffectif` : `dl`, sinon `dep`), `ou_aller.js` | `services_dn.py` (retire puis réécrit `sv` et `dl` de chaque démarche) | SV14 ; garde-fou (b) |
| `sv` (index) | `services_dn.py` : rang du service dans `services_dn.json` | « Parcourir » (gabarit), `regimes.py` (famille du service) | `services_dn.py` ; **le numéro change à chaque service ajouté** | SV1 ; garde-fou (c) et service désigné comparé par identité (département, nom, SIRET) |
| `rg` (index) | `regimes.py` (règles du script, décisions des 10 et 11 décembre) | `ou_aller.js` | `regimes.py`, après `services_dn.py` (chacun réécrit son champ en fin d'enregistrement : l'ordre `build_index` → `services_dn` → `regimes` est nécessaire pour un index identique) | `regimes.py --check`, RG témoins de `test_donnees.py`, `test_regimes.py` ; garde-fous (a), (c) |
| codes ministère (`services_dn.json`, 4e champ de chaque démarche) | `services_dn.py`, libellés déclarés (catalogue, champ `z`) rangés par `ministeres.json` | filtre « ministère » de « Parcourir », `page_comment.py` | `services_dn.py` | SV16 ; libellé inconnu : arrêt de `services_dn.py` (G6 de `test_maj.py`) ; garde-fou (c) « sans ministère » |
| `services_corrections.json` | éditorial (Philippe) | `services_dn.py`, `page_comment.py` | jamais (éditorial) | SV10 ; `services_dn.py` signale une correction sans démarche ou sans service (« ALERTE », reprise par `maj.py`) |
| `portees_corrigees.json` (champ « source » : Annuaire, date) | éditorial (Philippe) | `build_index.py` (portée et département), `organismes_sirene.py` | jamais (éditorial) | S1, S2 de `test_donnees.py`, SPF de `test_moteur.js` ; garde-fou (d) |
| `operateurs_nationaux.json` | éditorial (Philippe) | `services_dn.py`, `page_comment.py` | jamais (éditorial) | SV13 ; « ALERTE » de `services_dn.py` si une clé ne désigne aucun service |
| `ministeres.json` | éditorial (Philippe) | `services_dn.py` (copié dans `services_dn.json`), `page_comment.py` | jamais (éditorial) | SV16 |
| `voisins_departements.json` et fichiers par département | `lieux_departements.py` (R = 50 km, marge 2 km) | `ou_aller.js` (chargés à la demande) | `lieux_departements.py`, **étape de la préparation depuis ce chantier** (avant : seulement en fin de `france_services.py` et `mediation_numerique.py`, donc pas après une collecte de `communes`) | `lieux_departements.py --check`, L1 à L5, `test_carte_departements.py` |
| `points_numeriques_prefectures.json` | `points_numeriques.py`, liste du ministère de l'Intérieur du 28 mars 2019 (hors dépôt) | `ou_aller.js` (« etr » seulement), `regimes.py` | **rien** : source figée, mise à jour sur décision de Philippe | P1 à P5 de `test_donnees.py` ; `points_numeriques.py --check` sur le poste de l'éditeur |
| balise `noindex` | chaque générateur de page (`assembler_page.py`, `page_comment.py`, `sync_accueil.py`…) | robots | chaque générateur | `test_noindex.py` (manifeste et CI) |
| `carte.js` | module commun, versionné | `assembler_page.py` le recopie dans la page | `assembler_page.py` | `assembler_page.py --check`, `test_carte_departements.py` |

**Ce que la chaîne ne produisait pas ou ne contrôlait pas avant ce chantier** :
- `lieux_departements.py` ne générait qu'en fin de collecte France services ou médiation numérique (une collecte `communes` seule laissait les fichiers par département périmés jusqu'au contrôle) : c'est désormais une étape de la préparation ;
- `test_noindex.py`, `test_mutations.py`, `test_carte_departements.py` n'étaient pas dans les contrôles de `maj.py` (seulement en CI) ;
- aucune comparaison ne gardait `rg`, `dl`, le service désigné ni les comptes de codification d'une version à l'autre ; aucune correction orpheline n'était signalée ;
- rien ne prouvait qu'on sait reconstruire l'index actuel depuis son export : `maj.py --reconstruction`.

**Ce qui reste hors de la chaîne** (connu, non traité ici) :
- la reconstruction exige le slim daté de `date_export` ; les autres sources hors dépôt de `build_index.py` (descriptions, champs, fiches DILA) ne sont pas datées : la reconstruction se lance **avant** la collecte ;
- `points_numeriques.py --check` ne tourne que là où est la source (hors dépôt) ;
- la page « Parcourir » vient du gabarit hors dépôt (`<carto>/assistant/page.html`) : seule `assembler_page.py --check` la garde ;
- les jobs CI « fiches », « contacts », « classement », « liens » restent sur `ubuntu-latest` (seuls « carte » et « regimes » sont épinglés sur `ubuntu-24.04`) ;
- `test_regimes.py` (lent) n'est pas dans le manifeste : CI (job « regimes », 30 min) et liste « à lancer en plus » du skill.

### 5.2 Preuve de reconstruction

`python3 scripts/maj.py --reconstruction` : dans une copie de travail temporaire de `HEAD` (`git worktree`, jamais le dossier de l'éditeur), rejoue `build_index.py`, `services_dn.py`, `regimes.py`, `lieux_departements.py` et `gisement_dila.py` sur l'export de `date_export` (`index_meta.json`), puis compare `index.json`, `index_meta.json`, `services_dn.json`, `voisins_departements.json`, les fichiers par département et `gisement_dila.json` à ceux de `HEAD` (octets, sinon JSON hors clés de date). Code 1 et liste des démarches et champs qui diffèrent sinon. Avant toute mise à jour ; si ce n'est pas identique, s'arrêter et signaler. Le 11 décembre 2026, sur l'export du 8 décembre : 210 fichiers identiques aux octets près, en 19 s.

### 5.3 Garde-fous de `compare_maj.py` (contrôle 6)

Voir le skill (§ Contrôles, « Garde-fous de la codification ») ; seuils « codification » de `sources.json`, proposés le 11 décembre 2026, à valider par Philippe. Cas faux : G1 à G6 de `scripts/test_maj.py`.

### 5.4 Fichiers éditoriaux à préserver (liste unique)

Aucun n'est écrit par un script de la chaîne. Philippe décide de chaque ligne ; Claude Code propose, dans une PR, avec la source.

| Fichier | Qui décide | Relecture | Test qui le vérifie |
|---|---|---|---|
| `donnees/assistant/portees_corrigees.json` | Philippe | une PR par lot, chaque entrée avec motif, source (Annuaire de l'administration) et date | S1, S2 (`test_donnees.py`), SPF (`test_moteur.js`), garde-fou (d) |
| `donnees/assistant/exclusions_editeur.json` (24 décembre 2026) | Philippe | une ligne par démarche écartée : identifiant, motif, date ; jamais de règle | X1, X2 (`test_donnees.py`) ; « ATTENTION » de `build_index.py` pour une référence absente de l'export |
| `donnees/assistant/services_corrections.json` | Philippe (plafond) | remarque et décision par entrée | SV10 (`test_services.py`), cas faux (`test_mutations.py`), « ALERTE » orphelins (`services_dn.py`) |
| `donnees/assistant/operateurs_nationaux.json` | Philippe (plafond) | remarque et décision par entrée | SV13, « ALERTE » clé sans service |
| `donnees/assistant/ministeres.json` | Philippe | une ligne par libellé nouveau, quand `services_dn.py` s'arrête | SV16, G6 (`test_maj.py`) |
| liste des points d'accueil numériques (source figée, hors dépôt) et `points_numeriques_prefectures.json` | Philippe (mise à jour seulement sur sa décision) | rapport d'audit | P1 à P5 (`test_donnees.py`) |
| règles et cas tranchés de `scripts/assistant/regimes.py` | Philippe (décisions des 10 et 11 décembre 2026) | rapport des régimes (CSV d'audit `--audit`) | `regimes.py --check`, RG témoins (`test_donnees.py`), `test_regimes.py` |
| `SP_CORRIGEES` et `SP_A_PART` de `test_donnees.py` | Philippe | rapport des sous-préfectures | S1, S2 |
| `donnees/assistant/retours_spp_suspendus.json` | Philippe : il ajoute une cible, et la retire après sa revue A, B ou C | ligne datée, avec raison et décision ; levée = retirer la ligne, puis relancer `build_index.py` | GF1 à GF3 (`test_donnees.py`), RS5b (`test_moteur.js`) ; ALERTE de `build_index.py` pour une cible inconnue |
| `donnees/assistant/exemples.json` | Philippe | jamais réécrit ; référence disparue signalée | dernier contrôle de `build_index.py` |
| champs `editeur` de `plus_demandees.json` et `a_la_une.json` | Philippe | candidates listées dans la PR | `test_selections.py` (P4 épinglages) |
| `donnees/assistant/echeances.json` | Philippe | aucune date inventée ; « À valider » de `actualite.py` | relecture (pas de test automatique) |
| champs `claude_code` et `editeur` de `codification_nouvelles.json` | Philippe (public jugé chaque mois) | skill, § Codification des nouvelles | `test_codification.py` (jamais d'écrasement) |
| questions de référence, cas témoins, situations de `test_moteur.js` | Philippe | jamais modifiés pour passer un blocage | `mesure.js`, `compare_maj.py`, `test_donnees.py` |
| seuils de `sources.json` | Philippe | jamais modifiés pour passer un blocage | M3, M10 (`test_maj.py`) |

### 5.5 Cas ouverts (notés, non traités)

- **DN-104637** : SIRET fictif 12345678911111 ; l'Annuaire la rattache à la sous-préfecture de Meaux (77). Hors de S2 (`SP_A_PART`), signalée par le garde-fou (f).
- **7 démarches de préfecture à portée inconnue**, sans département : DN-13840, DN-14283, DN-49218, DN-141790, DN-126275, DN-5577, DN-10381 (`rapport_sous_prefectures.md` § 5). Signalées par le garde-fou (f) à chaque comparaison.
