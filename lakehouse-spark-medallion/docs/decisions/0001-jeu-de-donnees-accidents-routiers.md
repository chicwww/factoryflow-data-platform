# ADR 0001 : jeu de données ouvert, les accidents corporels de la circulation (BAAC)

## Statut

Accepté le 2026-12-16.

## Contexte

Le lakehouse a besoin d'une source publique, française, sous licence ouverte,
assez grande et assez « sale » pour justifier trois couches :

- bronze : copier fidèlement plusieurs fichiers par an, sur plusieurs années ;
- argent : typer, nettoyer, dédoublonner, mettre en quarantaine les lignes
  invalides ;
- or : produire des agrégats avec des jointures entre tables.

Contraintes du projet : tout doit tourner sur un ordinateur portable, la
source doit être téléchargeable sans compte ni clé d'API, et sa licence doit
permettre de republier des agrégats dans un dépôt public.

## Options étudiées

| Option | Pour | Contre |
|---|---|---|
| **Accidents corporels de la circulation (BAAC), data.gouv.fr** | 4 fichiers CSV par an reliés par des clés, 21 années (2005 à 2025), changements de méthode documentés, base « brute non corrigée des erreurs de saisies » | volume modeste par année (environ 33 Mo pour 2025) |
| Prix des carburants, flux quotidien | mise à jour chaque jour, bon candidat pour l'ingestion incrémentale | historique publié en XML, une seule table principale, plus adapté au projet streaming (jours 56-90) |
| Demandes de valeurs foncières (DVF) | gros volume | conditions de réutilisation propres à DVF (données personnelles indirectes) : à éviter dans un dépôt public d'apprentissage |

## Décision

Utiliser le jeu de données « Bases de données annuelles des accidents
corporels de la circulation routière - Années de 2005 à 2025 », producteur
Ministère de l'Intérieur sur data.gouv.fr, fichier BAAC administré par
l'ONISR, sous **Licence Ouverte / Open Licence 2.0 (Etalab)**.

Quatre tables par année :

| Table | Fichier 2025 (taille affichée) | Clé |
|---|---|---|
| caractéristiques | `Caract_2025.csv` (6,3 Mo) | `Num_Acc` |
| lieux | `Lieux_2025.csv` (6,9 Mo) | `Num_Acc` |
| véhicules | `Vehicules_2025.csv` (6,2 Mo) | `Num_Acc`, `id_vehicule` |
| usagers | `Usagers_2025.csv` (13,3 Mo) | `Num_Acc`, `id_vehicule`, `id_usager` |

Périmètre de départ : les années **2019 à 2025**, parce que la structure des
variables a changé en 2019 (nouvelles modalités, équipements de sécurité
passés de 2 variables à 3 équipements possibles). Les années 2005 à 2018
pourront être ajoutées plus tard pour le benchmark de volume, avec une
couche argent qui harmonise les deux formats.

La licence impose de citer la source. Chaque table bronze gardera le nom du
fichier d'origine et la date de téléchargement (jour 31), et le README cite
le jeu de données et la licence.

## Conséquences

- Les jointures `Num_Acc` puis `id_vehicule` donnent de vrais cas de couche
  argent : clés orphelines, doublons, valeurs « non renseigné » codées par
  une case vide, un zéro ou un point.
- Règles métier à respecter dans la couche or :
  - le libellé « blessé hospitalisé » n'est pas comparable avant et après
    2018 et n'est plus labellisé par la statistique publique depuis 2019 ;
    aucun indicateur or ne compare ce libellé entre ces périodes ;
  - depuis 2021, les usagers en fuite sont inclus, avec des informations
    manquantes (sexe, âge, gravité) ;
  - certains territoires d'outre-mer ne sont présents qu'à partir de 2019.
- Séparateur, encodage et format des décimales des fichiers : **à confirmer**
  au premier téléchargement (jour 28). Aucune des pages consultées ne les
  indique ; le script les vérifiera au lieu de les supposer.
- Les liens de data.gouv.fr pointent vers des ressources identifiées par un
  `resource_id`, pas vers une adresse fixe : le script de téléchargement
  devra résoudre l'adresse par l'API de data.gouv.fr et enregistrer une
  somme de contrôle.
- Le sixième fichier `vehicules-immatricule-baac-AAAA.csv`, absent de la
  description officielle des variables, est laissé de côté.

## Sources (consultées le 2026-12-16)

- Page du jeu de données :
  <https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025>
  (titre, producteur, licence, liste et taille des fichiers, dernière mise à
  jour affichée : 1er décembre 2026).
- ONISR, page open data :
  <https://www.onisr.securite-routiere.gouv.fr/en/data-tools/open-data>.
- ONISR, « Description des bases de données annuelles » (23 octobre 2024) :
  <https://www.onisr.securite-routiere.gouv.fr/sites/default/files/2024-10/Description%20des%20bases%20de%20donn%C3%A9es%20annuelles.pdf>
  (clés de jointure, ruptures de 2018, 2019 et 2021, valeurs manquantes).
- Licence Ouverte 2.0, texte officiel : <https://www.data.gouv.fr/pages/legal/licences/etalab-2.0>.
