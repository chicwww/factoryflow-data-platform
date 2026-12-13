# Fiche d'apprentissage : écrire un README qui convainc, et le tester

## Le concept en une phrase

Un bon README répond vite à **quel problème, comment c'est construit,
comment le lancer, qu'est-ce qui a été mesuré, qu'est-ce qui manque** ; et
un test automatique l'empêche de mentir quand le code change.

## Le plan du README, et pourquoi cet ordre

| Section | Question du lecteur | Ce qu'on y met |
|---|---|---|
| Résumé (2 paragraphes) | « C'est quoi ? » | ce que fait le pipeline, projet d'apprentissage, données synthétiques |
| Problem | « Pourquoi c'est difficile ? » | doublons, lignes invalides, données en retard, faux positifs |
| Architecture | « Comment c'est construit ? » | un diagramme, une ligne par composant, les ADR |
| Run it in one command | « Je peux l'essayer ? » | `make demo`, prérequis |
| Measured results | « Ça marche vraiment ? » | volumes, idempotence, tests, durée, tous mesurés |
| Quality and CI | « C'est fiable ? » | les cinq jobs et ce qu'ils vérifient |
| Limitations | « Est-ce honnête ? » | ce qui n'est pas fait ou pas prouvé |

Un recruteur lit souvent seulement le haut de la page : le résumé et le
diagramme doivent suffire à comprendre le projet.

## Ce que fait chaque partie du test `tests/test_readme.py`

- `section(markdown, titre)` : découpe le texte et renvoie ce qui se trouve
  sous `## titre`, jusqu'au titre suivant. Une expression régulière avec
  `re.M` (`^` = début de ligne) et `re.S` (`.` traverse les retours à la
  ligne).
- `relative_links()` : récupère les cibles `](...)` qui ne sont pas des
  adresses web ; le test vérifie que chaque fichier existe.
- `MAKE_RE` : trouve les `make demo`, `make test`… écrits dans le README ;
  `make_targets()` lit les cibles du `Makefile`. Une commande documentée qui
  n'existe pas fait échouer le test.
- `pinned_versions()` : lit les lignes `paquet==version` des fichiers
  requirements ; le tableau « Stack » doit donner exactement les mêmes.
- Le dernier test extrait tous les nombres de « Measured results » et les
  cherche dans `docs/results.md`. Si on écrit « 16,4 s » alors que la mesure
  dit 16,0 s, le test échoue.
- `@pytest.mark.parametrize` : un test par lien ou par cible, pour que le
  message d'échec dise lequel est faux.

## Pourquoi c'est dans un portfolio de data engineer

Une plateforme de données sert à d'autres personnes : elles doivent pouvoir
la comprendre et la lancer sans l'auteur. Le README est la « documentation
d'entrée ». Le tester relève de la même idée que les tests dbt : on ne fait
pas confiance à un texte ou à une table, on vérifie automatiquement. Cela
s'appelle souvent **docs as code** : la documentation vit dans le dépôt, est
relue comme du code et contrôlée par la CI.

## Questions d'entretien et réponses types

**« Présentez votre projet en deux minutes. »**
Réponse type : « C'est un pipeline batch sur des données d'usine
synthétiques. Les fichiers arrivent avec des doublons et des lignes
invalides. L'ingestion en PostgreSQL est idempotente : relancer ne duplique
rien, et les lignes invalides vont en quarantaine avec leur motif. dbt
construit sept tables finales avec des tests et des contrats, Airflow
enchaîne neuf tâches, une détection d'anomalies commence par une méthode
statistique simple, et un tableau de bord Streamlit lit seulement les tables
finales. Tout se lance avec `make demo`, et la CI rejoue les mêmes étapes à
chaque push. Sur l'échantillon, 290 lignes de production sont chargées sur
305, 5 doublons écartés et 10 lignes en quarantaine. »

**« Comment savez-vous que votre documentation est à jour ? »**
Réponse type : « Une partie est générée (le dictionnaire de données vient
des artefacts dbt) et une partie est testée : le diagramme est comparé au
schéma SQL, les ADR sont vérifiés, et le README est contrôlé (liens,
commandes, versions, chiffres repris de la page de résultats). Si le code
change sans la doc, la CI échoue. »

**« Quelle est la principale limite de votre projet ? »**
Réponse type : « Le volume : trois jours et cinq machines. Les durées
mesurées disent surtout que dbt met environ dix secondes à démarrer. Pour le
passage à l'échelle, mon projet suivant utilise Spark. La détection
d'anomalies n'est pas validée sur de vrais incidents. »

## À retenir

- Un README = problème, architecture, une commande, résultats mesurés,
  limites.
- Aucun chiffre sans mesure écrite ailleurs (ici `docs/results.md`).
- Les limites montrent qu'on sait ce qu'on n'a pas prouvé : c'est un point
  fort, pas une faiblesse.
- Une documentation testée ne dérive pas en silence.
