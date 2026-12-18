# Indicateurs des services en ligne : la source unique

Source de la page `indicateurs-services-en-ligne.html`. **C'est le seul endroit où ces données s'éditent.** Tout le reste en est
produit par `scripts/sync_indicateurs.py` (et contrôlé par `--check` en CI) : ne jamais modifier à la main la page, le jeu
d'accessibilité publié, la description de la page dans `ressources.json`, `index.html` ou `publications.html`.

## Les fichiers

- `services.csv` : une ligne par service, **dans l'ordre d'affichage de la matrice**. UTF-8 sans BOM, fins de ligne LF,
  séparateur `;`, guillemets seulement quand une valeur contient `;` ou `"`.
  - `service` : nom affiché, et **clé de jointure** des notes. Un service a une seule ligne.
  - `operateur` : tel qu'il s'affiche sous le nom. Pour un public `usager agent`, la page ajoute « · usagers et agents » ; le jeu
    publié ne l'ajoute pas.
  - `public` : `usager`, `agent` ou `usager agent` (filtres de la matrice).
  - `methode_beta` : `1` pour un produit conçu selon la méthode beta.gouv.fr, sinon `0`.
  - les onze cases, une colonne par indicateur de la matrice (`S1` … `D3`, puis `serie` pour la série ouverte) : `g` publié
    régulièrement, `o` partiel, ponctuel, annuel ou publié en image, `r` devrait exister et n'a pas été trouvé simplement, `n` sans objet.
  - `accessibilite_statut` (`TC`, `PC`, `NC`, `ND`), `accessibilite_taux`, `perimetre`, `date`, `source` : le relevé d'accessibilité,
    selon les règles de `donnees/accessibilite/CORRECTIONS_accessibilite.md` (le téléservice, pas le portail ; le statut est celui
    que déclare l'opérateur). Une valeur vide s'écrit « – » dans le jeu publié.
  - `fraicheur` (`g` moins de 3 mois, `o` 3 à 12 mois, `r` plus ancien ou rien trouvé) et `fraicheur_libelle` : la donnée publique
    la plus récente.
  - `fraicheur_nom` : nom court dans la liste de fraîcheur, s'il diffère de `service` (vide sinon).
  - `fraicheur_rang` : place dans la liste de fraîcheur (1 à N, une fois chacun). L'ordre de cette liste n'est pas celui de la
    matrice : il est explicite, et la page le suit tel quel.
- `notes_cases.csv` : `service`, `indicateur` (code de colonne, ex. `S1`, `B2`, `serie` ; jamais un rang), `note` affichée au
  survol de la case.
- `grille.json` : la grille des dix-huit indicateurs (`grille`, avec les titres de groupe) et les onze colonnes de la matrice
  (`colonnes`).

## Après une modification

```
python3 scripts/sync_indicateurs.py     # page, jeu publié, ressources.json, titre et totaux de CORRECTIONS_accessibilite.md
python3 scripts/sync_accueil.py         # accueil et « Toutes les publications », si le nombre de services a changé
python3 scripts/test_indicateurs.py     # I1 à I6
```

Les chiffres du texte de la page (nombre de services, de cases, de verts et de rouges, fraîcheur, statuts d'accessibilité,
parts de cases vertes) sont calculés depuis la source et écrits entre `<!--i:clé-->` et `<!--/i-->` ; les écrire ailleurs à la main
fait échouer `--check` (I4). Les textes éditoriaux de la page (notes, sources, mention d'état) restent écrits à la main.
