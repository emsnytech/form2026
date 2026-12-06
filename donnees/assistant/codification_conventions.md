# Conventions de codification du public des démarches nouvelles

*Consigne du 6 décembre 2026, phase 1, PR 2. Versionné, relu par l'éditeur. S'applique au champ `categorie` des démarches
en attente d'enrichissement écrites dans `codification_nouvelles.json` (`source: "claude_code"`, puis `"editeur"` pour les
corrections). Ne s'applique jamais à une démarche enrichie : sa catégorie reste celle du catalogue.*

## Ce que l'on code

Le **public** d'une démarche : à **qui** elle est destinée, qui la remplit, jamais l'administration qui la publie. Une seule
valeur parmi `particulier`, `entreprise`, `association`, `collectivite`, `agent_public`, `mixte`, `indetermine`, et
`personne_morale` (public professionnel non précisé, § 5 ; valeur ajoutée par la consigne du 6 décembre 2026).

Base : `classification/prompt_template.txt`, la consigne d'origine qui a codé les démarches enrichies, reprise telle quelle
pour les définitions des catégories et ses deux pièges (un mot « régional », « communal » qui qualifie le niveau d'une
distinction individuelle ; « … de l'État » dans un intitulé de fonction d'un professionnel sous vacation). Les conventions
ci-dessous la précisent sur les points où le diagnostic du 6 décembre a montré des écarts.

## Ce que l'on lit

Ce que les démarches en attente ont de fiable, et rien d'autre : le **titre**, l'**organisme** qui publie, son **type**
(`type_organisme`, code brut), `a_siret` et `a_rna` (le formulaire a un champ SIRET ou RNA, règle de `classification/`
corrigée le 6 décembre 2026) et `forIndividual` (case cochée par l'administration : démarche pour les particuliers).

- `a_siret` = 1 est un indice de personne morale ou de professionnel, pas une preuve : un particulier peut avoir à donner le
  SIRET de son employeur, d'une école ou d'un prestataire.
- `a_rna` = 1 est un fort indice d'association.
- `forIndividual` est souvent laissé à sa valeur par défaut : indice faible, jamais décisif contre le titre.
- L'organisme ne dit pas le public (une préfecture publie pour des particuliers, des entreprises et ses propres agents), sauf
  pour l'action sociale interministérielle et les services RH, qui signalent des agents (voir plus bas).

## 1. Action sociale et avantages des agents → `particulier`

L'agent s'y adresse **comme usager**, pour lui ou sa famille : la démarche reste dans le répertoire. Décision de l'éditeur
du 6 décembre 2026.

- SRIAS, CLAS, DDAS, sections régionales et départementales d'action sociale, comités des œuvres sociales (COS), associations
  d'action sociale ministérielles ;
- chèques sport, chèques culture, chèques vacances, tickets ou cartes de cinéma, billetterie, spectacles, parcs de loisirs,
  arbre de Noël, colonies, centres de loisirs, aides aux activités sportives ou culturelles des enfants d'agents,
  cartes cadeaux ;
- **élections** d'un COS ou d'une instance d'action sociale (l'agent y vote comme adhérent) ;
- **incorporation** d'élèves dans une école (école nationale de police, gardiens de la paix, élèves sous-officiers), cérémonies
  de sortie, inscription des familles à une cérémonie : l'élève ou sa famille s'y inscrit à titre individuel ;
- **élèves en formation** dans une école de la fonction publique : accusés de réception, prise en charge financière, dossier
  individuel de renseignements d'un élève (relecture de l'éditeur du 6 décembre 2026 : 158028 à 158037 « Dépôt des accusés
  réception » de l'Académie de police, 157692 et 157636 « Prise en charge financière des élèves gardiens de la paix »,
  124208 « Dossier individuel de renseignements de Technicien supérieur » de l'INFOMA).

Exemples du diagnostic, tous `particulier` :
- 154000 « SRIAS IDF - Chèques sport 2026 » ;
- 129530 « Carte de 10 tickets de cinéma - Ellipse / Laetitia à Ajaccio » (SGAC) ;
- 124835 « Préfecture des Hauts-de-Seine - CLAS 92 - Action sport / culture - adultes 2025 » ;
- 115303 « COS du SDIS 35 - Élections 2025 » ;
- 133797 « Pré-inscription à l'aide aux activités sportives des enfants avec le Toulouse Université Club » (SRIAS Occitanie) ;
- 123460 « DDAS 64 - E-cadocarte - enfants de 13 à 17 ans » ;
- 125665 « ENP de Draveil - Incorporation des élèves gardiens de la paix de la 280e promotion » ;
- 112579 « Cérémonie de sortie - compagnie d'EGAV - Stage 43/24 ».

