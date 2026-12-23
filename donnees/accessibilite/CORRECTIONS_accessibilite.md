# Accessibilité des 45 services : relevé et corrections

Colonne « Accessibilité déclarée » de la page [Indicateurs d'activité des services publics en ligne](../../indicateurs-services-en-ligne.html).

- **Relevé** : [`accessibilite_services_form2026.csv`](accessibilite_services_form2026.csv) (séparateur point-virgule). Une ligne par service : statut (TC conforme, PC partiellement conforme, NC non conforme, ND non trouvé), taux, périmètre et commentaire, date de la déclaration, source.
- **Version** : recontrôlée le 15 novembre 2026 ; Mon Compte Formation mis à jour et cinq services de la Caisse des Dépôts ajoutés le 18 décembre 2026 (source : `donnees/indicateurs/services.csv`, dont ce relevé est produit par `scripts/sync_indicateurs.py`). Chaque déclaration a été relue sur la page d'accessibilité du service, dans un navigateur sans interface pour les pages dynamiques.
- **Totaux de cette version** : 5 conformes, 24 partiellement conformes, 8 non conformes (dont 4 faute d'audit), 8 non trouvés, soit 37 services sur 45 avec un niveau établi.

## Règles de lecture

1. **Le téléservice, pas le portail.** Quand un service a plusieurs déclarations, la ligne reprend celle du téléservice où se fait la démarche ; celle du portail d'information est citée en commentaire comme périmètre distinct.
2. **Le statut est celui que déclare l'opérateur.** Un site qui se déclare « non conforme » faute d'audit est classé non conforme, avec la mention « non audité ».
3. **« Non trouvé » n'est pas « non conforme ».** Il signale l'absence de déclaration trouvée simplement, ou des constats contradictoires.
4. **Le taux affiché est celui de la déclaration** : taux global des critères respectés ; à défaut, taux moyen par page, signalé comme tel dans le commentaire.

## Corrections

### 15 novembre 2026 : relevé initial (21 services établis sur 40)

Correction intégrée avant publication : le Compte Asso passe de NC à ND (constats contradictoires : « non conforme » à l'observatoire DINUM T3 2025 ; pied de page du téléservice « totalement conforme » sans lien actif vers la déclaration, constat du 15 novembre 2026 ; déclaration du site d'information associations.gouv.fr à 79,66 % du 25 août 2025, qui ne couvre pas le téléservice).

### 15 novembre 2026 : contrôle des 40 déclarations (PR 48)

| Service | Avant | Après | Déclaration relue |
|---|---|---|---|
| Guichet unique (INPI) | conforme 100 % | partiel 85,45 % | procedures.inpi.fr, où se font les déclarations (Boscop, 1er août 2025) ; le 100 % de décembre 2021 ne couvre que le site d'accueil formalites.entreprises.gouv.fr |
| Légifrance | non trouvé | partiel 83,93 % | Temesis, RGAA 4.1.2 : 63,33 % à l'audit, revu après corrections (mars 2026) |
| Compte ameli | non trouvé | non conforme 46,51 % | assure.ameli.fr, Capgemini, RGAA 4 (mise à jour juin 2025) |
| Mon espace santé | non trouvé | partiel 86 % | Assurance maladie, RGAA 4.1.2 (janvier 2026) |
| Aide juridictionnelle | non conforme | partiel 97 % | téléservice, audit ciblé, taux estimé (février 2026) ; l'observatoire T3 2025 le classait non conforme |
| RDV Service Public | non trouvé | partiel 94 % | audit interne, RGAA 4.1.2 (mai 2025) |
| JeVeuxAider.gouv.fr | non trouvé | conforme 100 % | Ethic First, RGAA 4.1.2 (décembre 2025) |
| FARITAS | non trouvé | partiel 92 % | évaluation externe (avril 2025) |
| Mentor | non trouvé | partiel 74,36 % | Ethic First, 23 pages, RGAA 4.1.2 (mars 2026) |
| Nos Gestes Climat | partiel 50 % | partiel 72,86 % | Access42, RGAA 4.1 (juillet 2025) |
| La bonne alternance | partiel, taux non lisible | partiel 81,97 % | Audit-Web : 58,33 %, puis 81,97 % après corrections (octobre 2026) |
| L'Annuaire des Entreprises | non trouvé | non conforme, non audité | « le site n'a pas encore été audité » (mars 2021) |
| La Bonne Boîte | non trouvé | non conforme, non audité | « le site n'a encore pas été audité » (novembre 2024) |
| Santé Psy Étudiant | non trouvé | non conforme, non audité | « le site n'a encore pas été audité » (février 2026) |
| Visio | non trouvé | non conforme, non audité | « le site n'a pas encore été audité » (décembre 2024) |
| Mes Aides Réno | non trouvé | non trouvé | commentaire précisé : pied de page « partiellement conforme », mais site déclaré non audité |

### 15 novembre 2026 : téléservices et non portails (PR 49)

| Service | Avant | Après | Déclaration relue |
|---|---|---|---|
| ANEF (étrangers en France) | partiel 98,4 % | non conforme 32 % | téléservice administration-etrangers-en-france.interieur.gouv.fr, de la connexion à la demande de titre de séjour ; DINUM (DesignGouv), RGAA 4 ; 32 % est le taux moyen ; mise à jour du 6 mai 2024. Le 98,4 % est celui du portail d'information (Ideance, mars 2026) |
| impots.gouv.fr | partiel 89,8 % | non conforme 46,37 % | téléservice « Déclaration des revenus en ligne » ; audit interne DTNum, RGAA 4.1 ; 46,37 % de taux moyen, 26 % des critères (juin 2026). Le 89,8 % est celui du portail usager |
| caf.fr | partiel 91,8 % | partiel 73 % | téléservice « Espace Mon Compte » ; Avencod, RGAA 4 (décembre 2021, reconduit en décembre 2024). Le 91,8 % est celui de la partie éditoriale |
| FranceConnect | conforme 100 % | conforme 100 % | commentaire précisé : la déclaration porte sur le site d'information ; le parcours de connexion est annoncé conforme, sans déclaration propre trouvée |

### 15 novembre 2026 : précision du taux de Mon Compte Formation

| Service | Avant | Après | Déclaration relue |
|---|---|---|---|
| Mon Compte Formation | partiel 91,9 % | partiel 91,94 % | plateforme, audit Access42 mis à jour par la Caisse des Dépôts, RGAA 4.1.2 ; « Consulter mes droits » 100 %, « Achat de formation » 91,84 % |

### Vérifiés sans changement le 15 novembre 2026

service-public.gouv.fr, data.gouv.fr, Assurance retraite (espace personnel), France Travail, Parcoursup (dossier candidat), ANTS (par démarche, observatoire), État civil des Français nés à l'étranger, Permis de construire (AD'AU), Démarche Numérique, Acceslibre, Le Compte Asso. Chorus Pro et PLACE gardent leur source du relevé initial. Tchap, Docs, Grist, Resana, seLEXpert et DORA restent « non trouvé ».

### 18 décembre 2026 : Mon Compte Formation, statut inchangé, commentaire complété

Statut et taux inchangés : partiellement conforme, 91,94 %, celui de « Mon compte formation (Grand Public) – Espace connecté », le téléservice (règle 1). Le commentaire reprend le bilan semestriel de la Caisse des Dépôts (chiffres clés de l'accessibilité numérique, 2e semestre 2026, et liste des services ouverts aux utilisateurs externes) : +1,54 pt par rapport au taux initial ; sept autres périmètres audités, de 26,09 % (espace connecté des organismes de formation, sous le seuil de 50 %) à 90,7 % (portail éditorial des organismes de formation) ; application mobile : déclaration « à venir », non conforme. Date : 2e semestre 2026 (juin 2026 auparavant).

### 18 décembre 2026 : cinq services de la Caisse des Dépôts ajoutés

Source : Caisse des Dépôts, chiffres clés de l'accessibilité numérique de l'Établissement public, 2e semestre 2026, et liste des services ouverts aux utilisateurs externes.

| Service | Statut | Périmètre |
|---|---|---|
| Ciclade | non conforme 45,61 % | espace privé, où se fait la demande de restitution ; le site public ciclade.caissedesdepots.fr est partiellement conforme à 93,22 % |
| Ma Retraite Publique | partiel 74,63 % | espace personnel maretraitepublique.caissedesdepots.fr ; « Finaliser ma demande de retraite complémentaire Ircantec » 93,62 %, « Mes aides sociales » 78,85 % ; dix autres services de l'espace sans déclaration conforme, donc non conformes |
| PEP's (employeurs publics) | partiel 74,24 % | plateforme ; services audités de 54,55 % (simulation de retraite CNRACL) à 100 % (aides et conventions FIPHFP) ; 28 services (carrière, contrats, cotisations, déclarations…) sans déclaration conforme, donc non conformes |
| SOLTéA | partiel 91,07 % | espace connecté des employeurs ; portail d'information 89,09 % |
| Mon Parcours Handicap | conforme 100 % | site et espace personnel |

### 23 décembre 2026 : ANTS, France Titres, relevé de l'observatoire d'octobre 2026

| Service | Avant | Après | Relevé |
|---|---|---|---|
| ANTS, France Titres | partiel, 40 à 100 % (observatoire T3 2025, 16 démarches, dont 7 non conformes) | partiel, 39,7 à 73,2 % (statut inchangé) | observatoire DINUM, édition d'octobre 2026 : 12 démarches sur ants.gouv.fr, 6 partiellement conformes, 6 non conformes, dont une sans taux ; le rapport d'activité 2025 de France Titres annonce SIV 40 %, permis 66 %, portail 79 %, pré-demande passeport/CNI 100 % |

## Signaler une erreur

Une déclaration plus récente, ou un périmètre mal attribué : ouvrir une [issue](https://github.com/emsnytech/form2026/issues) en citant le service et l'adresse de la déclaration. La correction est datée ici.
