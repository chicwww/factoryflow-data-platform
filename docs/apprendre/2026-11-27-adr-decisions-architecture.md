# Fiche d'apprentissage : les ADR (Architecture Decision Records)

## Le concept en une phrase

Un ADR est une note courte qui garde la trace d'une décision technique :
le problème, les options, le choix et ses conséquences. On l'écrit pour soi
dans six mois, et pour la personne qui reprendra le projet.

## Structure d'un ADR (celle du dépôt)

| Section | À quoi elle sert |
|---|---|
| Status | Accepté, remplacé, abandonné… et quand. |
| Context | Le problème à résoudre, sans parler encore de la solution. |
| Options considered | Au moins deux options réelles, avec leur intérêt. |
| Decision | Le choix, en une ou deux phrases. |
| Reasons / Consequences | Pourquoi, et ce qu'on accepte de perdre. |
| Sources | La documentation officielle qui appuie les faits techniques. |

## Les deux décisions du jour, expliquées simplement

**ADR 0002 — PostgreSQL plutôt que SQLite.**
L'ingestion doit pouvoir être relancée sans créer de doublons. PostgreSQL le
garantit avec `ON CONFLICT DO NOTHING` : si la clé primaire existe déjà, la
ligne est ignorée. Il vérifie aussi toujours les clés étrangères et la règle
« quantité > 0 ». SQLite sait faire beaucoup de choses, mais ses clés
étrangères sont désactivées par défaut : un oubli et des lignes orphelines
passent sans erreur. Le prix à payer : lancer un conteneur Docker.

**ADR 0003 — d'abord la statistique, ensuite le modèle.**
Pour chaque machine, on calcule la moyenne et l'écart-type de la production
des *autres* jours (méthode « leave-one-out »), puis un z-score : de combien
d'écarts-types ce jour s'éloigne de l'habitude. Au-delà de 2,5, le jour est
signalé. IsolationForest vient ensuite comme second avis, seulement s'il y a
au moins 20 jours-machines, parce qu'en dessous ses scores n'ont pas de sens.

## Pourquoi c'est dans un portfolio de data engineer

Un data engineer choisit des outils en permanence. Savoir dire « j'ai choisi
X, j'ai écarté Y pour telle raison, et j'accepte tel inconvénient » est
exactement ce qu'on attend en entretien et en soutenance d'école d'ingénieurs.

## Questions d'entretien et réponses types

**« Pourquoi ne pas avoir utilisé directement un modèle de machine learning
pour détecter les anomalies ? »**
« Je n'ai pas de données étiquetées, donc je ne peux pas valider un modèle.
J'ai d'abord mis une baseline statistique que je peux expliquer en une phrase,
puis IsolationForest comme second signal. Les deux servent à orienter un
regard humain, pas à rendre un verdict. »

**« Qu'est-ce que l'idempotence et comment l'avez-vous garantie ? »**
« Relancer le même traitement donne le même résultat, sans doublon. Chaque
table brute a une clé primaire et l'insertion utilise
`ON CONFLICT DO NOTHING`. Un test automatique ingère deux fois le même fichier
et vérifie que les comptages ne changent pas ; ce test tourne aussi en CI. »

## À retenir

- Un ADR = contexte, options, décision, conséquences, sources.
- Écrire les inconvénients acceptés rend l'ADR crédible.
- Ne jamais affirmer une mesure qu'on n'a pas faite.
