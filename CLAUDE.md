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
- Contrôles propres au dépôt : `scripts/test_noindex.py`, `scripts/retirer_contacts.py --check`, `python3 scripts/verifier_liens.py`.

## Charte graphique : à appliquer d'office

S'applique à toute création ou évolution visible, sans que Philippe ait à le rappeler.

- **Source de la charte** : `charte/charte-form2026.css`, dans le dépôt. `commun.css` en recopie le `:root` (CH1a) et la copie
  `#tdb` d'`explorer.html` est écrite par `scripts/sync_charte.py`, jamais à la main. Le fichier de
  `~/Documents/cartographie/assistant/charte/` n'est plus la référence.
- **Pages, maquettes et outils** : règle 10 du contrat de PR ; valeurs dans `commun.css`. Ne jamais prendre pour modèle
  graphique une page inscrite dans `scripts/charte_inventaire.json` : elle est hors charte. Partir de `commun.css` ou d'une
  page de `STRICTES` (`scripts/test_charte_pages.py`).
- **Visuels, carrousels et vidéos LinkedIn** (variante propre, jamais employée pour une page du site) : 1080 × 1350 px, police
  Inter, fond blanc, texte `#1e2022`, secondaire `#555A60`, filets `#E5E5E5`, vert `#0B5D52` comme seule couleur forte ; barre
  du haut en capitales grises, accroche verte au-dessus du titre, pied de page séparé par un filet, texte de 24 px au moins.
- Tout écart voulu à la charte se signale à Philippe avant d'être publié.
