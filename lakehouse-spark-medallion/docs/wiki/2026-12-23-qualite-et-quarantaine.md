# Jour 34 (2026-12-23) : couche argent, règles de qualité et quarantaine

## Ce qui a été construit

- `src/lakehouse/quality.py` : des règles de qualité nommées, chacune avec un
  niveau.
  - `Rule(name, level, description, check)` : `check()` construit la condition
    Spark d'une ligne **correcte**.
  - Niveau `rejet` : la ligne n'entre pas en argent, elle part en quarantaine.
    Niveau `alerte` : la ligne reste en argent, on compte seulement combien de
    lignes violent la règle.
  - `violated(rules)` : colonne tableau avec le nom des règles violées
    (`array_compact(array(when(...)))`, tableau vide si tout va bien).
  - `apply_rules(df, rules)` : rend `QualitySplit(valid, quarantine, counts)`.
    Les lignes en quarantaine gardent toutes leurs colonnes et reçoivent
    `_motifs`.
- `src/lakehouse/dedup.py` : `conflict_losers(df, keys)` rend les lignes
  écartées d'un conflit de clé (contenu différent de la ligne gardée), chaque
  contenu une seule fois ; leur nombre est égal à `key_conflicts`.
- `src/lakehouse/layers.py` : `quarantine_path(root, table)` donne
  `<lake>/quarantine/<table>`, hors des trois couches (une ligne rejetée ne
  « monte » pas vers l'or).
- `src/lakehouse/silver.py` : `build_silver` enchaîne maintenant typage,
  règles, dédoublonnage des lignes correctes, puis deux écritures : `silver/`
  et `quarantine/` (motif `conflit_de_cle` pour les lignes écartées).
  `SilverResult` porte `quarantined` et `rule_counts`.
- `make silver` affiche « quarantaine : n ligne(s) » et une ligne par règle.

Règles en place :

| table | règle | niveau | condition d'une ligne correcte |
|---|---|---|---|
| toutes | `cle_manquante` | rejet | toutes les colonnes de la clé renseignées |
| `caracteristiques` | `date_invalide` | rejet | `date_accident` lisible (pas de 30 février) |
| `caracteristiques` | `annee_incoherente` | rejet | `an` égal à l'année du fichier |
| `caracteristiques` | `heure_illisible` | rejet | `hrmn` vide ou converti en heure et minute |
| `caracteristiques` | `latitude_hors_bornes` | rejet | `lat` entre -90 et 90 |
| `caracteristiques` | `longitude_hors_bornes` | rejet | `long` entre -180 et 180 |
| `lieux` | `nbv_negatif` | rejet | `nbv` positif ou nul |
| `lieux` | `vma_inhabituelle` | alerte | `vma` entre 10 et 130 km/h |
| `vehicules` | `occutc_negatif` | rejet | `occutc` positif ou nul |
| `usagers` | `gravite_inconnue` | rejet | `grav` parmi 1, 2, 3, 4 |
| `usagers` | `sexe_inconnu` | rejet | `sexe` parmi 1, 2 |
| `usagers` | `naissance_inhabituelle` | alerte | `an_nais` entre 1900 et l'année du fichier |
| (dédoublonnage) | `conflit_de_cle` | rejet | ligne écartée d'un conflit, gardée pour examen |

## Pourquoi

- **Ne rien perdre en silence** : avant ce jour, une ligne fausse restait en
  argent (date NULL) et une ligne écartée d'un conflit disparaissait. La
  quarantaine garde la ligne et la raison ; on peut la corriger à la source et
  relancer.
- **Rejet ou alerte** : une vitesse de 300 km/h est suspecte mais l'accident
  a bien eu lieu ; le retirer fausserait les comptes de la couche or. Une ligne
  sans clé, elle, ne peut être reliée à rien.
- **NULL n'est pas une erreur** : `-1` (« non renseigné ») est devenu NULL au
  jour 32. Une règle de bornes ne doit pas envoyer ces lignes en quarantaine.
  `violated` utilise `coalesce(condition, True)`. Erreur provoquée : en
  écrivant `when(condition, None).otherwise(nom)`, le test
  `test_missing_optional_values_are_not_errors` échoue.
- **Quarantaine avant le dédoublonnage** : une ligne sans clé n'a pas de
  groupe ; une ligne fausse ne doit pas « gagner » un conflit contre une
  ligne correcte.
- **Vider les partitions avant de les réécrire** : l'écrasement dynamique ne
  remplace que les partitions qui reçoivent des lignes. Si une année n'a plus
  aucune ligne en quarantaine après correction, l'ancienne partition restait.
  `clear_partitions` la supprime d'abord. Erreur provoquée : sans cet appel,
  `test_rebuilding_a_year_replaces_its_old_quarantine` échoue.
- **Garder la table typée en mémoire** (`persist`) : les règles, le bilan et
  les deux écritures relisent la même table.

## Vérifications faites

- 8 tests dans `tests/test_quality.py`, 1 dans `test_dedup.py`, 1 dans
  `test_layers.py`, 2 nouveaux et 3 adaptés dans `test_silver.py` (la ligne du
  30 février part maintenant en quarantaine), un contrôle de plus dans
  `test_silver_script.py` : **111 tests réussis**, Ruff sans erreur.
- Erreurs provoquées, vues en échec puis annulées : NULL traité comme erreur
  (1 test), `grav > 0` au lieu de la liste des codes (1), partitions non
  vidées (1), lignes écartées non dédoublonnées entre elles (1).
- Mesure **synthétique**, `caracteristiques`, 125 000 lignes avec 1 250 dates
  impossibles, 500 heures illisibles, 250 années incohérentes et 125
  latitudes hors bornes injectées : chaque règle compte exactement ses lignes,
  2 125 lignes en quarantaine et 122 875 en argent (relues par Spark).
  Durée de `make silver`, démarrage de Spark compris, 2 cœurs :

  | version | durée |
  |---|---|
  | jour 33 (sans règles), même fichier | 16,3 à 17,3 s |
  | jour 34 sans cache | 32,8 à 32,9 s |
  | jour 34 avec `persist` | 22,2 à 25,1 s |

  Les règles et la seconde écriture coûtent donc encore environ 6 à 8 s sur
  ce fichier. À refaire sur les vrais fichiers.

## Sources

- `array_compact` : documentation PySpark 4.3.0,
  <https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/api/pyspark.sql.functions.array_compact.html>
  (« removes null values from the array », ajoutée en 3.4.0, aussi lu dans la
  docstring installée).
- Liste des fonctions (dont `when`) : <https://spark.apache.org/docs/latest/api/python/reference/pyspark.sql/functions.html>.
- `DataFrame.persist` : docstring de PySpark 4.3.0 installé (niveau par défaut
  `MEMORY_AND_DISK_DESER`) ; page en ligne non ouverte ce jour-là.
- Codes `grav`, `sexe` et sens de `-1` : description ONISR des bases BAAC
  (voir la page du jour 32).

## Limites

- Les règles et leurs seuils sont des choix du projet, pas une norme
  officielle. Les seuils d'alerte (10 à 130 km/h, naissance après 1900) sont
  **à revoir** sur les vrais fichiers. Bornes de coordonnées très larges : un
  point en mer ou hors de France n'est pas détecté.
- `annee_incoherente` suppose que `an` est écrit sur 4 chiffres dans les
  fichiers 2019 et suivants : **à confirmer**.
- `clear_partitions` supprime des dossiers locaux avec `shutil` : ne marche
  pas sur un stockage objet (S3, ADLS). Si l'écriture échoue juste après,
  l'année est absente de l'argent jusqu'au prochain lancement (bronze reste
  intacte, donc on peut reconstruire). Delta Lake (jour 36) remplacera cela
  par une écriture atomique.
- L'empreinte `_source_sha1` n'est pas encore comparée au manifeste : reporté
  au jour 36 avec Delta.
- Aucune règle entre tables (un véhicule dont l'accident n'existe pas) :
  prévu avec la couche or.
- Vrais fichiers BAAC toujours **à télécharger par Francisca**.
