# Choisir un jeu de données ouvert (et l'écrire dans un ADR)

## Le concept en deux phrases

Avant d'écrire du code d'ingestion, un data engineer vérifie trois choses sur
une source : **a-t-on le droit** de l'utiliser (licence), **peut-on la
récupérer** de façon automatique et répétable (format, adresse), et **est-elle
utile** pour ce qu'on veut montrer (volume, tables, défauts de qualité). Le
choix est écrit dans un ADR (Architecture Decision Record) pour que quelqu'un
d'autre comprenne pourquoi, des mois plus tard.

## Ce qui a été choisi

Les accidents corporels de la circulation (fichier BAAC), sur data.gouv.fr,
sous Licence Ouverte 2.0 : on peut copier, modifier et republier, à condition
de **citer la source**. Quatre fichiers par année :

- `caracteristiques` : un accident par ligne (date, lieu, météo…) ;
- `lieux` : la route où il a eu lieu ;
- `vehicules` : les véhicules impliqués ;
- `usagers` : les personnes impliquées.

`Num_Acc` relie les quatre tables ; `id_vehicule` relie une personne à son
véhicule.

## Ce que fait chaque partie du code (`src/lakehouse/source.py`)

- `DATASET_URL`, `LICENCE`, `PRODUCER` : la source écrite une seule fois. Si
  l'adresse change, on la corrige à un seul endroit.
- `SELECTED_YEARS = range(2019, 2026)` : 2019 à 2025. En Python, `range`
  s'arrête **avant** la borne de fin, d'où 2026.
- `check_year(2018)` lève une erreur : on refuse tôt une année qu'on a
  décidé de ne pas traiter.
- `join_keys("vehicules", "usagers")` renvoie `("Num_Acc", "id_vehicule")` :
  les colonnes que les deux tables ont en commun, donc la condition de
  jointure.
- `attribution()` : la phrase de citation que la licence exige.
- Le test `test_adr_and_readme_agree_with_the_module` lit l'ADR et le README
  et vérifie qu'ils disent la même chose que le code. Une doc qui ment est
  pire qu'une doc absente.

## Pourquoi c'est dans un portfolio de data engineer

Un data analyst reçoit souvent un fichier déjà choisi. Un data engineer doit
justifier une source : droits, stabilité, coût de récupération, ruptures de
méthode. Ici, l'ONISR prévient que le libellé « blessé hospitalisé » n'est
pas comparable avant et après 2018 : un pipeline qui trace une courbe de 2005
à 2025 sans le savoir produirait un faux résultat, même avec du code parfait.

## Question d'entretien

**« Comment choisissez-vous une source de données pour un pipeline ? »**

Réponse type : « Je regarde d'abord la licence, pour savoir ce que j'ai le
droit de republier ; ensuite l'accès, pour savoir si je peux télécharger de
façon automatique et vérifier le fichier par une somme de contrôle ; puis la
structure : les tables, les clés de jointure, le volume ; enfin la
documentation des ruptures de méthode, parce qu'elles deviennent des règles
métier. Dans mon projet lakehouse, j'ai écrit ce choix dans un ADR : données
des accidents de la route sous Licence Ouverte, quatre tables reliées par
`Num_Acc`, et seulement 2019 à 2025 au départ parce que les variables ont
changé en 2019. »

**Question piège : « Pourquoi ne pas prendre toutes les années tout de
suite ? »** Parce que deux structures différentes demandent deux règles de
nettoyage ; on commence par un format stable, on livre les trois couches,
puis on ajoute l'ancien format comme une évolution contrôlée.
