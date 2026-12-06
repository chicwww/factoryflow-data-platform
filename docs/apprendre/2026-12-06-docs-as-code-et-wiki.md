# Fiche : la documentation comme du code, publiée par la CI

## Le concept en une phrase

On écrit la documentation **dans le dépôt**, à côté du code, et un
workflow la **publie automatiquement** ailleurs (ici le wiki GitHub) : on
appelle ça « docs as code ».

## 1. Pourquoi ne pas écrire directement dans le wiki ?

- Le wiki se modifie dans le navigateur, sans revue ni test.
- Dans le dépôt, une page de doc suit le même chemin que le code :
  commit, historique, CI. Si un lien est cassé, un test échoue.
- Le wiki devient une **copie générée**. Si quelqu'un le modifie à la main,
  la prochaine publication écrase la modification ; le pied de page de
  chaque page le dit.

## 2. Ce que fait chaque partie du code

- **`rewrite_link`** (dans `src/factoryflow/wiki.py`) : regarde une cible
  de lien et décide ce qu'elle devient.
  - `https://…` ou `#ancre` : on ne touche à rien.
  - une autre page de `docs/wiki/` : on garde juste son nom (le wiki trouve
    la page tout seul).
  - un autre fichier du dépôt : lien absolu vers GitHub ; `raw` pour une
    image (on veut le fichier lui-même), `blob` pour un texte (on veut la
    page qui l'affiche).
  - `posixpath.normpath` calcule le chemin réel : `docs/wiki/../img/a.png`
    devient `docs/img/a.png`. S'il commence par `../`, le lien sort du
    dépôt : erreur.
- **`convert`** : applique `rewrite_link` à tous les liens d'une page avec
  une expression régulière, puis ajoute le pied de page.
- **`build`** : renvoie un dictionnaire `{nom de fichier: contenu}` avec
  toutes les pages, plus `Home.md` (accueil) et `_Sidebar.md` (barre
  latérale). Rien n'est écrit sur le disque : c'est facile à tester.
- **`scripts/build_wiki.py`** : la seule partie qui écrit des fichiers.
  Elle supprime d'abord les anciens `.md`, pour qu'une page supprimée du
  dépôt disparaisse aussi du wiki.
- **`.github/workflows/wiki.yml`** :
  - `on: push` avec `paths:` : ne tourne que si la doc ou le générateur
    change.
  - `permissions: contents: write` : donne au jeton automatique le droit
    d'écrire, ici dans le dépôt du wiki.
  - `concurrency` : deux publications ne peuvent pas pousser en même temps.
  - `git diff --cached --quiet` : vrai s'il n'y a rien à valider ; dans ce
    cas on s'arrête sans créer de commit vide.

## 3. Pourquoi c'est dans un portfolio de data engineer

Une plateforme de données sert à d'autres personnes : il faut qu'elles
comprennent les tables, les choix et les limites. Montrer que la doc est
versionnée, testée et publiée automatiquement prouve qu'on pense à
l'exploitation, pas seulement au code. C'est la même idée que le
dictionnaire de données généré depuis dbt (jour 12).

## 4. Le piège rencontré

Le workflow a échoué à sa première exécution : GitHub ne crée le dépôt git
du wiki qu'après une **première page créée à la main**. Plutôt que de
cacher l'échec, le job affiche un message qui dit quoi faire. Leçon :
quand une étape dépend d'une action manuelle, on la rend visible et
explicite.

## Question d'entretien

**« Comment gardez-vous la documentation à jour dans vos projets ? »**

Réponse type : « Je l'écris dans le dépôt, en Markdown, à côté du code.
Une partie est générée : le dictionnaire de données vient des métadonnées
dbt, et la CI vérifie qu'il n'est pas périmé. Une autre partie est publiée
automatiquement dans le wiki GitHub par un workflow GitHub Actions : un
petit script Python réécrit les liens relatifs en liens absolus, des tests
vérifient qu'aucun lien n'est cassé, et le job ne pousse que s'il y a un
changement. Le wiki n'est jamais modifié à la main : la source reste le
dépôt. »

**Question de relance possible :** « Pourquoi ne pas utiliser une action
toute faite ? » Réponse : « On peut, c'est une option raisonnable. J'ai
préféré un script court et testé, parce que le job a un jeton avec un droit
d'écriture : moins il exécute de code externe, mieux c'est. »