Le stock enrichi code encore une partie de ces démarches `agent_public` (par exemple 132664 et 129000, CLAS 75 de la
Préfecture de police) : il n'est pas recodé (jamais d'écrasement) ; la convention ne vaut que pour les démarches nouvelles.

## 2. `agent_public` seulement pour le fonctionnement interne

La démarche sert à **gérer l'agent dans son emploi**, ou au fonctionnement interne d'un service. Chaque démarche codée
`agent_public` **sort du répertoire** (`build_index.py`) : la liste complète est relue par l'éditeur.

- **carrière et examens internes** : examen professionnel, concours interne, avancement, mobilité, mouvement de personnels,
  choix de postes des internes, entretien professionnel, cumul d'activités, autorisation d'absence ;
- **rémunération et indemnités statutaires** : supplément familial de traitement (SFT), forfait mobilités durables (FMD),
  heures supplémentaires (HSE), indemnités de jury, frais de déplacement, transport de bagages ou déménagement des militaires ;
- **gestion RH et paie** : dossier administratif ou financier d'un contractuel, arrêt de travail, congé maladie, déclaration de
  grossesse, déclaration d'intention de grève, formation interne, volontariat des agents ;
- **fonctionnement interne** : accusés de réception internes, expression de besoins d'achat d'un service, réservation de
  locaux ou de chambres réservés au personnel, accès d'un agent à un outil de l'administration (Tchap, une application
  métier), enquêtes internes.

Exemples (diagnostic et stock enrichi) :
- supplément familial de traitement, forfait mobilités durables (diagnostic, top 50 des démarches en attente) ;
- arrêt de travail de l'AP-HP ; examen professionnel des cadres greffiers (diagnostic) ;
- 65370 « TS - Mouvement de personnels entrants » (ARS) ; 48855 « Demande d'HSE-RCD » (rectorat de Nantes) ;
- 142821 « Entretien professionnel AESH » ; 44371 « Demande d'autorisation de cumul d'emploi » ;
- 114176 « Gestion administrative d'un contractuel » ; 69951 « Déclaration d'intention de grève » ;
- 57749 « Demander accès à Tchap pour votre administration » ; 59957 « Pôle achats - formulaire d'expression des besoins ».

**Ne sont pas `agent_public`** :
- un professionnel externe qui travaille pour l'administration sous contrat, vacation, marché ou convention (expert,
  architecte-conseil, praticien candidat à une autorisation d'exercice) → `entreprise` (prompt d'origine) ;
