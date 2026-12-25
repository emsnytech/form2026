# FORM 2026

Tout ce que l'on sait déjà des démarches administratives françaises (démarche.numérique.gouv.fr + fiches service-public.fr DILA) : classement par public cible, par événement de vie, et rapprochement des données/pièces justificatives demandées avec les API et référentiels publics déjà existants.

Adaptation 2026 de FORM, application FileMaker développée en 2016-2017 dans le cadre du programme *Dites-le-nous une fois* pour valoriser les travaux effectués à l'époque sur le recensement des formulaires et des données.

Toutes les données utilisées sont publiques (démarche.numérique.gouv.fr, service-public.fr, api.gouv.fr, data.gouv.fr).
Elles sont accessible sur data.gouv.fr

Plusieurs référentiels ont été créées, comme la classification des moments de vie des associations.

Cet exercice vit ! et des erreurs peuvent être exister !

Par ailleurs, ce n'est pas exhaustif! il n'y a que ce qui est en open data ou accessible sur internet. 
En particulier, la masse de procédures encore en PDF ou en papier n'est pas encore intégré.

Site généré statiquement — publié via GitHub Pages.

## Licences

- **Code** (HTML, CSS, JS, scripts) : [EUPL 1.2](LICENSE), Licence publique de l'Union européenne, texte officiel en français de la Commission européenne.
- **Données dérivées** (gains, délais, base juridique, hypothèses, classements produits par FORM 2026) : Licence Ouverte 2.0 (Etalab), comme déjà annoncé.
- **Données sources** : elles gardent la licence de leur producteur (DINUM pour Démarche Numérique, DILA pour service-public.fr et l'Annuaire, ANCT pour France services, IGN).

## Où faire sa démarche ?

**Où faire sa démarche ?** — Le répertoire des démarches administratives en ligne et des guichets où les faire. Pages : `trouver-sa-demarche.html` (adresse inchangée) et `trouver-sa-demarche-comment.html` (« Comment ça marche »). Nom affiché dans l'en-tête et l'onglet : « DÉMAT'IA », avec « Où faire sa démarche ? » en sous-titre. Le nom, le titre, le sous-titre et le nom court des pages sont une seule constante du gabarit (bloc JSON `nom-repertoire`, voir `scripts/assistant/assembler_page.py`) ; ce paragraphe est le seul endroit du README qui les nomme. Méthode et données : `donnees/assistant/LISEZMOI_assistant.md`.

## Contrôle des liens

`python3 scripts/verifier_liens.py` teste tous les liens internes et externes du site. Le workflow `.github/workflows/verifier-liens.yml` lance les liens des pages à chaque PR, et tous les liens, données embarquées comprises, chaque semaine. Le rapport est disponible dans les artefacts du workflow.

## Règle : ce qui produit une page publiée vit dans le dépôt

Une seule exception, écrite dans la méthode : les scripts qui lisent une source interne (voir `donnees/fiches-ministeres/methode/REJOUER.md`). Les fiches ministères se rejouent depuis ce dépôt avec `donnees/fiches-ministeres/methode/rejouer.sh`. Le compteur se met à jour par le workflow `maj-compteur.yml`, qui propose le résultat et ouvre une issue en cas d'échec ; sa page affiche le mois couvert et signale un retard. `scripts/update_demarches_catalog.py` lit encore un catalogue de travail hors dépôt ; il ne fait aucun commit, et son résultat passe par une PR. Les scripts de `scripts/assistant/` lisent l'export complet du descriptif et les fiches DILA, deux sources ouvertes trop volumineuses pour le dépôt ; leur méthode et leur ordre de lancement sont dans `donnees/assistant/LISEZMOI_assistant.md`.

## Cadre d'entrée

Toute page qui publie des chiffres tirés du descriptif ouvert des démarches porte en tête un cadre : ce qu'elle décrit (le corpus publié, pas l'activité complète) et le rattachement qu'elle retient. Il est produit par `scripts/sync_cadre.py`, jamais écrit à la main, et contrôlé à chaque PR. Une nouvelle page de ce type s'ajoute à la liste `PAGES` du script ; les fiches ministères le produisent par leurs gabarits.

## Non-référencement

À la demande d'un ministère (décembre 2026), chaque page HTML du site porte `<meta name="robots" content="noindex, nofollow, noarchive">` dans son `<head>` : les moteurs de recherche qui la lisent ne la mettent pas dans leurs résultats, ne suivent pas ses liens et n'en gardent pas de copie en cache. Cela ne rend rien privé : les fichiers de données (JSON, CSV) restent accessibles par leur adresse, et le dépôt GitHub reste public. Il n'y a volontairement pas de `robots.txt` avec `Disallow` : un robot qui ne lit pas la page ne voit pas le `noindex`, et un site GitHub Pages « projet » ne sert pas son `robots.txt` à la racine du domaine. Contrôle : `scripts/test_noindex.py` (CI) ; `assembler_page.py --check` le vérifie aussi pour « Où faire sa démarche ? ». Exception, sur décision de l'éditeur (21 décembre 2026) : `dematia/index.html`, publication destinée à être partagée et trouvée ; les exceptions sont nommées, avec leur raison, dans `EXCEPTIONS` de `test_noindex.py`, et la règle vaut pour toute autre page, nouvelle ou non.

## Données de contact

**Ce site analyse ce que les démarches demandent. Il n'est pas un annuaire de contacts.** Ce principe vaut pour les adresses électroniques, les numéros de téléphone et toute autre donnée de contact qui apparaîtrait dans un corpus régénéré, sans tri entre contacts de service et contacts personnels.

