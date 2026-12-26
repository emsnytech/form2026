# Licence

Ce dossier (`donnees/`) contient deux sortes de fichiers, sous deux régimes distincts :

1. les **productions propres** du projet ;
2. les **jeux de tiers redistribués**, qui gardent la licence et l'attribution de leur producteur.

Les libellés des licences ci-dessous sont ceux de leurs pages officielles et du catalogue de data.gouv.fr, relevés le
16 décembre 2026.

## 1. Productions propres du projet

Il s'agit des tableaux statistiques, des analyses, des classements, des codifications, des notes de méthode, des paramètres
et des sélections éditoriales de FORM 2026.

Elles sont mises à disposition sous **Licence Ouverte / Open Licence version 2.0**
(https://www.etalab.gouv.fr/licence-ouverte-open-licence/), ou, à votre choix, sous **Attribution 4.0 International
(CC BY 4.0)** (https://creativecommons.org/licenses/by/4.0/deed.fr).

Vous êtes libre de les réutiliser, de les copier, de les modifier et de les redistribuer, y compris à des fins commerciales, à
condition de mentionner leur origine :

> **Production de l'auteur à partir de données ouvertes de data.gouv.fr.**

Ce choix de licence vaut **seulement pour les productions propres**. Il ne s'étend pas aux jeux de tiers de la section 2 :
offrir CC BY 4.0 sur ces jeux reviendrait à relicencier des données que le projet n'a pas produites.

## 2. Jeux de tiers redistribués

Ces fichiers reprennent les enregistrements d'un jeu de données publié par un tiers, éventuellement filtrés ou remis en
forme. Chacun **garde la licence et l'attribution de son producteur**.

Licence Ouverte / Open Licence version 2.0 : clause de paternité (texte officiel).

> « mentionner la paternité de l'« Information » : sa source (au moins le nom du « Concédant ») et la date de dernière mise
> à jour de l'« Information » réutilisée. »

La DILA ajoute ses propres exigences, données dans le tableau.

| Fichier(s) | Origine | Licence | Attribution exigée |
|---|---|---|---|
| `assistant/cerfa_registre.json` | DILA (Premier ministre), « Formulaires CERFA de Service-Public.gouv.fr » | Licence Ouverte / Open Licence version 2.0 | « Service-Public.fr/DILA », URL longue de téléchargement, nom du fichier téléchargé et date du fichier (en-tête `attribution` du fichier) ; suivre les demandes de mise à jour publiées dans le forum du jeu de données |
| `assistant/annuaire_siret.json`, `assistant/prefectures.json`, `assistant/justice.json` (fiches de l'Annuaire) | DILA (Premier ministre), « Service-public.gouv.fr - Annuaire de l'administration - Base de données locales » | Licence Ouverte v2.0 d'après la description du jeu de données ; le catalogue de data.gouv.fr indique « Licence Ouverte / Open Licence » | « Service-Public.gouv.fr /DILA », URL d'accès longue de téléchargement, nom du fichier téléchargé et date du fichier ; suivre les demandes de mise à jour publiées dans le forum du jeu de données |
| `assistant/contacts_sp.json`, `assistant/details_sp.json` | DILA (Premier ministre), « Fiches pratiques et ressources de Service-Public.gouv.fr Particuliers » (et ses équivalents Professionnels et Associations) | Licence Ouverte v2.0 d'après la description ; le catalogue indique « Licence Ouverte / Open Licence » | « Service-Public.gouv.fr /DILA », URL complète de téléchargement, nom du fichier et date du fichier ; suivre les mises à jour publiées dans le forum |
| `assistant/actualite_nationales.json` | DILA (Premier ministre), « Service-Public.gouv.fr - Actualités Particuliers » | Licence Ouverte v2.0 d'après la description ; le catalogue indique « Licence Ouverte / Open Licence » | « Service-Public.gouv.fr / DILA », et les mêmes mentions ; suivre les mises à jour publiées dans le forum |
| `assistant/justice.json` (structures et compétences) | Ministère de la Justice : « Données géocodées des structures de la Justice » ; « Liste des juridictions compétentes pour les communes de France » | « Licence Ouverte / Open Licence » (structures) ; « Licence Ouverte / Open Licence version 2.0 » (compétences) | clause de paternité de chaque licence : source et date de mise à jour |
| `assistant/france_services.json`, `assistant/france_services/` | Agence nationale de la cohésion des territoires, « Liste des structures labellisées France services » | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `assistant/mediation_numerique.json`, `assistant/mediation_numerique/` | Cartographie Nationale des lieux de médiation numérique, « Lieux de médiation numérique sur le territoire National fournis par La Cartographie Nationale » | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `assistant/sites_collectivites/` | Agence nationale de la cohésion des territoires, « Données de la Présence Numérique des Territoires » | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `assistant/organismes_sirene.json` | Insee, « Base Sirene des entreprises et de leurs établissements (SIREN, SIRET) », lue par l'API Recherche d'entreprises (DINUM) | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `assistant/retours_spp.json` (extraits revus) | Direction interministérielle de la transformation publique, « Liste des expériences partagées par les usagers » (Services Publics+) | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `fiches-ministeres/methode/sources/insee_populations_reference_2023_departements.csv` | Insee, « Populations de référence » | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `fiches-ministeres/methode/data/nb_dossiers_deposes_par_mois.csv` | demarche.numerique.gouv.fr, « Utilisation du service demarche.numerique.gouv.fr » | Licence Ouverte / Open Licence version 2.0 | clause de paternité |
| `assistant/points_numeriques_prefectures.json` | Ministère de l'intérieur, « DEMARCHES EN LIGNE: L'ETAT VOUS AIDE AVEC LES POINTS D'ACCUEIL NUMERIQUES » (liste du 28 mars 2019) | **Open Data Commons Open Database License (ODbL) v1.0** (https://opendatacommons.org/licenses/odbl/1-0/) | ODbL 4.2 et 4.4 : base redistribuée sous ODbL seulement, avec la licence ou son URI ; partage à l'identique des bases dérivées. Dans FORM, cette liste ne sert qu'à poser un indicateur (le régime etr) ; index.json n'en redistribue pas le contenu. |
| `assistant/contacts_dn/`, `assistant/limites_dn.json`, `assistant/accessibilite_plateformes.json` | pages publiques de demarche.numerique.gouv.fr (DINUM) | pied de page du site : « Sauf mention contraire, les données publiques de ce site sont sous licence etalab 2.0 » | clause de paternité de la Licence Ouverte 2.0 |
| `assistant/details_dn/` | descriptif des démarches publiées sur data.gouv.fr, et pages publiques de demarche.numerique.gouv.fr | **Open Data Commons Attribution License (ODC-By) v1.0** pour le descriptif (https://opendatacommons.org/licenses/by/1-0/) ; licence etalab 2.0 pour les pages | ODC-By 4.2 : redistribuer la base sous cette licence, avec la licence ou son URI ; ODC-By 4.3 pour une production publiée |

**Jeux dont la licence n'a pas été trouvée.** Ils sont listés sans qu'aucune licence ne leur soit prêtée :
- `assistant/communes.json` (API Géo de l'État) ;
- `assistant/rdv_solidarites.json` (pages publiques de RDV Solidarités) ;
- `assistant/questions_reference_annuaire.json` (statistiques publiques de l'Annuaire des démarches numériques) ;
- `fiches-ministeres/rdv_cdad_metabase.json` (tableau de bord public de RDV Service Public) ;
- `fiches-ministeres/methode/sources/connexions_proconnect_*` (exports du tableau de bord public de ProConnect) ;
- `gains/telechargements_dila.csv` (fichier transmis par la DILA).

**Productions qui contiennent des extraits de tiers.** Plusieurs productions propres reprennent des champs de ces jeux, en
plus de leurs propres calculs. C'est le cas d'`assistant/index.json`, d'`assistant/services_dn.json`, de `gains/`, de
`base-juridique/` et d'`obligations-sva/` (liste « Silence vaut accord », base LEGI et fiches de la DILA, toutes trois sous
« Licence Ouverte / Open Licence »). Leurs sources sont nommées dans le LISEZMOI de chaque sous-dossier.

Le descriptif de Démarche Numérique, dont plusieurs de ces productions dérivent, figure au catalogue de data.gouv.fr sous
« Open Data Commons Attribution License » (odc-by), et non sous l'ODbL. L'ODC-By distingue deux cas :
- **une œuvre produite à partir de la base** (une page, une analyse, un graphique) demande seulement une mention de la
  source (art. 4.3) ;
- **une base dérivée que l'on diffuse publiquement** doit, elle, l'être sous cette même licence (art. 4.2.a).

index.json étant une base dérivée du descriptif de Démarche Numérique, c'est vraisemblablement le second cas qui
s'applique. Lecture à faire confirmer par un juriste avant d'être tenue pour acquise.

**Cas à part : `assistant/index.json` et cinq familles de fichiers.** Couverture mesurée, en démarches, sur les 12 512
de `assistant/index.json` :

| Fichiers | Démarches couvertes |
|---|---|
| `assistant/details_dn/*` | 12 439 (99 %) |
| `assistant/contacts_dn/*` | 11 948 (95 %) |
| `gains/demarches_gains_v10.csv` | 11 299 (90 %) |
| `base-juridique/juridique_niveau1.csv` | 11 292 (90 %) |
| `assistant/services_dn.json` | 10 332 (83 %) |

S'ils relèvent de l'article 4.2.a, `assistant/index.json` et ces cinq familles ne peuvent pas être proposés « sous Licence
Ouverte 2.0 ou CC BY 4.0 au choix » comme les productions propres du projet. Ils sont donc listés à part, avec cette
réserve, sans que la question soit tranchée ici.

Question à poser au juriste : « contacts_dn et details_dn tirent leurs colonnes des pages publiques des démarches, et non
du fichier descriptif ; seule la liste des démarches vient du descriptif. Une base dont l'ensemble des lignes provient du
descriptif, mais dont les colonnes viennent d'ailleurs, est-elle une base dérivée au sens de l'article 4.2.a ? »

**Point ouvert, non traité ici.** `assistant/points_numeriques_prefectures.json` (ODbL) est copié dans l'artefact par
`scripts/assistant/assembler_page.py`, et la page de l'artefact ne porte aucune mention de l'ODbL. Une base ODbL y est
donc diffusée sans sa notice. C'est à régler quand l'artefact recevra son bloc d'attribution.

## Ce que ce dossier ne contient pas

- **Adresses électroniques et numéros de téléphone : seulement ceux que publient les sources.** Les seuls présents sont
  des contacts de services, publiés par leur source. Ils figurent dans les fichiers que `scripts/retirer_contacts.py`
  admet en exception, chacun avec sa justification : `assistant/contacts_dn/`, `assistant/details_dn/`,
  `assistant/contacts_sp.json`, `assistant/france_services.json` et `assistant/france_services/`, `assistant/justice.json`,
  `assistant/mediation_numerique.json` et `assistant/mediation_numerique/`. Partout ailleurs, il n'y en a aucun :
  `retirer_contacts.py --check` le vérifie dans la CI. Dans `assistant/cerfa_registre.json`, les trois valeurs concernées
  sont masquées.
- **Aucun texte libre d'usager non revu.** Les seuls textes d'usagers publiés sont les extraits de Services Publics+ de
  `assistant/retours_spp.json`. Ce sont des extraits courts, publiés après une revue d'identifiabilité (verdicts A et B ; aucun extrait C n'est publié). Leur
  revue est consignée dans `assistant/retours_spp_revue.json` par empreinte, sans texte.
- **Aucun pseudonyme, numéro de dossier ni clé.** Cette vérification est faite avant publication : voir le LISEZMOI de
  chaque sous-dossier.
