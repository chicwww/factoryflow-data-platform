# Fiche : l'architecture médaillon (bronze, argent, or)

## Le concept en deux phrases

Un lakehouse range les données en couches de qualité croissante. La couche
**bronze** garde la donnée telle qu'elle est arrivée, la couche **argent**
la rend propre et fiable, la couche **or** la résume pour répondre à des
questions métier.

Image simple : bronze = le colis reçu, jamais ouvert ni modifié ; argent =
le contenu trié et vérifié ; or = le rapport qu'on montre.

## Pourquoi trois couches plutôt qu'une seule table propre

- **Rejouer** : si une règle de nettoyage était fausse, on recalcule l'argent
  depuis le bronze sans retélécharger la source (qui a peut-être changé).
- **Tracer** : on peut toujours montrer d'où vient une ligne de l'or.
- **Séparer les rôles** : l'ingestion, la qualité et les agrégats sont trois
  étapes qu'on teste séparément.

## Ce que fait le code du jour

Fichier `src/lakehouse/layers.py` :

| Élément | Rôle |
|---|---|
| `LAYERS` | les trois couches, dans l'ordre du flux |
| `check_layer` | refuse une couche qui n'existe pas (`"platinum"`, `"Bronze"`) |
| `check_table_name` | refuse un nom dangereux comme `../secret`, qui sortirait du dossier |
| `table_path` | construit `<racine>/<couche>/<table>` : la seule règle de rangement |
| `next_layer` | dit quelle couche vient après (`bronze` donne `silver`, `gold` donne `None`) |

Pourquoi une fonction pour un simple chemin ? Parce que si chaque job écrit
son chemin à la main, une faute de frappe (`slver`) crée une couche fantôme
sans erreur. Avec une seule fonction testée, l'erreur apparaît tout de suite.

Les tests (`tests/test_layers.py`) vérifient les cas normaux et les cas
refusés. Ils n'ont pas besoin de Spark, donc ils durent quelques millisecondes.

## Pourquoi c'est dans un portfolio de data engineer

L'architecture médaillon est le vocabulaire commun des plateformes
lakehouse (Spark, Delta Lake). La connaître montre qu'on pense à la
reprise sur erreur et à la traçabilité, pas seulement au résultat final.

## Question d'entretien et réponse type

**« Pourquoi garder une couche bronze si on a déjà la source ? »**

> La source peut changer ou disparaître : un fichier ouvert est souvent
> remplacé chaque mois. Le bronze est ma copie fidèle et datée. Si je trouve
> un bug dans le nettoyage, je recalcule l'argent et l'or depuis le bronze,
> sans dépendre de la source. Le bronze me sert aussi de preuve pour
> expliquer d'où vient un chiffre.

**Question piège : « La couche argent, c'est juste supprimer les lignes fausses ? »**

> Non. On type les colonnes, on dédoublonne, et les lignes invalides vont
> en quarantaine au lieu d'être supprimées, pour pouvoir les compter et
> les corriger. Supprimer en silence, c'est perdre de l'information.

## À retenir

- bronze = brut et daté, argent = propre et typé, or = agrégé.
- Une seule fonction pour les chemins, testée, plutôt que des chaînes
  dispersées.
