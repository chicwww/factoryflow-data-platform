# Diagrammes d'architecture en Mermaid

Jour 9 de la feuille de route (2026-11-28).

## Ce qui a été construit

Dans [`docs/architecture.md`](../architecture.md), le schéma en caractères
ASCII a été remplacé par trois diagrammes Mermaid, que GitHub affiche
directement dans la page :

1. **Flux de données** : générateur synthétique → fichiers CSV → ingestion
   Python → schéma `raw` de PostgreSQL (tables brutes et `quarantine`) →
   dbt (staging et intermediate en vues, marts en tables) → scoring
   (z-score puis IsolationForest) → `raw.anomaly_scores`. Le tableau de bord
   Streamlit, pas encore construit, est dessiné en pointillés.
2. **Orchestration** : l'ordre des six tâches du DAG Airflow
   `factoryflow_pipeline`, recopié du fichier du DAG ; `publish_results`,
   qui n'est encore qu'un message de journal, est en pointillés.
3. **Modèle physique** : un diagramme entité-relation des six tables du
   schéma `raw`, avec clés primaires, clés étrangères et cardinalités.

Un nouveau test, `tests/test_architecture_doc.py`, lit `schema.sql` et le
diagramme entité-relation comme du texte et vérifie qu'ils contiennent les
mêmes tables et les mêmes colonnes.

## Pourquoi

- Un diagramme en texte est versionné avec le code : il apparaît dans les
  diffs et se relit en pull request, contrairement à une image exportée.
- Distinguer ce qui existe (trait plein) de ce qui est prévu (pointillés)
  évite de présenter le projet comme plus avancé qu'il ne l'est.
- Le test empêche la documentation de dériver : si une colonne est ajoutée
  au schéma SQL sans mise à jour du diagramme, la CI échoue.

## Vérifications faites

- Les trois diagrammes ont été rendus en image avec
  `@mermaid-js/mermaid-cli` 11.16.0 dans la session : aucune erreur de syntaxe.
- `ruff check` et `ruff format --check` : aucune erreur.
- `pytest` avec PostgreSQL 16 local : 26 tests réussis, 1 ignoré (le test de
  scoring qui demande d'avoir lancé `dbt run` avant).
- Test de dérive : en supprimant volontairement la colonne `scored_at` du
  diagramme, `test_diagram_has_the_same_columns_as_schema_sql` échoue bien.

## Limites

- Le test ne vérifie que les noms de tables et de colonnes, pas les types ni
  les relations.
- Les diagrammes de flux et du DAG ne sont pas testés : ils doivent être mis à
  jour à la main (le test d'import du DAG est prévu au jour 11).
- GitHub utilise sa propre version de Mermaid, qui peut différer de celle de
  mermaid-cli ; seule une syntaxe de base a été utilisée pour limiter ce
  risque. Rendu sur GitHub : à confirmer en ouvrant la page.

## Sources

- [Creating diagrams — GitHub Docs](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams)
- [Flowcharts — Mermaid](https://mermaid.js.org/syntax/flowchart.html)
- [Entity Relationship Diagrams — Mermaid](https://mermaid.js.org/syntax/entityRelationshipDiagram.html)
