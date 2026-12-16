# Jour 27 (2026-12-16) : choix du jeu de données ouvert

## Ce qui a été construit

- [ADR 0001](../decisions/0001-jeu-de-donnees-accidents-routiers.md) : le
  lakehouse utilisera les bases annuelles des accidents corporels de la
  circulation routière (fichier BAAC), publiées sur data.gouv.fr par le
  Ministère de l'Intérieur sous Licence Ouverte 2.0. Périmètre de départ :
  2019 à 2025. Options écartées : prix des carburants (gardé pour le projet
  streaming), demandes de valeurs foncières (conditions de réutilisation).
- `src/lakehouse/source.py` : la décision traduite en code. Titre, adresse,
  producteur, licence, années publiées et retenues, clés de chaque table,
  fonction `join_keys` qui donne les colonnes de jointure entre deux tables,
  fonction `attribution` qui produit la mention de source exigée par la
  licence.
- `tests/test_source.py` : 13 tests, dont un qui vérifie que le code, l'ADR et
  le README citent la même adresse, la même période et la même licence.
- README : nouvelle section « Données ».

## Vérifié dans la session

- `make test` : 25 tests réussis (12 anciens, 13 nouveaux).
- `make lint` : Ruff sans erreur après formatage.
- Erreur provoquée : en remplaçant « 2019 à 2025 » par « 2019 à 2024 » dans le
  README, le test de cohérence échoue ; il repasse après restauration.

## Pourquoi ce jeu de données

Quatre tables reliées par des clés (`Num_Acc`, puis `id_vehicule`) donnent de
vraies jointures et de vrais problèmes de couche argent : la base est décrite
par l'ONISR comme « brute non corrigée des erreurs de saisies », et les
valeurs manquantes peuvent être une case vide, un zéro ou un point. Les
ruptures de méthode sont documentées (2018, 2019, 2021), ce qui oblige la
couche or à ne pas comparer ce qui n'est pas comparable.

## Sources (consultées le 2026-12-16)

- <https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025>
- <https://www.onisr.securite-routiere.gouv.fr/en/data-tools/open-data>
- <https://www.onisr.securite-routiere.gouv.fr/sites/default/files/2024-10/Description%20des%20bases%20de%20donn%C3%A9es%20annuelles.pdf>
- <https://www.data.gouv.fr/pages/legal/licences/etalab-2.0>

## Limites

- Les informations viennent des pages web, pas des fichiers : séparateur,
  encodage et format des décimales sont **à confirmer** au jour 28.
- L'environnement de la tâche planifiée ne peut pas joindre `www.data.gouv.fr`
  (refus du proxy réseau, vérifié par une requête HTTP). Le téléchargement
  réel du jour 28 ne pourra donc pas être exécuté ici tant que ce domaine
  n'est pas autorisé dans les réglages réseau ; le script sera testé sur un
  petit fichier d'exemple, et le premier vrai téléchargement sera à faire
  par Francisca.
- `Usagers_2024.csv` n'apparaissait pas dans la première page de la liste des
  fichiers : présence à confirmer.
- Les pages de l'ONISR ne s'accordent pas sur l'année de rupture du libellé
  « blessé hospitalisé » (2018 dans le PDF et sur data.gouv.fr, 2019 sur la
  page anglaise) ; l'ADR retient la formulation du PDF officiel.
