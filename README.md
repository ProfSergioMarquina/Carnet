# Carnet

Carnet est une application de prise de notes et de gestion de tâches qui
fonctionne entièrement dans le navigateur, en un seul fichier (`index.html`) :

- base **SQLite** locale (sql.js / WebAssembly), sauvegardée automatiquement dans IndexedDB ;
- notes Markdown avec `[[WikiLinks]]`, `#étiquettes`, rétroliens et révisions ;
- dossiers sur 4 niveaux, tâches, sous-tâches, récurrences et échéancier (export `.ics`) ;
- synchronisation **WebDAV** entre plusieurs machines (ETag / If-Match, fusion
  intelligente avec suppressions propagées et copies de conflit).

## Utilisation

Ouvrir `index.html` dans un navigateur récent (double-clic, `file://`), ou
déposer le fichier **avec les dossiers `vendor/` et `icons/`** (et
`manifest.webmanifest`, `sw.js` pour l'installation) sur un serveur web ou WebDAV.
L'application ne fait aucune requête vers Internet : seule la synchronisation
WebDAV, si vous la configurez, contacte votre serveur.

Pour la synchronisation, le serveur WebDAV doit autoriser le CORS
(`GET, HEAD, PUT, PROPFIND, OPTIONS`) et exposer `ETag` et `Last-Modified` ;
des exemples Nginx, Apache et Caddy se trouvent dans la fenêtre des paramètres
WebDAV.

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
- **Rappels** par notifications du navigateur (tâches du jour et en retard,
  onglet ouvert).
- Vue **Statistiques** : tâches terminées et notes créées par semaine, série
  de jours actifs, avancement par dossier racine.

**Données**

- Mot de passe WebDAV mémorisable **chiffré par une phrase secrète**
  (PBKDF2 + AES-GCM), demandée une fois par session.
- **Sauvegardes automatiques** : N versions dans le navigateur (intervalle
  réglable, restauration et téléchargement dans *Réglages*) et, en option, une
  copie quotidienne tournante sur 7 jours à côté du fichier WebDAV
  (`carnet.backup-lun.sqlite`…).
- **Export Markdown** en `.zip` (arborescence des dossiers, images dans
  `_attachments`, archives dans `_Archives`, tâches hors notes dans
  `_Tâches.md`) et **import** de fichiers `.md`, d'un dossier (coffre
  Obsidian…) ou d'un `.zip`.
- **Application installable** (PWA) lorsqu'elle est servie en HTTP(S) :
  `manifest.webmanifest`, icônes dans `icons/` et `sw.js`, qui ne met en cache
  que la coquille de l'application (jamais les requêtes WebDAV). Après une
  mise à jour de `vendor/`, incrémenter `CACHE` dans `sw.js`.

**Confort**

- Palette de commandes enrichie (Ctrl+K), aide des raccourcis (`?`), mode
  concentration (Ctrl+Maj+F), largeur du texte réglable, historique
  précédent / suivant (Alt+← / Alt+→, boutons de la barre du haut, adresse
  `#view=…` partageable).

**Compatibilité** : la base est migrée automatiquement (nouvelles tables
`attachments`, `note_aliases`, `saved_searches`, colonne
`tasks.recurrence_rule`). Une version antérieure de Carnet qui synchronise le
même fichier WebDAV ignore ces données et peut les effacer lors d'une fusion :
mettre à jour toutes les machines.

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