- une candidature à un **concours externe** ou à un emploi public ouvert à tous → `particulier` ;
- un **avis de vacance** (relecture de l'éditeur du 6 décembre 2026) : « I » après le numéro d'avis (« 2024-49 I ») ou
  « interne » dans le titre → `agent_public` (poste ouvert aux agents en poste) ; « E » (« 2024-70 E ») → `particulier`
  (recrutement externe, ouvert à tous) ; sans marqueur → `indetermine` ;
- un **établissement** de santé ou médico-social (hôpital, EHPAD, ESMS) qui répond à l'agence régionale de santé en tant que
  structure : son gestionnaire peut être public, associatif ou commercial, et le titre ne le dit pas → `personne_morale` si
  le formulaire a un champ SIRET (`a_siret = 1` : le § 5 l'emporte, relecture de l'éditeur du 6 décembre 2026), sinon
  `indetermine` (le stock enrichi code ainsi 116982 et 127176, « crédits non reconductibles ESMS », « fermetures de capacités
  en ESMS ») ; `entreprise` ou `association` seulement si le titre nomme le gestionnaire ;
- une **école ou un rectorat** qui inscrit des élèves ou des équipes à un projet → selon le demandeur réel (l'établissement :
  `collectivite` ; un consortium mêlant établissements et collectivités : voir § 3).

## 3. `mixte` seulement si le titre nomme plusieurs publics

`mixte` quand le **titre** (ou l'organisme, s'il le dit) **nomme explicitement** plusieurs publics : « associations et
collectivités », « particuliers et professionnels », « entreprises, associations, collectivités ». Sinon, la catégorie
simple la plus probable :

- un appel à projets sans public nommé → le public habituel de ce type d'appel : `association` pour l'égalité
  femmes-hommes, la politique de la ville, l'action culturelle, la lutte contre l'isolement ; `entreprise` pour l'économie,
  l'innovation, l'agriculture ; `collectivite` pour les dotations (DETR, DSIL, DSID, fonds vert) ;
- une aide aux exploitations agricoles → `entreprise`, même si l'exploitant est une personne physique ;
- une déclaration sanitaire ou phytosanitaire d'un foyer de nuisible → `entreprise` (les déclarants sont des professionnels),
  sauf si le titre vise les particuliers.

Exemples du diagnostic : 110442 « Aide exceptionnelle en faveur des exploitations agricoles de Mayotte » → `entreprise` ;
108819 « Action culturelle et langue française » → `association` ; 112170 « Égalité entre les femmes et les hommes -
Hauts-de-France - appel à projets » → `association` ; 133709 « Nématode du pin - gestion du foyer de Seignosse -
déclaration » → `entreprise`.

## 4. Doute → `indetermine`, jamais un tirage

`indetermine` quand le titre ne permet pas de savoir qui dépose : titre trop vague (« Formulaire », « Bilan 2025 »,
« Inscription »), démarche de test, sigle inconnu sans organisme parlant, public partagé à parts égales sans public nommé.

**Effet vérifié** : `build_index.py` n'écarte que `agent_public` ; le moteur (`moteur.js`, `PUBLIC_DN`) accepte
`indetermine` pour **tous** les publics (particulier, entreprise, association, collectivité). Un doute **garde donc la
démarche dans le répertoire** et la laisse trouvable par chaque public. Coder `agent_public` en cas de doute est interdit :
c'est la seule catégorie qui fait sortir une démarche.

## 5. SIRET et RNA

*Paragraphe remplacé par la consigne du 6 décembre 2026 (« règles d'abord, jugement ensuite ») ; aucun autre paragraphe ne
change.*

La règle de `classification/regle_siret_rna.md` est reprise telle quelle : `a_siret` et `a_rna` sont lus dans le formulaire
(champ de type SIRET ou RNA, blocs répétables compris), jamais le SIRET de l'organisme qui publie.

- `a_siret = 1` sans autre indice → **`personne_morale`**, y compris pour un établissement de santé ou médico-social (§ 2)
  et hors démarche de test (§ 4) (public professionnel non précisé : la valeur que `build_index.py`
  et le moteur utilisent déjà ; elle passe les filtres entreprise, association et collectivité, ne donne ni la ligne
  FranceConnect ni la visibilité pour les particuliers), et non `entreprise`.
- `a_rna = 1` → **`association`**.
- Un **titre clair l'emporte toujours** : il peut préciser `entreprise`, `association` ou `collectivite` ; il peut aussi dire
  `particulier` (une personne physique avec un SIRET, ou le SIRET d'un employeur à renseigner) : cas rare, signalé à la
  relecture (toute démarche à `a_siret = 1` jugée `particulier` est listée en entier).

## 6. Procédure

1. **Lots de 100**, par nombre de dossiers décroissant, avec ces conventions et `prompt_template.txt` ; une ligne par
   démarche : identifiant, catégorie, motif en une ligne. Versé dans `codification_nouvelles.json` en `source:
   "claude_code"` ; jamais par-dessus un champ `editeur`.
2. **Reproduction** : les 200 démarches de l'échantillon du diagnostic (graine 20261206) sont rejugées à l'aveugle avec ces
   conventions ; le score est donné tel quel. Les conventions ne sont jamais réglées sur ces 200.
3. **Relecture de l'éditeur** : la liste complète des `agent_public` (elles sortent du répertoire), les passages de
   `particulier` à autre chose parmi les 50 plus lourdes, un échantillon stratifié de 30 (graine notée) et les 20 plus
   lourdes. Ses corrections sont écrites en `source: "editeur"` et ne sont jamais rejugées.
4. **Cadence** : chaque mois, après le catalogue, pour les seules démarches du périmètre sans `categorie` ; `maj.py` alerte,
   il ne lance pas le jugement.
