# Publication automatique de docs/wiki dans le wiki GitHub

Jour 17 de la feuille de route (fait le 2026-12-06). Fin de la phase 7
(documentation et CI).

## Ce qui a été construit

- **`src/factoryflow/wiki.py`** : transforme chaque page de `docs/wiki/` en
  page de wiki.
  - Un lien relatif vers le dépôt (`../architecture.md`) devient un lien
    absolu vers GitHub (`…/blob/<commit>/docs/architecture.md`) ; une image
    (`../img/x.png`) devient un lien `…/raw/<commit>/docs/img/x.png`.
  - Un lien vers une autre page de `docs/wiki/` devient le nom de la page,
    que le wiki sait résoudre.
  - Un lien qui sortirait du dépôt est refusé (erreur).
  - Chaque page reçoit un pied de page qui renvoie vers son fichier source.
  - Une page d'accueil `Home.md` et une barre latérale `_Sidebar.md` listent
    les pages, de la plus récente à la plus ancienne.
- **`scripts/build_wiki.py`** : écrit ces fichiers dans le dossier du wiki
  cloné, après avoir supprimé les anciens `.md` (une page retirée de
  `docs/wiki/` disparaît aussi du wiki ; le dossier `.git` est conservé).
- **`.github/workflows/wiki.yml`** : à chaque push sur `main` qui touche
  `docs/wiki/` ou le générateur, le job clone `<dépôt>.wiki.git` avec le
  jeton du workflow (`permissions: contents: write`), régénère les pages et
  ne pousse que si quelque chose a changé. Un groupe `concurrency` empêche
  deux publications simultanées. Le workflow peut aussi être lancé à la main
  (`workflow_dispatch`).
- **`make wiki-preview`** : produit les mêmes pages en local dans
  `.wiki-preview/` (ignoré par git).
- **8 tests** dans `tests/test_build_wiki.py`, dont deux sur les vraies
  pages : après conversion, aucun lien relatif ne reste, et chaque fichier
  du dépôt cité par un lien existe.

## Pourquoi

- **Une seule source de vérité.** La documentation est écrite et relue dans
  le dépôt, avec le code (revue, historique, CI). Le wiki n'est qu'une
  vitrine générée ; le pied de page rappelle de ne pas le modifier à la main.
- **Les liens ne se cassent pas.** Les liens sont figés sur le commit
  publié (`github.sha`) : une image renommée plus tard ne casse pas
  l'ancienne page.
- **Un générateur maison plutôt qu'une action tierce.** Le module fait
  moins de 100 lignes, il est testé, et le workflow n'exécute aucun code
  externe avec un jeton en écriture, à part `actions/checkout` et
  `actions/setup-python`.

## Vérifications faites le 2026-12-06

- 8 tests du générateur réussis ; suite complète : 49 tests réussis,
  3 ignorés, contre un PostgreSQL 16 local.
- Ruff 0.9.4 (version de la CI) : aucune erreur, format conforme.
- `actionlint` 1.7.12 (avec `shellcheck`) : aucune erreur sur les deux
  workflows.
- CI (lint, tests, dbt, airflow) : run n° 18 vert sur le commit du
  workflow.
- `make wiki-preview` : 12 fichiers générés (10 pages, accueil, barre
  latérale).
- Première exécution du workflow Wiki (run n° 1) : **échec attendu** à
  l'étape « Cloner le wiki », avec le message « Wiki non initialisé ».
  Le dépôt git du wiki n'existe pas encore (voir limites).

## Limites

- **Le wiki doit être initialisé à la main une fois.** GitHub ne crée le
  dépôt `.wiki.git` qu'après la première page créée dans l'onglet Wiki.
  Action à faire par Francisca : onglet Wiki du dépôt, « Create the first
  page », enregistrer ; puis relancer le workflow « Wiki » depuis l'onglet
  Actions. La première publication remplacera cette page.
- **Le droit de pousser dans le wiki avec le jeton du workflow** est
  documenté par l'action tierce citée plus bas, pas par une page de GitHub
  Docs : à confirmer à la première exécution réussie.
- Les fiches `docs/apprendre/` ne sont pas publiées : ce sont des notes
  d'apprentissage, elles restent dans le dépôt.
- Les titres viennent du premier titre `#` de chaque page ; une page sans
  titre prend son nom de fichier.

## Sources

- GitHub Docs, ajouter ou modifier des pages de wiki (clonage du
  `.wiki.git`, première page créée sur GitHub) :
  <https://docs.github.com/en/communities/documenting-your-project-with-wikis/adding-or-editing-wiki-pages>
- GitHub Docs, le `GITHUB_TOKEN` et la clé `permissions` :
  <https://docs.github.com/en/actions/tutorials/authenticate-with-github_token>
- Action `Andrew-Chen-Wang/github-wiki-action` (README : `contents: write`
  suffit pour pousser dans le `.wiki.git`, première page à créer à la
  main) : <https://github.com/Andrew-Chen-Wang/github-wiki-action>
- actionlint : <https://github.com/rhysd/actionlint>
- Intégration continue du projet : [page du 27 novembre](2026-11-27-integration-continue.md)
