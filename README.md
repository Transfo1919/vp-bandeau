# Bandeau d'alerte pour VideoPsalm

Un bandeau qui défile en bas (ou en haut) de l'écran de projection, par-dessus VideoPsalm, pour une alerte pendant le culte : parents attendus à l'accueil des enfants, véhicule à déplacer, téléphones en silencieux.

VideoPsalm a son propre onglet Message, mais il ne fait pas de texte défilant. Ce programme est séparé : il ne touche ni à VideoPsalm ni à ses fichiers.

## Lancer

Double-cliquer sur `Bandeau d'alerte.bat` (Python 3 doit être installé, aucune autre dépendance).

## Utiliser

1. Écrire le message, ou en choisir un dans **Modèles** puis compléter les ………
2. Choisir la couleur : Alerte (rouge), Information (jaune), Annonce (bleu), Discret (noir).
3. Choisir le nombre de passages (3 par défaut). Le bandeau disparaît tout seul après le dernier passage.
4. **Afficher** (ou `Ctrl+Entrée`). **Retirer** (ou `Échap`) l'enlève tout de suite.

**Garder comme modèle** ajoute le message à la liste. Les modèles et les réglages sont gardés dans `%APPDATA%\vp-bandeau\reglages.json`.

## Comment il se comporte

- Il s'affiche sur l'écran de projection (le premier écran qui n'est pas l'écran principal du PC). On peut en choisir un autre dans la liste **Écran**.
- Le bandeau ne prend jamais le clavier ni la souris : les raccourcis de VideoPsalm continuent de marcher pendant qu'il défile.
- Avec le splitter, l'assemblée et les chantres voient le bandeau.
- Le live le voit seulement si VDO.Ninja partage l'écran entier de projection. S'il partage uniquement la fenêtre de VideoPsalm, le bandeau n'apparaît pas sur le live.
