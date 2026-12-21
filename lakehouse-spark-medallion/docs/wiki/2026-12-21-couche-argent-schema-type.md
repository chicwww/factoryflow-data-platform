# Jour 32 (2026-12-21) : couche argent, schéma typé et nettoyage

## Ce qui a été construit

- `src/lakehouse/silver.py` : passage de la couche bronze (tout en texte) à
  la couche argent (colonnes typées) pour les quatre tables BAAC.
  - `SILVER_COLUMNS` : pour chaque table, la liste des colonnes attendues et
    leur type argent, dans l'ordre de la description ONISR. Quatre types :

    | type | conversion | exemples |
    |---|---|---|
    | `text` | espaces retirés, chaîne vide en NULL | `num_acc`, `dep`, `com`, `adr`, `id_vehicule`, `actp` |
    | `code` | `try_cast("int")`, puis `-1` en NULL (`-1` et `0` pour `trajet`) | `lum`, `atm`, `catv`, `grav` |
    | `int` | `try_cast("int")` | `jour`, `mois`, `an`, `nbv`, `vma`, `an_nais` |
    | `decimal` | virgule remplacée par un point, puis `try_cast("double")` | `lat`, `long`, `lartpc`, `larrout` |

  - Noms en minuscules (`Num_Acc` devient `num_acc`, `An_nais` devient
    `an_nais`) : la description ONISR elle-même écrit `Num_Veh` dans une table
    et `num_Veh` dans l'autre.
  - Table `caracteristiques` : trois colonnes ajoutées, `date_accident`
    (`try_to_date` sur `an-mois-jour`), `heure` et `minute` (lues dans
    `hrmn`, NULL si l'heure n'est pas entre 0 et 23 ou les minutes entre 0
    et 59).
  - `cast_failures` compte, par colonne, les valeurs **non vides** que la
    conversion a rendues NULL (`x`, `N/A`, `4,5` attendu entier). Un `-1`
    volontaire n'est pas compté.
  - `missing_columns` et `to_silver` refusent une table bronze à laquelle il
    manque une colonne attendue (message qui nomme la colonne).
  - `build_silver` lit `bronze/<table>`, écrit `silver/<table>` en Parquet
    partitionné par `annee` (écrasement dynamique, comme en bronze) et rend
    le nombre de lignes écrites et les échecs de conversion.
  - Les colonnes de traçabilité `_ingested_at`, `_source_file`,
    `_source_sha1` et la partition `annee` sont gardées.
- `scripts/build_silver.py` et `make silver` (`--tables`, `--years`) :
  une ligne `OK` par table, puis une ligne par colonne qui a des valeurs
  illisibles ; code 1 si une table bronze manque.
- 14 nouveaux tests (`test_silver.py`, `test_silver_script.py`) : 87 tests
  réussis au total, Ruff sans erreur.

## Pourquoi ces choix

- **`try_cast` et pas `cast`.** Vérifié dans la session avec PySpark 4.3.0 :
  `spark.sql.ansi.enabled` vaut `true` par défaut, et `cast("int")` sur la
  valeur `x` arrête le job avec `CAST_INVALID_INPUT`. Sur sept ans de
  fichiers saisis à la main, une seule valeur bizarre bloquerait tout.
  `try_cast` rend NULL et on **compte** ces NULL : rien n'est perdu en
  silence, et le jour 34 (quarantaine) pourra isoler les lignes concernées.
- **Codes géographiques en texte.** `dep` vaut `2A` ou `2B` pour la Corse et
  `com` est « le code INSEE du département suivi par 3 chiffres » (ONISR) :
  en entier, `01001` deviendrait `1001` et `2A004` serait illisible.
- **Identifiants en texte.** `num_acc`, `id_vehicule` et `id_usager` servent
  à joindre les tables, pas à calculer. Les garder en texte évite toute
  perte (zéros, espaces internes).
- **`actp` en texte.** C'est un code, mais il peut contenir des lettres
  (à confirmer sur les vrais fichiers) ; une conversion en entier les ferait
  disparaître.
- **`-1` en NULL.** La description ONISR code « non renseigné » par `-1`
  pour une vingtaine de variables ; laissé tel quel, `-1` fausserait une
  moyenne ou un comptage par modalité.
- **Date impossible en NULL.** `try_to_date` rend NULL pour un 30 février
  (vérifié), au lieu de lever une erreur ou de glisser au 2 mars.

## Tests vus en échec

Trois erreurs ont été provoquées dans le code, puis annulées :

| erreur provoquée | tests en échec |
|---|---|
| `cast` au lieu de `try_cast` pour les codes | 7 sur 13 (le job s'arrête sur la valeur `x`) |
| plus de conversion de `-1` en NULL | 1 (`test_minus_one_and_blanks_become_null_and_text_is_trimmed`) |
| plus de remplacement de la virgule décimale | 4 (`lat` reste NULL, échecs mal comptés) |

## Mesure

Table `caracteristiques` **synthétique** de 125 000 lignes, une valeur
illisible sur 1 000 dans `lum` : bronze en 7,8 s, puis `make silver` en
13,0 s, 13,0 s et 12,5 s sur trois lancements (démarrage de Spark compris,
poste de développement automatisé). Les 125 valeurs illisibles sont
comptées. Ce n'est pas une mesure sur les vrais fichiers.

## Sources

- ONISR, « Description des bases de données annuelles des accidents
  corporels de la circulation routière, années de 2005 à 2023 », édition du
  23 oct. 2024 (liste et sens des variables, codes `-1`, `dep` et `com`) :
  <https://www.onisr.securite-routiere.gouv.fr/sites/default/files/2024-10/Description%20des%20bases%20de%20donn%C3%A9es%20annuelles.pdf>
- Documentation PySpark, `Column.try_cast` (« New in version 4.0.0 », rend
  NULL au lieu de lever une erreur) :
  <https://spark.apache.org/docs/4.1.0/api/python/reference/pyspark.sql/api/pyspark.sql.Column.try_cast.html>
- Comportement ANSI par défaut, `cast` qui échoue et `try_to_date` sur une
  date impossible : vérifiés directement dans la session avec PySpark 4.3.0
  (les pages de doc correspondantes n'ont pas pu être lues ce jour-là).

## Limites

- Les types viennent de la documentation, pas des vrais fichiers, toujours
  pas téléchargés (proxy de l'environnement automatisé) : formats de `hrmn`
  (`HH:MM` supposé, `HHMM` aussi accepté), de `lat` et `long` (virgule
  supposée) et contenu de `actp` **à confirmer**.
- La description ONISR couvre 2005 à 2023 ; les fichiers 2024 et 2025
  pourraient avoir changé. Le nom `Accident_Id` à la place de `Num_Acc` est
  accepté par précaution, sans preuve qu'il existe : **à confirmer**.
- La description dit aussi qu'une cellule vide, un zéro ou un point peuvent
  signifier « non renseigné » : seuls la cellule vide et `-1` (et `0` pour
  `trajet`) sont traités. Le point serait compté comme valeur illisible.
- Les lignes avec une valeur illisible restent dans la table argent (avec
  NULL) : la quarantaine est prévue au jour 34, le dédoublonnage au jour 33.
- La table bronze est lue trois fois (comptage, écriture, relecture) : pas de
  cache, coût non mesuré séparément. Écriture en Parquet ; Delta arrive au
  jour 36.
