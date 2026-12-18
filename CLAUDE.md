# FORM 2026 — dépôt du site publié

Ce dépôt fait foi pour tout ce qui est publié.

**Avant tout travail dans ce dépôt, lire le contrat de PR** : `.claude/skills/maj-demarches-form2026/SKILL.md`, section
« Contrat de PR ». Il vaut pour toute PR, mise à jour des données ou non. Ses règles ne sont pas recopiées ici : elles n'ont
qu'un domicile.

Les règles communes au chantier (rôles des deux répertoires, fiabilité, registre des chiffres, index des consignes) sont
dans le `CLAUDE.md` du répertoire de travail `cartographie`, hors de ce dépôt.

## Propre à ce dépôt (détail dans README.md)

- Ce qui produit une page publiée vit dans le dépôt (exceptions écrites dans la méthode).
- Le cadre d'entrée des pages chiffrées est produit par `scripts/sync_cadre.py`, jamais à la main.
- Chaque page porte le `meta robots noindex` (`scripts/test_noindex.py`).
- Aucune donnée de contact : `scripts/retirer_contacts.py --check`.
- Liens : `python3 scripts/verifier_liens.py`.
