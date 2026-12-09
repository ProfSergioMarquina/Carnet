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
déposer le fichier **avec le dossier `vendor/`** sur un serveur web ou WebDAV.
L'application ne fait aucune requête vers Internet : seule la synchronisation
WebDAV, si vous la configurez, contacte votre serveur.

Pour la synchronisation, le serveur WebDAV doit autoriser le CORS
(`GET, HEAD, PUT, PROPFIND, OPTIONS`) et exposer `ETag` et `Last-Modified` ;
des exemples Nginx, Apache et Caddy se trouvent dans la fenêtre des paramètres
WebDAV.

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
