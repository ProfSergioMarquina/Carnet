# Carnet

Carnet est une application de prise de notes et de gestion de tâches qui
fonctionne entièrement dans le navigateur, en un seul fichier (`index.html`) :

- base **SQLite** (sql.js / WebAssembly) enregistrée dans un **fichier `.sqlite`
  de votre disque**, choisi depuis le navigateur ou tenu par le petit serveur
  local `serveur.py`, avec une copie de secours dans le navigateur ;
- notes Markdown avec `[[WikiLinks]]`, `#étiquettes`, rétroliens et révisions ;
- dossiers sur 4 niveaux, tâches, sous-tâches, récurrences et échéancier (export `.ics`) ;
- synchronisation **WebDAV** entre plusieurs machines (ETag / If-Match, fusion
  intelligente avec suppressions propagées et copies de conflit).

## Utilisation

Trois façons d'utiliser Carnet, selon l'endroit où vous voulez garder vos notes
(détails dans [Enregistrement des données](#enregistrement-des-données)) :

1. **Serveur local**, avec tous les navigateurs : double-cliquer sur
   `lancer-carnet.bat` (Windows) ou `lancer-carnet.command` (macOS), ou lancer
   `python3 serveur.py` (Linux, ou tout système avec Python 3.7 ou plus).
   Le navigateur s'ouvre sur `http://127.0.0.1:8765/` et les notes sont
   écrites dans `Documents/Carnet/carnet.sqlite`.
2. **Fichier choisi**, avec Chrome, Edge, Opera ou Brave sur ordinateur :
   ouvrir `index.html` (double-clic), cliquer sur la carte « Navigateur
   uniquement » en bas à gauche, puis sur « Enregistrer dans un fichier… ».
3. **Navigateur seul** : ouvrir `index.html` sans rien faire d'autre. Les
   notes restent dans le stockage interne du navigateur, comme auparavant.

Au premier lancement, Carnet part d'une base vide.

Carnet peut aussi être déposé sur un serveur web ou WebDAV : `index.html`
**avec les dossiers `vendor/` et `icons/`** (et `manifest.webmanifest`,
`sw.js` pour l'installation). Il fonctionne alors comme en ouvrant
`index.html` (fichier choisi ou navigateur seul). L'application ne fait aucune
requête vers Internet : seule la synchronisation WebDAV, si vous la
configurez, contacte votre serveur.

Pour la synchronisation, le serveur WebDAV doit autoriser le CORS
(`GET, HEAD, PUT, PROPFIND, OPTIONS`) et exposer `ETag` et `Last-Modified` ;
des exemples Nginx, Apache et Caddy se trouvent dans la fenêtre des paramètres
WebDAV. Le module WebDAV de Nginx ignore `If-Match` : si deux machines
modifient la même note au même moment, il peut n'en rester que le dernier
texte. Apache n'a pas cette limite.

## Enregistrement des données

La carte en bas à gauche de la barre latérale indique où sont enregistrées
les notes (« Navigateur uniquement », nom du fichier, « Serveur Carnet
arrêté »…) ; un clic ouvre la fenêtre *Enregistrement des données*, aussi
accessible depuis *Réglages* et la palette de commandes (Ctrl+K).

| Mode | Navigateurs | Où sont les notes |
| --- | --- | --- |
| Serveur local (`serveur.py`) | tous | un fichier `.sqlite`, par défaut `Documents/Carnet/carnet.sqlite` |
| Fichier choisi | Chrome, Edge, Opera, Brave… sur ordinateur | le fichier `.sqlite` que vous choisissez |
| Navigateur seul | tous | le stockage interne du navigateur (IndexedDB) |

Dans les deux premiers modes, le fichier fait foi. C'est une base SQLite
ordinaire, que vous pouvez copier, sauvegarder ou ouvrir avec un autre outil
SQLite. Chaque modification y est écrite automatiquement, une fraction de
seconde après la frappe. Le navigateur en garde une copie de secours : Carnet
démarre sans attendre et reste utilisable si le fichier est momentanément
inaccessible. Les modifications faites entre-temps y sont écrites dès qu'il
redevient accessible.

**Modifications faites ailleurs.** Avant chaque écriture, Carnet vérifie que
le fichier n'a pas changé depuis sa dernière lecture (empreinte, ou date et
taille). Il regarde aussi s'il a changé toutes les 15 secondes et au retour
sur l'onglet. Si le fichier a été modifié par un autre onglet, une autre
machine (dossier synchronisé Nextcloud, Dropbox, OneDrive, Syncthing…) ou un
autre programme :

- sans modification locale depuis, la nouvelle version est simplement chargée ;
- sinon, les deux versions sont fusionnées comme pour la synchronisation
  WebDAV (copie de conflit pour une note modifiée des deux côtés). La version
  locale d'avant la fusion est gardée dans les sauvegardes automatiques
  (*Réglages → Sauvegardes*).

Un fichier qui n'est plus une base SQLite lisible n'est jamais écrasé
automatiquement : la carte passe au rouge et la fenêtre propose de le
remplacer par la base actuelle.

### Serveur local (`serveur.py`)

`serveur.py` n'utilise que la bibliothèque standard de Python (3.7 ou plus) :
rien à installer. Il sert l'application et lit ou écrit le fichier de notes
pour le navigateur. Laissez sa fenêtre ouverte pendant l'utilisation. Si elle
est fermée, la carte affiche « Serveur Carnet arrêté » : les modifications
sont gardées dans le navigateur et écrites quand le serveur est relancé (la
page reste utilisable hors ligne grâce au service worker).

- **Écriture sûre** : fichier temporaire, puis remplacement atomique. Une
  coupure pendant l'écriture ne laisse jamais un fichier à moitié écrit.
- **Copies de sécurité** dans le dossier `sauvegardes/` à côté du fichier
  (`carnet-AAAAMMJJ-HHMMSS.sqlite`) : une copie avant d'écraser le fichier, à
  la première écriture après le lancement du serveur, puis au plus une toutes
  les 15 minutes. Les 30 dernières sont gardées.
- **Plusieurs onglets ou navigateurs** peuvent ouvrir la même adresse. Une
  écriture fondée sur une version dépassée est refusée (HTTP 412), puis
  fusionnée.
- **Sécurité** : écoute sur `127.0.0.1` (cet ordinateur seulement), refuse les
  requêtes venues d'autres sites (contrôle des en-têtes `Host` et `Origin`) et
  ne sert que les fichiers de l'application.
- Relancer `serveur.py` alors qu'il tourne déjà pour le même fichier ouvre
  simplement le navigateur sur le serveur existant.

| Option | Effet |
| --- | --- |
| `--fichier CHEMIN` | fichier de notes, ou dossier où créer `carnet.sqlite` (défaut : `Documents/Carnet/carnet.sqlite`, sinon `Carnet/carnet.sqlite` dans le dossier personnel) |
| `--port 8765` | port ; le suivant libre est pris s'il est occupé |
| `--hote 127.0.0.1` | adresse d'écoute ; `0.0.0.0` ouvre l'accès au réseau local, **sans mot de passe** |
| `--sauvegardes DOSSIER` | dossier des copies de sécurité |
| `--garder 30` | nombre de copies gardées (`0` : aucune) |
| `--intervalle 15` | minutes au minimum entre deux copies |
| `--sans-navigateur` | ne pas ouvrir le navigateur |

Par exemple, avec un fichier dans un dossier synchronisé :

```bash
python3 serveur.py --fichier ~/Nextcloud/Notes/carnet.sqlite
```

Les lanceurs transmettent ces options (`lancer-carnet.bat --port 9000`). Sous
macOS, si le premier double-clic sur `lancer-carnet.command` est bloqué, faire
clic droit → *Ouvrir* (et `chmod +x lancer-carnet.command` si l'archive a
perdu les droits d'exécution).

Le navigateur range ses réglages (thème, configuration WebDAV…) et sa copie
de secours par adresse : gardez toujours la même (`http://127.0.0.1:8765/`).
Avec un autre port, ou `localhost` au lieu de `127.0.0.1`, les réglages
repartent de zéro ; les notes, elles, restent dans le fichier.

### Fichier choisi (Chrome, Edge, Opera, Brave…)

« Enregistrer dans un fichier… » crée le fichier (ou en remplace un) et y
écrit la base actuelle. « Ouvrir un fichier existant… », par exemple celui
d'une autre machine dans un dossier synchronisé, propose, s'il contient
d'autres notes, d'ouvrir son contenu, de fusionner les deux bases ou de le
remplacer. La version écartée est gardée dans les sauvegardes automatiques.

Le fichier est retrouvé à chaque ouverture de Carnet, mais le navigateur peut
redemander l'autorisation d'y écrire, en général après son redémarrage : la
carte affiche alors « Réautoriser carnet.sqlite », et un clic suffit. D'ici
là, les modifications sont gardées dans le navigateur, puis écrites (ou
fusionnées si le fichier a changé entre-temps).

« Ne plus utiliser ce fichier » revient au mode navigateur seul ; le fichier
reste sur le disque.

### Navigateur seul

Les notes ne sont que dans le stockage du navigateur. Carnet lui demande de
ne pas l'effacer de lui-même, mais « Effacer les données de navigation » le
supprime, et une fenêtre privée ou un autre profil n'y ont pas accès :
exportez régulièrement (« Exporter .sqlite »), utilisez WebDAV, ou passez à
l'un des deux autres modes.

Plusieurs onglets peuvent rester ouverts : chacun reprend ce qu'un autre
enregistre. Une même note modifiée dans deux onglets au même moment donne une
copie de conflit, comme pour une synchronisation.

### Reprendre des notes existantes

- **Navigateur seul → fichier choisi** (même navigateur, même adresse) :
  « Enregistrer dans un fichier… » y écrit la base actuelle, rien d'autre à
  faire.
- **Vers le serveur local** : la page du serveur a une autre adresse, et le
  navigateur n'y voit pas les notes de l'ancienne page. Dans l'ancienne page,
  cliquer sur « Exporter .sqlite », puis lancer `serveur.py --fichier` sur le
  fichier exporté, ou l'importer dans la page du serveur (« Importer »).
- La synchronisation **WebDAV** reste disponible dans les trois modes, en plus
  du fichier.

## Fonctionnalités

**Notes et Markdown**

- Syntaxe étendue : liens externes et URL nues, ~~barré~~, titres H1–H6,
  listes imbriquées, citations sur plusieurs lignes, encadrés
  `> [!note]` / `[!tip]` / `[!warning]` / `[!danger]`… (repliables avec `-`).
- **Propriétés** en tête de note (frontmatter `---`) : affichées dans l'aperçu
  et l'inspecteur, cliquables pour filtrer ; `aliases:` rend une note joignable
  par `[[Alias]]`, `tags:` s'ajoute aux étiquettes.
- **Images** collées ou déposées dans l'éditeur, stockées dans la base
  (table `attachments`, 8 Mo max par image) et synchronisées ; vue
  « Pièces jointes » dans l'hygiène.
- **Transclusion** : `![[Autre note]]` inclut le contenu d'une note.
- Éditeur : Ctrl+B / Ctrl+I, Tab / Maj+Tab pour indenter, continuation des
  listes et cases à cocher, autocomplétion de `[[` (notes et alias) et `#`.
- **Note du jour** (Ctrl+Maj+D) dans un dossier « Journal », navigation
  jour précédent / suivant.
- **Modèles** : les notes d'un dossier racine « Modèles » ; variables
  `{{titre}}`, `{{date}}`, `{{date_longue}}`, `{{heure}}`, `{{dossier}}`,
  `{{veille}}`, `{{lendemain}}`. Les cases à cocher d'un modèle ne créent pas
  de tâches.
- **Archives** : une note archivée sort des listes, de la recherche et des
  orphelines sans être supprimée.
- **Corbeille** : voir [Suppression des notes et corbeille](#suppression-des-notes-et-corbeille).
- **Comparaison de révisions** (différences ligne à ligne) avant restauration.

**Organisation et recherche**

- Glisser-déposer des notes vers un dossier ou la boîte de réception, des
  dossiers pour les réordonner ou les déplacer (4 niveaux au plus).
- Étiquettes hiérarchiques (`#projet/alpha`) affichées en arbre ; filtrer sur
  `#projet` inclut ses sous-étiquettes.
- Recherche avancée : `tag:`, `dossier:`, `prop:clé=valeur`, `titre:`,
  `avant:AAAA-MM-JJ`, `apres:`, `a:tâche` / `a:ouverte` / `a:lien` / `a:image`,
  `archive:oui|tout`, `-exclure`, `"expression exacte"`. Les recherches peuvent
  être enregistrées dans la barre latérale.

**Tâches**

- Calendrier **semaine** et **mois** dans l'échéancier ; glisser une tâche sur
  un jour la replanifie.
- Récurrences avancées : tous les N jours / semaines / mois / ans, jours
  ouvrés, « le 2e mardi » ou « le dernier vendredi du mois », « N jours après
  achèvement ».
- Sélection multiple et actions groupées (statut, priorité, dossier,
  report +1 j / +7 j, échéance, suppression) ; tri manuel par glisser-déposer ;
  glisser entre les colonnes du tableau change le statut.
- Chaque tâche de la liste, de l'inbox et du tableau affiche son **dossier**
  (le sien, sinon celui de sa note), avec le chemin complet
  (« Projets / Client / … ») ; un clic filtre les tâches sur ce dossier.
- **Rappels** par notifications du navigateur (tâches du jour et en retard,
  onglet ouvert), sur ordinateur comme sur Android ; un clic ouvre la tâche.
- Vue **Statistiques** : tâches terminées et notes créées par semaine, série
  de jours actifs, avancement par dossier racine.

**Données**

- Mot de passe WebDAV mémorisable **chiffré par une phrase secrète**
  (PBKDF2 + AES-GCM), demandée une fois par session.
- **Sauvegardes automatiques** : N versions dans le navigateur (intervalle
  réglable, restauration et téléchargement dans *Réglages*), copies de
  sécurité de `serveur.py` dans `sauvegardes/` à côté du fichier et, en
  option, une copie quotidienne tournante sur 7 jours à côté du fichier
  WebDAV (`carnet.backup-lun.sqlite`…). Importer une base ou la vider
  sauvegarde d'abord la base actuelle.
- **Export Markdown** en `.zip` (arborescence des dossiers, images dans
  `_attachments`, archives dans `_Archives`, tâches hors notes dans
  `_Tâches.md`) et **import** de fichiers `.md`, d'un dossier (coffre
  Obsidian…) ou d'un `.zip`.
- **Application installable** (PWA) lorsqu'elle est servie en HTTP(S) :
  `manifest.webmanifest`, icônes dans `icons/` et `sw.js`, qui ne met en cache
  que la coquille de l'application (jamais les requêtes WebDAV ni celles de
  `serveur.py`). Après une
  mise à jour de `vendor/`, incrémenter `CACHE` dans `sw.js`.

**Confort**

- Palette de commandes enrichie (Ctrl+K), aide des raccourcis (`?`), mode
  concentration (Ctrl+Maj+F), largeur du texte réglable, historique
  précédent / suivant (Alt+← / Alt+→, boutons de la barre du haut, adresse
  `#view=…` partageable).

**Compatibilité** : la base est migrée automatiquement (nouvelles tables
`attachments`, `note_aliases`, `saved_searches`, `notes_trash`, colonne
`tasks.recurrence_rule`). Une version antérieure de Carnet qui synchronise le
même fichier WebDAV ignore ces données et peut les effacer lors d'une fusion :
mettre à jour toutes les machines.

## Suppression des notes et corbeille

- **Supprimer sans ouvrir** : dans chaque liste de notes (toutes les notes,
  dossier, boîte de réception, étiquette, recherche, orphelines, archives),
  chaque carte a un bouton corbeille. Il apparaît au survol de la carte ou
  au clavier (Tab), et reste toujours visible sur écran tactile. Le bouton
  corbeille de la note ouverte et la palette de commandes (Ctrl+K, « Placer
  … dans la corbeille ») font la même chose.
- **Pas de confirmation** : la note part dans la corbeille, et le message qui
  s'affiche propose « Annuler » pendant quelques secondes.
- **Corbeille** (barre latérale, section *Hygiène*, avec le nombre de notes) :
  date de suppression, dossier d'origine, jours restants avant destruction,
  aperçu en lecture seule (clic sur le titre), **Restaurer**, **Supprimer
  définitivement** et **Vider la corbeille** (ces deux dernières actions
  demandent confirmation).
- **Destruction après 30 jours** : une note supprimée depuis plus de 30 jours
  est détruite au démarrage de Carnet, puis toutes les heures si l'onglet
  reste ouvert.
- **Restaurer** remet la note dans son dossier (la boîte de réception s'il a
  été supprimé entre-temps), avec ses révisions, ses tâches Markdown (statut
  « en cours », « en attente »… compris) et les tâches manuelles qui lui
  étaient rattachées. Si une autre note a pris le même titre entre-temps,
  la note restaurée reçoit un slug suffixé (`titre-2`).
- Pendant son passage dans la corbeille, la note n'apparaît plus nulle part
  (listes, recherche, liens, tâches, statistiques). Un `[[lien]]` vers elle
  devient un lien brisé : la vue *Liens brisés* propose alors « Restaurer
  depuis la corbeille » au lieu de « Créer la note ». Une image utilisée par
  une note de la corbeille n'est pas comptée comme inutilisée.
- **Synchronisation** (WebDAV ou fichier modifié ailleurs) : la corbeille
  est fusionnée comme le reste. Une note mise à la corbeille sur une machine
  y est aussi sur les autres ; une restauration ou une destruction faite sur
  l'une s'applique aux autres. Une note modifiée sur une machine après sa
  suppression sur une autre revient (la modification la plus récente gagne) ;
  modifiée avant, elle reste dans la corbeille avec son dernier texte. Les
  autres versions du texte vont dans ses révisions.
- Les notes de la corbeille sont dans la table `notes_trash` du fichier
  `.sqlite` ; elles ne sont pas incluses dans l'export Markdown.

## Bibliothèques embarquées

Tout est dans `vendor/` et versionné dans le dépôt, aucune installation n'est
nécessaire pour utiliser l'application :

| Dossier | Contenu | Licence |
| --- | --- | --- |
| `vendor/sql.js/` | sql.js 1.10.3 (`sql-wasm.js`) et son binaire WebAssembly encodé en base64 dans `sql-wasm-binary.js` | MIT |
| `vendor/tailwind/` | CSS Tailwind 3.4.19 précompilé (uniquement les classes utilisées) | MIT |
| `vendor/fonts/` | Inter (400–700) et JetBrains Mono (400–500), sous-ensembles latin et latin étendu, en woff2 | SIL OFL 1.1 |

Le binaire WebAssembly est inclus dans un script plutôt que dans un fichier
`.wasm`, car les navigateurs refusent de charger un `.wasm` par `fetch()`
depuis `file://`.

Pour régénérer `vendor/` (mise à jour d'une bibliothèque, ou **après avoir
ajouté une classe Tailwind** dans `index.html`) :

```bash
npm install
npm run build        # vendor (sql.js + polices) puis CSS Tailwind
npm run build:css    # CSS Tailwind seul
```

La configuration Tailwind est dans `tailwind.config.js`, le script de copie
dans `scripts/vendor.mjs`.

Les clés de stockage internes (`pkm_…`) ont été conservées lors du changement
de nom : une installation existante retrouve ses données.

## Nouveau modèle d'enregistrement

Jusqu'ici, les notes ne vivaient que dans le stockage interne du navigateur
(IndexedDB). Un nettoyage des données de navigation, un changement de profil
ou d'ordinateur les faisait disparaître, et aucun autre outil ne pouvait les
lire. Le bouton « Lier fichier local » ne faisait qu'une copie en écriture
seule : le lien était perdu au rechargement de la page, le fichier n'était
jamais relu au démarrage, et une version modifiée ailleurs était écrasée sans
vérification.

Désormais :

- les notes sont enregistrées dans un fichier `.sqlite` sur le disque :
  directement depuis le navigateur (File System Access API) quand il le
  permet, ou par le serveur local `serveur.py` avec tous les navigateurs ;
- IndexedDB n'est plus qu'une copie de secours, toujours au moins aussi
  récente que le fichier, qui permet un démarrage instantané et le travail
  hors ligne ;
- le lien avec le fichier est conservé d'une session à l'autre ;
- chaque écriture vérifie que le fichier n'a pas changé (ETag et `If-Match`
  avec le serveur, date et taille pour un fichier choisi) : une version
  modifiée ailleurs est chargée ou fusionnée, jamais écrasée ;
- les onglets ouverts sur le même fichier se coordonnent (verrou Web Locks,
  BroadcastChannel) ;
- importer une base ou la vider sauvegarde d'abord la base actuelle ;
- la carte de la barre latérale montre en permanence où vont les données et
  signale un problème (serveur arrêté, autorisation à renouveler, fichier
  illisible) ;
- en mode navigateur seul, Carnet demande au navigateur un stockage
  persistant.

Fichiers ajoutés : `serveur.py`, `lancer-carnet.bat` et
`lancer-carnet.command`.

## Corrections apportées à la version d'origine

**Données et base SQLite**

- `foreign_keys` était désactivé après chaque sauvegarde (sql.js rouvre la
  base à chaque `export()`) : plus aucune suppression en cascade. Les
  sous-dossiers, sous-tâches, liens, étiquettes et révisions orphelins
  s'accumulaient. Le PRAGMA est rétabli après chaque export, et les bases
  existantes sont réparées une fois à l'ouverture.
- La vue « Avancement par domaines » comptait les tâches de la boîte de
  réception dans chaque dossier contenant une note.
- Renommer une note ne mettait pas à jour son slug : `[[Nouveau titre]]`
  apparaissait brisé et un clic créait une note en double. Le slug suit
  maintenant le titre et les liens entrants sont réécrits.
- Un titre sans caractère latin (grec, CJK, emoji…) recevait un slug aléatoire,
  ce qui rendait tout lien vers cette note définitivement brisé.
- Les tâches Markdown modifiées ailleurs que dans la note (report « +1j »,
  modale, statut sur le tableau, suppression) étaient recréées à l'identique à
  la frappe suivante. La ligne de la note est maintenant réécrite.
- Cocher une tâche Markdown cochait la première tâche de même titre, même
  dans un bloc de code.
- Achever une tâche récurrente depuis la modale ou le tableau ne créait pas
  l'occurrence suivante. Une récurrence mensuelle au 31 sautait un mois, et
  `completed_at` n'était pas effacé quand on rouvrait une tâche.
- Chaque pause de frappe créait une révision : les 15 révisions conservées ne
  couvraient que quelques secondes. Elles sont maintenant regroupées par
  tranches de 5 minutes.
- Un fichier SQLite étranger pouvait être importé et bloquait l'interface ; une
  base locale illisible bloquait l'application sur l'écran de chargement.

**Sécurité et rendu**

- XSS : les extraits de recherche injectaient le contenu brut des notes dans
  la page.
- WikiLinks : cible échappée deux fois (`[[R&D]]` créait « R&amp;D »),
  étiquette injectée dans un attribut HTML (`[[Projet #alpha]]`), liens et
  mise en forme appliqués à l'intérieur du code.
- Cliquer une étiquette contenant des majuscules n'affichait aucune note.
- Le bouton de l'inspecteur ne le repliait jamais (classe `lg:flex`).

**Synchronisation WebDAV**

- Au début d'une synchro, la sauvegarde locale en attente était annulée sans
  être écrite. En cas d'échec, les dernières modifications étaient perdues.
- Une modification faite pendant un transfert pouvait être écrasée par la
  version distante.
- Résoudre un conflit après « Décider plus tard » ignorait les modifications
  faites entre-temps, et pouvait écraser un envoi plus récent d'une autre
  machine (pas de If-Match).
- Un ETag faible (`W/"…"`) provoquait un faux conflit à chaque envoi.
- Une machine neuve, ou dont l'IndexedDB avait été vidé, pouvait pousser la
  base de démonstration par-dessus le fichier distant. Elle récupère désormais
  la version distante.
- Vider la base, réinitialiser la démo, importer un fichier ou changer de
  fichier distant écrasait ensuite le fichier partagé sans rien demander. La
  synchro suivante demande maintenant quoi faire.
- Une synchro automatique pouvait fermer la fenêtre en cours d'édition (la
  saisie d'une tâche était perdue) ou renvoyer le curseur de l'éditeur au
  début.
- La fusion échouait sur un cycle de dossiers, et une fusion relancée
  dupliquait les copies de conflit.

**Divers**

- Les derniers caractères tapés étaient perdus si l'onglet était fermé moins
  d'une seconde après la frappe.
- Dans la modale de tâche, cocher ou ajouter une sous-tâche effaçait les
  modifications non enregistrées.
- Les tâches annulées apparaissaient « En retard » dans l'échéancier.
- Export `.ics` non conforme : caractères spéciaux non échappés, lignes non
  repliées.
- `window.Storage` (l'interface native du navigateur) était écrasé, et la
  balise `</html>` manquait.

## Corrections de la deuxième relecture

**Synchronisation WebDAV**

- Sur une base de démonstration encore intacte, une saisie enregistrée au
  début d'une synchro (ou par une sauvegarde manuelle) laissait la base
  marquée « vierge » : la synchro la remplaçait par le fichier distant et la
  saisie était perdue. Toute sauvegarde réelle retire maintenant ce marqueur ;
  la synchro signale un conflit.
- La fusion recréait toutes les tâches Markdown : nouveaux identifiants,
  statuts « en cours », « en attente », « backlog » ou « annulée » remis à
  « à faire », dates de création et d'achèvement remises à l'instant de la
  fusion (statistiques faussées). Elles sont reprises de la version retenue de
  chaque note.
- Une sauvegarde manuelle enregistrait la saisie en attente sans programmer
  son envoi WebDAV.

**Hors ligne**

- Le service worker clonait la réponse après l'avoir rendue à la page
  (« Response body is already used ») : la copie hors ligne de la page n'était
  jamais rafraîchie après l'installation.

**Notes et modèles**

- La fenêtre de 5 minutes des révisions glissait à chaque frappe : une longue
  séance d'écriture ne laissait qu'une révision. Les tranches sont fixes.
- Un titre ou un nom de dossier contenant `$$` ou `$&` était déformé par les
  modèles (`Prix $$` devenait `Prix $`), et un titre contenant `{{date}}`
  était lui-même remplacé.
- Renommer, déplacer ou supprimer un dossier qui entre dans « Modèles » ou en
  sort ne recalculait pas les tâches de ses notes avant leur modification
  suivante.
- Une note qui s'inclut elle-même (`![[…]]`), ou une inclusion A → B → A, se
  répétait une fois dans son propre aperçu.
- Le texte d'un lien (`[[Réunion #3]]`, `[voir #suite](…)`), d'une image ou
  d'une propriété (`couleur: #f00`) créait des étiquettes absentes de la note.
- Renommer une note réécrivait aussi les `[[liens]]` cités dans du code.

**Interface**

- Les tâches « Backlog » n'apparaissaient dans aucune colonne du tableau. La
  colonne existe, et le statut ne déborde plus des cartes étroites.
- Palette de commandes : « Rechercher… » et « Créer la note… » disparaissaient
  quand une saisie trouvait beaucoup de résultats, et `%` ou `_` agissaient
  comme jokers.
- L'arbre des étiquettes comptait deux fois une note portant `projet/a` et
  `projet/b` dans le nœud `projet`.
- Avec une version de sql.js incluant FTS5, une recherche sans résultat ne
  tentait pas la recherche par sous-chaîne (« seau » ne trouvait pas
  « réseau »).

## Corrections de la troisième relecture

**Tâches**

- Un `#` dans un `[[lien]]`, une adresse web ou du code (`[[Réunion #3]]`,
  `https://site/page#partie`, `` `a #b` ``), ou collé à un mot (`C#7`),
  était lu comme une étiquette de la tâche ; une date `@…` ou une priorité
  `!…` placée dans un lien, comme celles de la tâche. Cocher la tâche depuis
  la liste ou le tableau réécrivait alors sa ligne et cassait le lien
  (`[[Réunion ]] #3`). Les titres déjà enregistrés sont recalculés à
  l'ouverture de la base.

**Recherche**

- Le sql.js fourni n'inclut pas FTS5 : la recherche passe toujours par
  `LIKE`, qui n'ignore la casse que pour les lettres sans accent. « école »
  ne trouvait pas « École », ni « été » la note « Été indien » ; la palette
  de commandes et l'autocomplétion `[[` non plus. La fonction `lower()` de
  SQLite est redéfinie pour toutes les lettres (aucune vue ni aucun index ne
  l'utilise : la base reste lisible par d'autres outils).
- `avant:` et `apres:` comparaient la date en heure universelle : une note
  modifiée à 0 h 30 était comptée la veille.

**Notes**

- Une adresse immédiatement suivie de code en ligne
  (`` https://exemple.fr`code` ``) perdait le code, et le lien contenait des
  caractères nuls.
- Un bloc de propriétés vide (`---` puis `---`) s'affichait comme deux traits.
- Renommer une note en un titre contenant `|`, `[` ou `]` cassait tous les
  liens qui y menaient (`[[Budget | 2027]]` visait « Budget »). Ces liens,
  comme ceux de l'autocomplétion et de « Convertir en [[lien]] », visent
  désormais le slug de la note : `[[budget-2027|Budget | 2027]]`.
- L'export d'une note en `.md` et de l'échéancier en `.ics` oubliait la saisie
  des dernières secondes.
- Import : une image dont le nom contient des parenthèses (`image (1).png`,
  écrite `image%20(1).png` par l'export zip ou par Obsidian) n'était pas reprise.

**Sauvegardes et synchronisation**

- Deux sauvegardes automatiques simultanées (copie après un enregistrement et
  copie « Avant fusion »…) se disputaient la liste : l'une disparaissait, et
  son contenu restait dans le navigateur sans jamais être effacé. Elles sont
  créées l'une après l'autre, sous des noms uniques.
- Une transaction IndexedDB annulée pendant une suppression laissait
  l'opération (et donc les sauvegardes suivantes) en attente pour toujours.
- Après la résolution d'un conflit WebDAV, une saisie faite pendant l'envoi
  restait sur ce poste avec l'état « synchronisé » : elle est maintenant
  envoyée à son tour.
- « Copié dans le presse-papiers » s'affichait même quand le navigateur
  refusait la copie.

**Serveur local (`serveur.py`)**

- L'adresse affichée et ouverte était toujours `http://127.0.0.1:…`, même
  avec `--hote 127.0.0.2`, une adresse du réseau local ou `::` : la page
  restait injoignable. Un second lancement ne retrouvait pas non plus le
  serveur déjà en marche et en démarrait un autre sur le même fichier.
- L'élagage des copies de sécurité supprimait d'abord la copie `…-2.sqlite`,
  pourtant la plus récente de deux copies faites dans la même seconde.

## Corrections de la quatrième relecture

**Pertes de données**

- La dernière phrase tapée avant de recharger ou de quitter la page était
  perdue dans Chrome, Edge et les autres navigateurs fondés sur Chromium :
  Carnet l'écrivait bien au départ de la page, mais ils abandonnent une
  écriture IndexedDB quand la page disparaît trop vite. La page est maintenant
  retenue le temps de l'écriture (quelques centièmes de seconde, un peu plus
  pour une grosse base).
- Plusieurs onglets en mode navigateur seul, ou avec `serveur.py` arrêté : le
  dernier qui enregistrait effaçait tout ce que les autres avaient écrit.
  Chaque sauvegarde porte maintenant la liste de celles qu'elle a intégrées ;
  un onglet reprend ou fusionne la version de l'autre avant d'écrire, même si
  les deux enregistrent au même instant ou si l'un se ferme.
- Une lecture d'IndexedDB refusée au démarrage passait pour une base absente :
  une base vide était créée et enregistrée par-dessus la vraie. L'écran de
  démarrage signale le problème, propose de réessayer, et rien n'est écrit.
- Stockage du navigateur plein : la copie de sécurité échouait en silence, et
  « Vide », l'import d'un `.sqlite`, « Forcer Pull », un conflit résolu par la
  version distante, `serveur.py` relancé avec un autre fichier ou un fichier
  existant ouvert remplaçaient quand même la base, parfois en annonçant
  l'ancienne « dans Réglages → Sauvegardes ». Rien n'est plus remplacé sans
  copie, et le motif s'affiche. « Sauvegarder maintenant » dit aussi quand elle
  échoue ; garder moins de versions libère de nouveau de la place.
- « Base enregistrée » s'affichait après Ctrl+S même si le navigateur avait
  refusé l'enregistrement.

**Synchronisation et fusion**

- L'état de la dernière synchro WebDAV était rangé à part de la base : données
  du site effacées, ou copie locale refusée faute de place, et la synchro
  suivante envoyait une base vide ou ancienne par-dessus le fichier distant.
  Les deux sont maintenant écrits ensemble.
- La fusion comparait les dates des modifications à celle de la dernière
  synchro. Un texte écrit sur une autre machine avant cette date mais reçu
  après, ou venant d'une machine dont l'horloge retarde, était écrasé sans
  copie de conflit. Elle part maintenant de la dernière version commune aux
  deux bases (fichier, WebDAV ou onglets) quand elle est connue.
- Texte complété sur une machine avant que la note soit supprimée sur une
  autre, ou dans une note supprimée puis revenue : il disparaissait à la
  fusion. La corbeille garde le dernier texte, et les autres versions passent
  dans les révisions de la note.
- `serveur.py` relancé avec `--fichier` sur un autre fichier, import ou
  restauration pendant un envoi : la base ouverte écrasait le fichier WebDAV,
  qui en contenait une autre. La synchro demande quoi faire.
- WebDAV avec deux onglets ouverts : ce que l'un venait d'envoyer manquait à la
  base enregistrée ensuite par l'autre et, Carnet rouvert, la synchro
  l'effaçait du fichier distant sans rien demander.
- Deux machines qui écrivent au même moment sur un serveur qui ignore
  `If-Match` (module WebDAV de Nginx), ou qui publient ensemble leur première
  version : l'une effaçait le texte de l'autre sans rien demander. Carnet
  reconnaît une version distante qui n'a pas vu le dernier échange, et propose
  de fusionner au lieu de la reprendre.
- Serveur WebDAV Apache : après chaque envoi, la modification suivante
  déclenchait un faux conflit ; même sans modification, le fichier entier était
  téléchargé pour rien.
- Une sous-tâche ajoutée ou modifiée sur une machine pendant qu'une autre
  supprimait sa tâche mère disparaissait. Elle devient une tâche à part
  entière.
- Un fichier choisi pendant une écriture vers le précédent ne recevait pas la
  base, et le message d'une écriture refusée par `serveur.py` disparaissait
  aussitôt.
- Fusionner deux bases de 1 500 notes figeait la page 8 secondes ; il en faut
  moins d'une.

**Lecture et affichage du Markdown**

- L'affichage, les étiquettes, les liens et les tâches suivaient chacun leurs
  propres règles et se contredisaient ; ils partagent maintenant les mêmes.
  `#cœur` donnait l'étiquette « c », et `` ```x``` `` sur une ligne
  transformait la suite de la note en bloc de code.
- Affichage : `2 * 3 * 4` passait en italique, `**a *b***` laissait voir ses
  astérisques, une adresse contenant des parenthèses perdait la dernière, un
  lien dont le libellé est du code ou une image affichait un numéro, un `|`
  dans du code ou dans un `[[lien|alias]]` coupait la cellule d'un tableau, et
  une liste numérotée `1)` s'affichait comme du texte.
- Une adresse `javascript:` précédée d'un caractère de contrôle restait
  cliquable.
- Un lien relatif (`[plan](doc/plan.pdf)`) remplaçait Carnet par une page
  d'erreur : il s'ouvre dans un nouvel onglet. Un lien vers `Note.md` ouvre la
  note de ce nom, et `#titre` mène au titre dans la note.
- Deux notes de même titre : le lien proposé vers la seconde (`[[Réunion]]`)
  menait à la première. Il vise maintenant son slug : `[[reunion-2|Réunion]]`.

**Tâches et rappels**

- Remettre « À faire » une tâche de note en cours ou en attente restait sans
  effet. Cocher une tâche réduite à une étiquette (`#courses`) la doublait, et
  une seconde date citée dans son texte prenait la place de l'échéance.
- « Le 2e lundi du mois » avec une date planifiée et une échéance : la date
  planifiée suivante tombait sur l'échéance qu'on venait d'achever.
- Trier à la main une liste filtrée faisait passer ses tâches devant toutes les
  autres.
- Actions groupées : « +1 j » donnait une échéance à une tâche seulement
  planifiée, et « Dossier » comptait des tâches de notes qu'il ne déplace pas.
- Enregistrer une tâche rattachée à une note archivée la détachait de sa note.
- Une étiquette que la note ne peut pas contenir (« c++ »), saisie dans la
  fenêtre d'une tâche de note, changeait le titre de la tâche. Elle est
  refusée.
- Rappels : Chrome sur Android refuse les notifications créées par une page, et
  rien ne s'affichait. Elles passent par le service worker.

**Éditeur et listes**

- Juste après une frappe ou un renommage, cliquer sur un dossier ou un
  rétrolien restait sans effet : la page était réaffichée entre l'appui et le
  relâchement du bouton.
- Renommer une note qui se cite elle-même cassait ses propres liens à la frappe
  suivante.
- Changer vite de note pouvait laisser l'aperçu de la précédente, ou perdre une
  image collée encore en cours de lecture.
- Un filtre sur un dossier ou une étiquette supprimés vidait les listes alors
  que les menus affichaient « Tous les dossiers ».
- Barre d'outils : insérer une tâche, un encadré ou un bloc de code sur un
  texte sélectionné le recopiait en dessous au lieu de le remplacer, et Ctrl+I
  dans du gras retirait le gras. La table des matières restait sans effet en
  mode « Édition ».
- L'autocomplétion `[[` ne proposait pas les alias, et offrait de créer une
  note qui existait déjà. « Convertir en [[lien]] » cassait un lien, une image,
  une adresse ou une propriété contenant le titre.
- Dans les listes déroulantes, un sous-dossier pouvait se lire sous un dossier
  qui n'est pas le sien.
- La date du tableau de bord mettait une majuscule au mois (« Jeudi 24
  Décembre »).

**Import et export Markdown**

- Deux images de même nom dans des dossiers différents devenaient la même.
  L'image est cherchée au chemin indiqué, puis au plus près de la note.
- Images non reprises : noms accentués venus de macOS, adresses entre `<` et
  `>`, avec un titre, une espace, un `+` ou un `#`. À l'export, un `#` dans le
  nom d'une image coupait son adresse, et les noms s'allongeaient à chaque
  aller-retour.
- Archives `.zip` faites sous Windows et anciens fichiers `.txt` : les accents
  devenaient « � ». Une archive protégée par un mot de passe est refusée avec
  un message.
- Importer un gros dossier chargeait tout son contenu en mémoire ; seules les
  images citées par les notes sont lues.

**Serveur local (`serveur.py`)**

- Une copie de sécurité interrompue (disque plein, arrêt) comptait parmi celles
  à garder et chassait les bonnes. Après un recul de l'horloge, plus aucune
  n'était faite avant que l'heure soit rattrapée.
- Fichier de notes illisible (verrouillé, disque débranché) : la page annonçait
  un serveur arrêté. Elle affiche le motif et réessaie.
- Ctrl+C pendant un enregistrement laissait un fichier temporaire à côté de la
  base ; l'arrêt attend maintenant la fin de l'écriture.
- Un envoi refusé pouvait être coupé avant que la page ait lu le motif.
- `--port` hors limites, ports tous occupés ou page fermée pendant un transfert
  affichaient des traces d'erreur Python, et `--fichier Notes/` créait un
  fichier « Notes » au lieu d'un dossier.
- Un lanceur appelé depuis un autre dossier avec un chemin relatif
  (`--fichier notes.sqlite`) le cherchait dans le dossier de Carnet, et y
  ouvrait une base vide.

## Retrait de la base de démonstration

- Carnet ne crée plus de notes, tâches ni dossiers d'exemple : le premier
  lancement ouvre une base vide, et le bouton « Démo » de la barre latérale
  a disparu. Une base déjà remplie avec l'ancienne démonstration la garde :
  « Vide » (en bas de la barre latérale) la remplace par une base vierge
  après l'avoir mise dans les sauvegardes automatiques.
- Tableau de bord (« Échéances à 7 jours ») et échéancier : un titre de tâche
  ou de note trop long débordait sur la date au lieu d'être coupé par « … ».
