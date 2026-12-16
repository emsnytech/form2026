# Registre des formulaires CERFA (DILA) : `cerfa_registre.json`

Chantier CERFA, PR A (16 décembre 2026). Cette PR **charge** la source et n'en fait rien d'autre. Elle n'est jointe à aucun
autre fichier, ne corrige aucun numéro et ne modifie aucune page. On vérifie d'abord que la source est fidèle
(`scripts/assistant/test_cerfa_registre.py`). Les rapprochements viendront en PR B, et ils ne corrigeront rien non plus.

## D'où elle vient

| | |
|---|---|
| Jeu de données | « Formulaires CERFA de Service-Public.gouv.fr », sur data.gouv.fr : https://www.data.gouv.fr/datasets/formulaires-cerfa-de-service-public-gouv-fr |
| Producteur | Premier ministre / Direction de l'information légale et administrative (DILA). La DILA attribue les numéros CERFA. Les données sont renseignées par les organismes émetteurs (ministères, agences, caisses nationales) lors de leurs demandes d'enregistrement. |
| Fichier téléchargé | `servicePublicCerfasOpendata_v10-latest.zip`, à l'adresse https://lecomarquage.service-public.gouv.fr/cerfas/1.0/complet/zip/servicePublicCerfasOpendata_v10-latest.zip. L'archive pèse environ 229 Ko. Elle contient un seul fichier `cerfas.xml` (environ 1,7 Mo) et ses schémas XSD (`Schemas/1.0/`). |
| Instantanés | Des archives datées (`servicePublicCerfasOpendata_v10.AAAAMMJJ-HHMMSS.zip`) sont gardées dans le même dossier depuis le 2 novembre 2026. Le nom de celle qui correspond à « latest » est noté dans `attribution.instantane`. |
| Fréquence de la source | Régénérée chaque nuit, et parfois plusieurs fois par jour les jours ouvrés. La page du jeu de données annonce « vers 4h30 ». La balise `dc:date` de l'instantané du 16 décembre 2026 dit 02:30:53Z, soit 3 h 30 à Paris. |
| Fréquence de la collecte | Hebdomadaire, comme la chaîne : source `cerfa_registre` de `sources.json`, étage « collecte » de `maj.py`. |
| Script | `scripts/assistant/cerfa_registre.py`. Sans option, il télécharge la dernière archive. `--zip <archive>` lit une archive locale. |

## Licence et attribution

Les données sont publiées sous **Licence Ouverte v2.0 (Etalab)** :
https://www.etalab.gouv.fr/wp-content/uploads/2017/04/ETALAB-Licence-Ouverte-v2.0.pdf. Le fichier XML renvoie, en
`dc:rights`, aux mentions légales de service-public.gouv.fr.

**L'attribution est une obligation de la licence**, pas un ornement. Partout où ces données seront affichées, il faudra
mentionner :

1. la paternité : **« Service-Public.fr/DILA »** ;
2. l'URL longue de téléchargement ;
3. le nom du fichier téléchargé ;
4. la date du fichier.

