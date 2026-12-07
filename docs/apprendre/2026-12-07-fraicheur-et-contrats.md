# Fiche : fraîcheur des sources et contrats de données

## Le concept en une phrase

Une donnée peut être **juste mais vieille** (problème de fraîcheur) ou
**récente mais mal formée** (problème de contrat) : on surveille les deux,
la fraîcheur à l'entrée du pipeline, le contrat à sa sortie.

## 1. La fraîcheur (freshness)

Question posée : « quand la dernière ligne est-elle arrivée ? »

```yaml
sources:
  - name: raw
    config:
      loaded_at_field: ingested_at          # colonne qui date l'arrivée
      freshness:
        warn_after: {count: 26, period: hour}
        error_after: {count: 48, period: hour}
```

- `loaded_at_field` : dbt calcule `max(ingested_at)` puis l'écart avec
  l'heure actuelle.
- `warn_after` : au-delà, dbt affiche `WARN` mais **réussit** (code 0).
- `error_after` : au-delà, dbt affiche `ERROR STALE` et **échoue**
  (code 1). Dans la CI, c'est ce qui arrête la suite.
- `freshness: null` sur une table : pas de contrôle (référentiel chargé une
  fois, quarantaine qui reste vide quand tout va bien).
- Attention : une table **vide** est considérée comme périmée. C'est pour
  cela que les scores d'anomalies sont contrôlés seulement après la
  notation.

Pourquoi `ingested_at` et pas la date de l'événement ? La date de
l'événement dit quand la machine a produit ; `ingested_at` dit quand
**notre pipeline** a reçu la ligne. C'est le pipeline qu'on surveille.

## 2. Le contrat (contract)

Question posée : « la table que je livre a-t-elle exactement la forme
promise ? »

```yaml
  - name: mart_production_daily
    config:
      contract:
        enforced: true
    constraints:
      - type: primary_key
        columns: [production_day_id]
      - type: check
        expression: "defect_rate >= 0 and defect_rate <= 1"
    columns:
      - name: production_day_id
        data_type: text
```

- `enforced: true` : dbt compare les colonnes produites par le SQL avec
  celles du YAML (nom, type, nombre). Une différence → échec avant
  d'écrire.
- `data_type` : obligatoire sur **chaque** colonne dès qu'il y a un
  contrat.
- `primary_key` : PostgreSQL refuse les doublons et les valeurs nulles sur
  la clé.
- `check` : PostgreSQL refuse toute ligne où l'expression est fausse (une
  valeur nulle passe, ce qui est voulu : pas de contrôle = pas de taux).

Le point clé : dbt crée d'abord une table temporaire avec ces contraintes,
y insère les lignes, puis la renomme. Si l'insertion échoue, **l'ancienne
table reste en place**. Le tableau de bord continue d'afficher des chiffres
d'hier, justes, au lieu de chiffres faux.

## 3. Ce que fait chaque partie du code

| Fichier | Rôle |
| --- | --- |
| `_factoryflow__sources.yml` | seuils de fraîcheur, exclusions par table |
| `_factoryflow__marts_models.yml` | contrat, types, clés primaires, `check` |
| `.github/workflows/ci.yml` | `dbt source freshness` avant le build, puis après la notation |
| `Makefile` (`dbt-build`) | les mêmes étapes en local |
| `tests/test_dbt_contracts.py` | vérifie que personne ne retire un contrat ou un seuil par erreur |

## 4. Pourquoi c'est dans un portfolio de data engineer

Un analyste vérifie ses chiffres une fois. Un data engineer construit un
système qui **refuse tout seul** de publier des données fausses ou
périmées, tous les jours, sans personne pour regarder. Fraîcheur et
contrats sont deux briques de ce qu'on appelle l'observabilité des données
et les « data contracts ».

## 5. Questions d'entretien

**« Quelle différence entre un test dbt et un contrat dbt ? »**
Réponse type : un test s'exécute après la construction de la table et
signale un problème ; la table fautive est déjà en place. Un contrat est
vérifié pendant la construction : les types sont comparés avant, les
contraintes sont appliquées par la base pendant l'insertion, et en cas
d'échec l'ancienne table reste. Les deux se complètent : le contrat
protège l'interface, les tests vérifient des règles métier plus riches
(par exemple qu'un total correspond à un autre mart).

**« Votre pipeline est vert, mais les données sont fausses pour
l'utilisateur. Que regardez-vous ? »**
Réponse type : d'abord la fraîcheur, car un pipeline peut réussir sans
avoir reçu de nouvelles données. Ici `dbt source freshness` compare
`max(ingested_at)` à l'heure actuelle, avertit au-delà de 26 h et arrête
la CI au-delà de 48 h. Ensuite les volumes et les rejets (mart de santé de
l'ingestion), puis les tests métier.

**« Pourquoi deux seuils, avertissement et erreur ? »**
Réponse type : un retard de quelques heures arrive (lot en retard) et ne
doit pas tout bloquer ; il doit être vu. Deux lots manqués, c'est une
panne : il faut arrêter et prévenir.

## 6. À retenir

- Fraîcheur = âge de la dernière ligne ; contrat = forme de la table.
- `warn` laisse passer, `error` arrête.
- Une table vide est « périmée » pour dbt.
- Un contrat protège les utilisateurs en gardant l'ancienne table si la
  nouvelle est fausse.
