# Gains de la dématérialisation — données dérivées

Production de l'auteur à partir de données ouvertes de data.gouv.fr. Voir `donnees/LICENCE.md`.

## Fichiers

### `demarches_gains_v9.csv`

Un gain estimé par démarche publiée sur demarche.numerique.gouv.fr (paramètres version 9). 34 185 démarches, 18 220 327 dossiers déposés depuis 2018.

**Colonnes** : `demarche` (identifiant) ; `titre` ; `organisme` ; `for_individual` (public particulier si vrai) ; `niveau_brut` (simple/modere/complexe) ; `duree_estimee_totale_s_v7` (temps de remplissage théorique, secondes, inchangé). Secondes épargnées par dossier : `identite_s_v9` (étape d'identité, avant la part FranceConnect) ; `identite_redemandee_s_v9` (à déduire : informations que le formulaire redemande) ; `champs_relies_s_v9` (champs Siret, RNA, RNF, annuaire de l'éducation) ; `adresse_s_v9` ; `duree_realise_s_v9_30`/`_60` (total réalisé, 30 ou 60 % d'usagers passant par FranceConnect) ; `duree_potentiel_s_v9` ; `ratio_realise_v9_30`/`_60`. Puis `nb_dossiers` et, en euros : `gain_admin_bas`/`central`/`haut` ; `gain_usagers_realise_v9_30`/`_60` ; `gain_usagers_potentiel_v9` (hors total) ; `gain_usagers_demat_bas`/`haut` ; `gain_total_bas`/`haut`.

**Calcul**
- **Administration** : coût de traitement évité par dossier (France Stratégie 2018, 6,79 à 10,70 €) × nombre de dossiers déposés.
- **Usagers, dématérialisation** : temps évité par dossier par rapport à un formulaire PDF envoyé par courriel, selon le niveau de complexité de la démarche (`niveau_brut`), valorisé à 7,28 €/h pour un particulier (France Stratégie 2018, tableau 14, d'après le rapport Quinet) ou 44,70 €/h pour une personne morale (Insee, Eurostat 2025). Bas : envoi des pièces seul, soit 2, 4 et 8 minutes (simple, modérée, complexe). Haut : ensemble des étapes, soit 9,5, 14,5 et 26,5 minutes. Le détail des étapes figure dans `donnees/hypotheses/temps_par_etape.csv`.
- **Usagers, préremplissage** (corrigé en version 9) : 10 secondes par information que la plateforme remplit vraiment, moitié moins si le champ est facultatif, aux mêmes taux horaires. Sont comptés : six informations d'identité pour une personne morale, à partir de son SIRET, moins celles que le formulaire redemande ; trois informations pour un particulier passant par FranceConnect ; les informations ramenées par les champs Siret, RNA, RNF et annuaire de l'éducation ; le code postal et la commune du champ Adresse. Les listes (commune, département, région, pays) ne comptent pas : l'usager choisit encore. Le temps épargné ne dépasse jamais la durée du formulaire.
- **Potentiel, hors total** : ce qu'une source publique pourrait fournir et que l'usager saisit ou joint encore.
- **Totaux par démarche** : `gain_total_bas` = `gain_admin_bas` + `gain_usagers_demat_bas` + `gain_usagers_realise_v9_30` ; `gain_total_haut` = `gain_admin_haut` + `gain_usagers_demat_haut` + `gain_usagers_realise_v9_60` (à un centime près, par arrondi).

**Totaux sur l'ensemble du fichier** : administration 123,7 à 195,0 M€ ; usagers, dématérialisation 30,0 à 106,8 M€ ; usagers, préremplissage 6,3 à 6,5 M€ ; **total 160,0 à 308,3 M€**. Potentiel, hors total : 5,6 M€.

**Refaire le calcul** : `scripts/gains_v9.py` refait et contrôle tous les montants depuis les secondes du fichier. Le comptage des champs est dans `scripts/gains/preremplissage_v9.sql` ; il lit la base des champs de l'extraction, qui n'est pas dans le dépôt.

**Un seul champ email a été retiré** d'un titre de démarche avant publication (règle de confidentialité du projet), remplacé par la mention `[adresse électronique retirée]` ; de même pour un numéro de téléphone.

### `parametres_v9.csv`

Les paramètres numériques (constantes, hypothèses, sources) utilisés dans le calcul des gains, version 9 — un paramètre par ligne, avec son unité et sa source ou son statut (mesuré / hypothèse de l'auteur).

### `classement_cerfa_statuts.json`, `classement_cerfa_detail.csv` et `telechargements_dila.csv`

Classement des formulaires CERFA papier de l'onglet du même nom dans `explorer.html`. C'est un ordre de priorité, pas une mesure.

- **`telechargements_dila.csv` :** fichier de la DILA, nombre de téléchargements par version de Cerfa sur un an à fin 2024 (`scripts/telechargements_dila.py`). La colonne du fichier s'intitule « Nombre de téléchargements sur GF » : la DILA a confirmé en novembre 2026 qu'il s'agit des téléchargements sur le site service-public. Un formulaire vaut la somme de ses versions.
- **`classement_cerfa_statuts.json` :** le calibrage, le volume publié avant correction et, dans le bloc `statuts`, l'**export** des décisions et de leurs motifs. Depuis le 23 décembre 2026, les décisions vivent dans les fichiers par code (`donnees/assistant/cerfa/<code>.json`, rubrique `classement`) : on les change là, puis on relance `scripts/classement_cerfa.py`, qui les lit, réécrit l'export, la page et `classement_cerfa_detail.csv`. Ne pas modifier le bloc `statuts` à la main : `--check` le refuse.
- **`classement_cerfa_unitaires.json` :** le gain par téléchargement de chaque formulaire.
- **Total central :** 153 876 242 € avec des sources mélangées, 148 087 599 € avec une lecture provisoire de l'ancien export, 135 979 655 € avec ce fichier, 133 591 568 € depuis le 8 décembre 2026 (retrait du 13984, déjà en ligne). 54 formulaires sont chiffrés au classement, 3 ne le sont pas faute de téléchargement compté, 7 sont retirés, dont un sans gain chiffré (14069, déjà en ligne). Un formulaire retiré parce qu'il est déjà en ligne porte un motif et le lien de son équivalent (contrôle CE1 de `scripts/classement_cerfa.py`).
- **Limites :** un téléchargement n'est pas un dossier. Sur six démarches comparées à l'Observatoire, le rapport va de 0,16 à 4,31 : aucun total n'est une estimation, et l'ordre reste indicatif (13 paires sur 15 concordantes). Le fichier ne compte qu'un canal : l'urbanisme y pèse très peu. Certains formulaires n'y figurent que dans une version antérieure à celle analysée. Le gain unitaire des formulaires remplis par un professionnel reste à revoir. Les seuils de niveau de complexité ne sont pas recalculés.

## Correction du 26 décembre 2026 (version 9)

| Cumul depuis 2018 | Version 8 | Version 9 |
|---|---:|---:|
| Préremplissage réalisé | 6 770 411 à 7 070 915 € | 6 274 608 à 6 499 984 € |
| Gains des usagers | 36,8 à 113,9 M€ | 36,3 à 113,3 M€ |
| Gains de l'administration | 123,7 à 195,0 M€ | inchangé |
| Total | 160 526 198 à 308 824 279 € | 160 030 395 à 308 253 349 € |
| Gains pour 1 € de plateforme (référence 2025) | 23,68 à 45,55 | 23,60 à 45,47 |
| Potentiel, hors total | 4 324 651 € | 5 584 743 € |

- **Cause** : la version 8 comptait comme réalisés des champs qu'une source publique pourrait remplir, mais que l'usager saisit encore. Ils passent dans le potentiel. Elle comptait aussi mal les informations tirées du SIRET.
- **Somme des colonnes** : elle diffère de ces montants de moins de 20 €, parce que chaque ligne est arrondie au centime.
- **Fiches ministères** : reconstruites avec la version 9. Éducation, 11,6 à 20,7 M€ (avant : 11,7 à 20,8) ; Intérieur, 61,7 à 119,2 M€ (avant : 119,3 en haut) ; Justice, 0,36 à 0,62 M€, inchangé.
- **Fichiers** : `demarches_gains_v9.csv` et `parametres_v9.csv` remplacent les fichiers de la version 8, qui restent dans l'historique du dépôt. Les colonnes d'administration et de dématérialisation sont inchangées.

## Date et version

Version 9 des paramètres, données d'activité au 28/09/2026, fichier recalculé le 26/12/2026 (34 185 à 34 397 démarches selon le périmètre, 18,2 millions de dossiers déposés depuis 2018).

## Limites

- **Champ Siret dans une démarche qui connaît déjà le SIRET** : 0,38 M€ (2 283 démarches) sont comptés, car ce champ peut viser un tiers. Rien ne permet de savoir quand il redemande le même SIRET : ce montant est un maximum.
- **Déduction peut-être faite deux fois**, sur le champ Siret et sur l'étape d'identité : 0,03 M€ au plus (1 296 démarches). Aucun arrondi publié n'en dépend.
- **Réalisé et potentiel réunis** dépassent la durée du formulaire dans 9 démarches, pour 2 183 €.
- **Reclassement en potentiel** : dans 899 démarches, le calcul de la version 8 n'a pas pu être refait à la seconde près ; la part reclassée y est répartie au prorata.
- **Non comptés, faute de données** : les champs des blocs répétables, les référentiels, le quotient familial et le statut de boursier. Une adresse à l'étranger est comptée comme une adresse en France.
- Les gains administration (France Stratégie 2018) sont des études étrangères (Australie, Royaume-Uni, Canada), non mesurées en France et non réactualisées.
- Les temps de mise en place et les temps évités par l'usager sont des **hypothèses de l'auteur**, pas des mesures — voir `donnees/hypotheses/` pour le détail, une analyse de sensibilité et un modèle de tableau pour les mesurer.
- Les gains sont des temps et des coûts valorisés, pas des économies budgétaires constatées.