Le fichier produit porte ces quatre informations en en-tête, dans le bloc `attribution` : `paternite`,
`url_telechargement`, `fichier` (avec `instantane`, le nom daté) et `date_fichier` (`dc:date` du XML). Un affichage futur
(l'étage 0) doit les lire là, jamais les recopier en dur. Le test R1 vérifie qu'elles sont présentes.

**Demandes de mise à jour.** La licence oblige aussi le réutilisateur à tenir compte des demandes de mise à jour que la DILA
publie ponctuellement dans le **forum (discussions) du jeu de données sur data.gouv.fr**. Le projet doit les suivre : à
chaque mise à jour mensuelle, lire les discussions de la page du jeu de données.

**Contact.** Pour joindre le producteur, utiliser l'adresse de la DILA indiquée dans la section « Contact » de la page du
jeu de données. Elle n'est pas recopiée ici : le dépôt ne contient aucune adresse électronique, et
`retirer_contacts.py --check` le vérifie.

## Ce qu'elle contient

Une entrée par `VersionCerfa`. Au 16 décembre 2026 (instantané de 2 h 30), on compte :
- 2 055 versions ;
- 2 035 codes distincts ;
- 19 codes qui ont plusieurs versions.

Pour chaque code, une seule version porte `racine: true`, et c'est la plus haute.

Champs retenus (noms de la source) :

| Champ | Contenu | Rempli |
|---|---|---|
| `ID` | numéro complet, « code*version », par exemple `10024*35` | 100 % |
| `code` | **identité stable du formulaire** (5 chiffres) | 100 % |
| `version` | **millésime** : l'édition, le suffixe après l'astérisque (2 chiffres) | 100 % |
| `racine` | `true` pour la version en vigueur du code | 100 % |
| `type` | `static` (1 256), `dynamic` (511), `specimen` (13) ; absent pour 275 | 87 % |
| `url`, `urlRacine`, `urlPage` | formulaire (PDF ou page), adresse sans millésime, page de présentation | variable |
| `Titre` | intitulé | 100 % |
| `NumeroEmetteur` | numéro propre à l'émetteur (par exemple `2777-SD`) | 17 % |
| `DateCreation`, `DateEffet`, `DateHomologation` | dates | 99 %, 96 %, 99 % |
| `Emetteur` | `{ministere, service}` | 96 % |
| `AttributionMinisterielle` | liste de codes (`justice`, `santeSolidarites`…) | 99 % |
| `FondementsJuridiques` | paragraphes de texte | 50 % |
| `Notice` | `[{url, code, version}]` | 31 % |
| `Annexe` | `[{numero, url}]` | 5 % |
| `Legifrance` | `[url]` | 4 % |
| `DemarcheEnLigne` | url de la démarche en ligne | 2 % |
| `CerfaGuide` | url du « Cerfa guidé » | 3 % |

Une clé absente de la source est absente de l'entrée, pour que les taux de remplissage restent fidèles.

Non retenus, et comptés en en-tête (`non_retenus`) :
- `CouvertureGeographique` (2) ;
- `Odl` (1) ;
- `AnnexeRefCerfa` (2) ;
- les `urlRacine` et `urlPage` des annexes et des notices.

En-tête du fichier :
- `attribution` et `licence` ;
- `date_extraction` ;
- `balises` et `attributs` : l'inventaire complet, compté, de ce qui se trouve sous `VersionCerfa` ;
- `schema` : les éléments et attributs déclarés par `Cerfas.xsd` ;
- `contacts_masques`.

**Contacts.** Chaque valeur passe par `masquer_donnees()`, la règle du projet : ni adresse électronique ni téléphone. Au
16 décembre 2026, les fondements juridiques d'un formulaire de la BnF contenaient une adresse électronique, qui a été
masquée. Les autres valeurs sont reprises telles quelles.

## Ce qu'elle NE contient pas

**Aucun champ de formulaire.** Ni le XML ni son schéma ne décrivent les champs, rubriques, cases ou questions des
formulaires. Le registre décrit le formulaire (son numéro, son titre, son émetteur, ses dates, ses liens), jamais son
contenu.

Le test R5 vérifie cette absence de deux façons :
- **Le filet : un inventaire figé.** R5 compare la liste exacte, par leurs noms, de ce que contenait l'instantané du
  16 décembre 2026 :
  - les 18 balises du XML : `Annexe`, `AnnexeRefCerfa`, `AttributionMinisterielle`, `CerfaGuide`,
    `CouvertureGeographique`, `DateCreation`, `DateEffet`, `DateHomologation`, `DemarcheEnLigne`, `Emetteur`,
    `FondementsJuridiques`, `Legifrance`, `Notice`, `NumeroEmetteur`, `Odl`, `Titre`, `VersionCerfa` et `p` ;
  - les 18 éléments du XSD : les mêmes, sans `p` et avec `Cerfas` ;
  - les attributs du XML et du XSD.

  Toute balise, tout élément et tout attribut nouveau **fait échouer le test, quel que soit son nom**. Ainsi `<Libelle>`,
  `<Intitule>`, `<Donnee>` ou `<Bloc>` sont attrapés, alors qu'un motif de noms les laissait passer.
- **Le diagnostic : un motif de noms** (champ, rubrique, question, field, saisie, input, zone, cadre, case). Il qualifie
  l'écart de « NOUVELLE MAJEURE » quand le nom est parlant. La collecte donne alors la même ALERTE. Le motif complète
  l'inventaire, il ne le remplace pas.

**Mettre à jour l'inventaire figé est une DÉCISION, pas une correction de test.** La liste changera un jour, et
légitimement. Quand R5 échoue sur un écart, on regarde d'abord pourquoi : on lit la balise nouvelle dans `cerfas.xml` et
son schéma, et on vérifie si elle décrit le contenu du formulaire. C'est seulement ensuite, et sur décision de Philippe,
qu'on ajuste les listes `BALISES_XML`, `ELEMENTS_XSD`, `ATTRIBUTS_XML` et `ATTRIBUTS_XSD` de `test_cerfa_registre.py`.

Le périmètre ne contient pas non plus, d'après la page du jeu de données :
- les formulaires archivés ;
- les formulaires en cours d'homologation ;
- les formulaires dont la date d'effet est dans le futur ;
- les PDF eux-mêmes : la source ne donne que des liens.

## Jamais de blocage

La collecte ne bloque jamais la chaîne (leçon de la #166) :
- **source injoignable, archive illisible, XML d'une autre forme** (racine inattendue, aucune `VersionCerfa`, `ID` qui ne
  recompose pas `code*version`, effectif en chute de plus de 20 %) : « ALERTE : … ». Le fichier précédent est gardé, et
  le script sort en code 0. `maj.py` reprend les ALERTES dans le rapport.
- **balise ou attribut inconnu** : ALERTE, et le fichier est écrit quand même.

## Contrôle

`scripts/assistant/test_cerfa_registre.py` contient les règles R1 à R6, chacune avec ses cas faux. Il tourne dans la CI
(job `carte`) et dans les contrôles de `maj.py`.

Les effectifs et les taux ont une tolérance, parce qu'ils bougeront :
- 5 % relatifs, et au moins 5 unités, sur les effectifs ;
- 3 points sur les taux.

Deux règles sont structurelles, et vérifiées à l'égalité stricte : une racine par code (la plus haute), et l'inventaire
figé des balises, éléments et attributs, avec l'absence de champs de formulaire.
