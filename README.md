# Bandeau d'alerte pour VideoPsalm

Un bandeau qui défile en bas (ou en haut) de l'écran de projection, par-dessus VideoPsalm, pour une alerte pendant le culte : parents attendus à l'accueil des enfants, véhicule à déplacer, téléphones en silencieux.

![Le bandeau rouge défile en bas de la projection : « Les parents de l'enfant Léa sont attendus à l'accueil des enfants. »](docs/defilement_parents.gif)

Le bandeau passe par-dessus le chant projeté, sans l'arrêter. Il peut aussi défiler en haut, en grand :

![Le bandeau bleu défile en haut de la projection : « Merci de mettre vos téléphones en silencieux. »](docs/defilement_telephones.gif)

VideoPsalm a son propre onglet Message, mais il ne fait pas de texte défilant. Ce programme est séparé : il ne touche ni à VideoPsalm ni à ses fichiers.

| Un message tout prêt | Couleur et taille au choix | Réglages |
|---|---|---|
| ![Message pour le parking, bandeau rouge](docs/fenetre_message.png) | ![Message pour la chorale, bandeau bleu en grand](docs/fenetre_chorale.png) | ![Couleur, apparence, passages et écran de projection](docs/fenetre_reglages.png) |

L'aperçu en haut défile en direct, avec la couleur, la taille et la police choisies.

## Lancer

Télécharger `Bandeau-d-alerte.exe` dans la dernière [release](../../releases/latest), le copier sur le PC de projection et double-cliquer dessus. Aucune installation, Python n'est pas nécessaire. Le premier lancement prend quelques secondes.

Au premier lancement, Windows peut afficher « Windows a protégé votre ordinateur » (le fichier n'est pas signé) : cliquer sur **Informations complémentaires**, puis **Exécuter quand même**.

Depuis les sources : `pip install customtkinter`, puis double-cliquer sur `Bandeau d'alerte.bat` (Python 3 requis).

Recompiler le `.exe` (avec PyInstaller) :

```
pyinstaller --onefile --windowed --noupx --name "Bandeau d'alerte" --icon bandeau.ico --add-data "bandeau.ico;." --collect-data customtkinter --version-file version_info.txt bandeau.py
```

`version_info.txt` donne au `.exe` son nom, sa description et sa version (clic droit > Propriétés > Détails) : un fichier sans ces informations paraît plus suspect aux antivirus. Penser à y changer le numéro de version à chaque nouvelle release.

Si Microsoft Defender bloque un jour le `.exe`, le signaler comme faux positif sur https://www.microsoft.com/wdsi/filesubmission (choisir « Incorrectly detected as malware »).

## Utiliser

1. Écrire le message, ou toucher un message dans **Mes messages**. S'il contient des ………, elles sont déjà sélectionnées : il suffit de taper le nom ou la plaque par-dessus.
2. Choisir la couleur d'une pastille, ou **Autre…** pour n'importe quelle couleur. Le texte passe tout seul en noir ou en blanc, selon ce qui se lit le mieux.
3. Régler l'apparence : taille (petit, moyen, grand), police (moderne, lisible, classique), vitesse, position (en bas ou en haut) et nombre de passages. L'**Aperçu** en haut de la fenêtre montre le résultat en direct.
4. **Afficher le bandeau** (ou `Ctrl+Entrée`). **Retirer** (ou `Échap`) l'enlève tout de suite. Sinon il disparaît tout seul après le dernier passage ; la barre du bas indique le passage en cours.

**＋ Garder dans mes messages** ajoute le message à la liste, la croix ✕ l'en retire. Les messages et les réglages sont gardés dans `%APPDATA%\vp-bandeau\reglages.json` ; ceux de la première version sont repris.

## Comment il se comporte

- Il s'affiche sur l'écran de projection (le premier écran qui n'est pas l'écran principal du PC). On peut en choisir un autre dans la liste **Écran**.
- Le bandeau ne prend jamais le clavier ni la souris : les raccourcis de VideoPsalm continuent de marcher pendant qu'il défile.
- Avec le splitter, l'assemblée et les chantres voient le bandeau.
- Le live le voit seulement si VDO.Ninja partage l'écran entier de projection. S'il partage uniquement la fenêtre de VideoPsalm, le bandeau n'apparaît pas sur le live.