`scripts/retirer_contacts.py --check` le contrôle sur tous les fichiers suivis, à chaque PR. Tout générateur de données publiées appelle `masquer_donnees()`. Seuls le domaine réservé `exemple.invalid` et la tranche fictive 01 99 00 sont admis, pour les jeux de test des scripts. Un document binaire ajouté au dépôt n'est pas lu par ce contrôle : à vérifier à la main.

Exception (décision du 29 novembre 2026) : les adresses électroniques et numéros de téléphone publiés en données ouvertes comme points de contact de services sont affichables, avec leur source : Annuaire de l'administration (DILA), liste France services (ANCT), structures de la Justice (ministère de la Justice), présence numérique des territoires (ANCT), contact DPO d'une démarche s'il est publié, contact du service affiché sur la page publique de chaque démarche de Démarche Numérique (licence Etalab 2.0), rubrique « Où s'adresser » des fiches service-public (DILA), lieux de médiation numérique (Cartographie nationale). Ils apparaissent dans « Où aller » et « Contacts utiles » de `trouver-sa-demarche.html` : l'Annuaire y est interrogé en direct, rien n'est stocké ; la liste France services, les lieux de justice et les contacts publiés des démarches sont copiés dans `donnees/assistant/france_services.json`, `donnees/assistant/justice.json`, `donnees/assistant/contacts_sp.json`, `donnees/assistant/contacts_dn/` et `donnees/assistant/mediation_numerique.json`, seuls fichiers exclus du contrôle (liste `EXCEPTIONS` de `scripts/retirer_contacts.py`). Les fiches ministères ne changent pas : aucun contact.

## Historique git

Le 5 novembre 2026, un titre de démarche touchant des mineurs a été retiré de `justice_hors_opendata.json`. L'historique n'a pas été purgé : ce titre n'identifie personne, la page de la démarche est publique, et une réécriture casserait les liens de commits sans retirer l'information du monde.

Le même jour, les adresses électroniques ont été retirées des fichiers publiés. Elles restent dans l'historique, et il n'a pas été purgé non plus, alors même qu'une adresse peut identifier une personne : ces textes restent publics à leur source, sur la plateforme et dans son open data. Une purge ne protégerait personne tant qu'ils y figurent, et coûterait une réécriture de branches, un force-push et une demande de purge des caches. L'action utile est de signaler à la plateforme les adresses qui paraissent personnelles. Les téléphones suivent la même décision.

## Sources de `explorer.html`

Un fichier par CERFA : `donnees/assistant/cerfa/<code>.json` (consigne C2, 23 décembre 2026 ; voir `donnees/assistant/cerfa/LISEZMOI.md`). Les 68 analyses du bloc `data-cerfa` y sont migrées ; `scripts/assistant/cerfa_fichiers.py --check` vérifie en CI que le bloc réengendré depuis les fichiers est identique à l'octet à celui de la page. Depuis le 23 décembre 2026, `scripts/classement_cerfa.py` produit le bloc depuis ces fichiers : il lit les décisions de classement (rubrique `classement` de chaque fichier), calcule volumes et gains, et réécrit la page, les lignes des fichiers analysés, `classement_cerfa_detail.csv` et l'export `classement_cerfa_statuts.json` (bloc `statuts`).

`explorer.html` est maintenu directement : ne pas le régénérer depuis un ancien gabarit. Les données du classement CERFA viennent de `donnees/gains/` et de `scripts/classement_cerfa.py`. À chaque modification, `classement_cerfa.py --check` échoue si la page s'en écarte ou si un texte de méthode a disparu.

Charte : une source, `charte/charte-form2026.css` (palette et échelles décidées le 13 décembre 2026, dans le dépôt depuis le 23 décembre 2026). `commun.css` en porte le `:root` à l'identique (contrôle CH1a de `scripts/assistant/test_charte.py`, en CI) ; `explorer.html` lie `commun.css` depuis le lot 6 de la charte (23 décembre 2026) : la copie limitée à `#tdb` et `scripts/sync_charte.py` ont été retirées (TB5 de `test_tableau_de_bord.py` vérifie qu'aucune copie ne revient). Changer une valeur : la changer dans `charte/charte-form2026.css`, la reporter dans `commun.css`, puis réassembler la version avec assistant (`assembler_page.py --depuis …`).

Charte sur toutes les pages HTML : `scripts/test_charte_pages.py` (décision du 22 décembre 2026) ; « page » = tout fichier `.html` suivi par git, avec ou sans `<!doctype>` ni `<html>`, depuis le 23 décembre 2026 : `explorer.html` et les deux gabarits des fiches ministères y échappaient. Pages strictes (charte du 13 décembre : jetons --paper, --surface, --ink, --accent de `commun.css`, famille Arial, aucune police chargée), ajouts déclarés page par page dans `EXCEPTIONS_PAGES` (raison et date) ; pages hors charte constatées dans `scripts/charte_inventaire.json`, avec leur écart mesuré et leur atteignabilité depuis `index.html` (`--mesure`). Le contrôle échoue si une page s'aggrave, si une entrée devient périmée ou si une page nouvelle n'est ni conforme ni inscrite.

Ligne « Extrait casier judiciaire » de l'onglet des pièces justificatives (bloc `data-pj`) : règle propre `scripts/pj_casier.py` (décision du 22 décembre 2026), lue par le script de rapprochement du répertoire de travail ; la ligne recalculée est reportée par `python3 scripts/pj_casier.py --maj-explorateur <pj_champs_match.jsonl>`, les autres lignes ne changent pas. Tests : `scripts/test_pj_casier.py`.
