# Télécharger des données de façon reproductible : la somme de contrôle

## Le concept en une phrase

Une **somme de contrôle** (ou empreinte, *checksum*) est une courte suite de
caractères calculée à partir de tous les octets d'un fichier : si un seul
octet change, l'empreinte change. Comparer l'empreinte reçue à celle publiée
par le producteur prouve qu'on a exactement le bon fichier.

## Ce que fait chaque partie du code

- `sources/baac-manifest.csv` : la « liste de courses ». Une ligne par
  fichier : année, table, URL, taille attendue, SHA-1 attendu.
- `load_manifest` : lit cette liste et refuse une ligne fausse (année hors
  2019-2025, table inconnue, empreinte mal formée, doublon). Mieux vaut
  échouer tout de suite qu'au milieu du pipeline.
- `fetch` : télécharge un fichier en trois temps.
  1. Si le fichier est déjà là, avec la bonne taille et la bonne empreinte,
     on ne fait rien (**idempotence** : relancer donne le même résultat).
  2. Sinon on écrit dans `caracteristiques.csv.part`, en calculant
     l'empreinte au fil de l'eau (bloc par bloc, sans tout charger en
     mémoire).
  3. Si taille et empreinte sont bonnes, `os.replace` renomme le `.part` en
     nom final, d'un seul coup (**atomique**). Sinon on lève `ChecksumError`
     et on supprime le `.part`.
- `write_sums` : écrit `SHA1SUMS`, que la commande Linux `sha1sum -c` sait
  revérifier sans Python.
- Les tests n'ont pas besoin d'Internet : une URL `file:///...` pointe vers un
  petit fichier créé par le test.

## Pourquoi c'est dans un portfolio de data engineer

La couche bronze doit pouvoir être reconstruite à l'identique. Si les
fichiers d'entrée changent sans qu'on le sache (republication, coupure
réseau, fichier tronqué), tous les chiffres de la couche or changent aussi et
personne ne sait pourquoi. Le manifeste plus l'empreinte rendent l'entrée du
pipeline traçable : on sait quels octets ont produit quels résultats.

## Question d'entretien et réponse type

**« Comment t'assures-tu que ton pipeline repart des mêmes données sources ? »**

« Je ne télécharge pas "le dernier fichier" : j'ai un manifeste versionné
avec l'URL datée, la taille et l'empreinte SHA-1 publiées par data.gouv.fr.
Le script écrit dans un fichier temporaire, vérifie taille et empreinte, puis
renomme de façon atomique ; un fichier faux n'arrive donc jamais dans le
dossier brut. Il est idempotent : relancé, il ne retélécharge que ce qui
manque ou est corrompu. J'ai testé le cas d'une mauvaise empreinte et vérifié
que le test échoue si on retire la vérification. Limite : SHA-1 suffit contre
la corruption, pas contre une attaque ; pour ça il faudrait SHA-256 et une
signature du producteur. »

**Question piège : « Pourquoi ne pas écrire directement dans le fichier final ? »**

« Parce qu'une coupure au milieu laisserait un CSV tronqué avec le bon nom ;
l'étape suivante le lirait sans erreur et perdrait des lignes en silence. »
