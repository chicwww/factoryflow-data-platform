# Jour 28 (2026-12-17) : téléchargement reproductible avec somme de contrôle

## Ce qui a été construit

- `sources/baac-manifest.csv` : les 28 fichiers retenus (2019 à 2025, quatre
  tables). Pour chacun : identifiant de ressource data.gouv.fr, URL statique
  datée, taille en octets et empreinte SHA-1 telles que publiées par l'API de
  data.gouv.fr. Total annoncé : 223 337 286 octets.
- `src/lakehouse/download.py` :
  - `load_manifest` lit et valide le manifeste (colonnes, année dans le
    périmètre, table connue, taille positive, SHA-1 de 40 caractères
    hexadécimaux, pas de doublon) ;
  - `fetch` télécharge un fichier dans `data/raw/<année>/<table>.csv`. Il
    écrit dans un fichier `.part`, calcule le SHA-1 pendant l'écriture,
    compare taille et empreinte, puis renomme avec `os.replace`. En cas
    d'écart, il lève `ChecksumError` et supprime le `.part`. Un fichier déjà
    valide n'est pas retéléchargé ; un fichier corrompu l'est ;
  - `write_sums` met à jour `data/raw/SHA1SUMS` au format de `sha1sum -c`,
    sans effacer les lignes des fichiers non téléchargés cette fois-ci.
- `scripts/download_baac.py` et `make download` : options `--years`,
  `--tables`, `--dry-run` ; code de sortie 1 si un fichier n'est pas vérifié.
- 20 nouveaux tests (`tests/test_download.py`, `tests/test_manifest.py`),
  sans réseau : les « serveurs » sont des fichiers locaux servis par des URL
  `file://`, que `urllib.request.urlopen` sait ouvrir.

## Vérifié dans la session

- `make test` : 45 tests réussis (25 anciens, 20 nouveaux).
- `make lint` : Ruff sans erreur (le dossier `scripts/` est maintenant
  analysé aussi).
- Erreur provoquée : en désactivant la comparaison du SHA-1 dans `fetch`, le
  test `mauvaise-empreinte` échoue ; il repasse après restauration.
- `make download` lancé pour de vrai : les 28 téléchargements échouent car
  `static.data.gouv.fr` est refusé par le proxy réseau de l'environnement
  automatisé (HTTP 403). Le script sort bien avec le code 1 et ne laisse
  aucun fichier partiel dans `data/`.

## Pourquoi

- **Reproductibilité** : le manifeste fige quels octets exacts entrent dans
  la couche bronze. Les URL statiques contiennent un horodatage de dépôt ;
  l'URL « stable » `https://www.data.gouv.fr/api/1/datasets/r/<id>` suit au
  contraire la dernière version, ce qui casserait la comparaison d'empreinte
  si le producteur republie un fichier. L'identifiant de ressource est gardé
  pour retrouver la ressource dans ce cas.
- **Pas de fichier à moitié écrit** : grâce au `.part` et à `os.replace`, une
  coupure réseau ne laisse jamais un CSV tronqué à la place du bon.
- **Idempotence** : relancer `make download` ne coûte presque rien si tout est
  déjà là et valide.
- **SHA-1** : c'est l'empreinte que publie data.gouv.fr. Elle protège contre
  un fichier tronqué, corrompu ou remplacé, pas contre un attaquant (SHA-1
  n'est plus résistant aux collisions). Aucune dépendance ajoutée : seulement
  `urllib`, `hashlib` et `os` de la bibliothèque standard.

## Sources

- API data.gouv.fr du jeu de données (ressources, tailles, champ `checksum`
  de type sha1), lue le 2026-12-17 :
  <https://www.data.gouv.fr/api/1/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025/>
- Page du jeu de données :
  <https://www.data.gouv.fr/datasets/bases-de-donnees-annuelles-des-accidents-corporels-de-la-circulation-routiere-annees-de-2005-a-2025>
- `hashlib.file_digest(fileobj, digest, /)`, ajouté en Python 3.11 ; « fileobj
  must be a file-like object opened for reading in binary mode » :
  <https://docs.python.org/3/library/hashlib.html>
- `os.replace` : « If successful, the renaming will be an atomic operation
  (this is a POSIX requirement). » La doc précise aussi que l'opération peut
  échouer entre deux systèmes de fichiers, d'où le `.part` dans le même
  dossier que le fichier final : <https://docs.python.org/3/library/os.html#os.replace>

## Limites

- **Téléchargement réel non exécuté** : `www.data.gouv.fr` et
  `static.data.gouv.fr` sont refusés par le réseau de la tâche planifiée.
  À faire par Francisca sur sa machine (`make download`), ou après
  autorisation de ces domaines dans les réglages réseau.
- **Valeurs du manifeste à confirmer au premier téléchargement** : elles ont
  été recopiées depuis la réponse de l'API ; une erreur de recopie ferait
  échouer la vérification (et serait donc visible, pas silencieuse).
- **Empreintes absentes** : 2024 (le champ `checksum` est vide sur
  data.gouv.fr ; un champ `analysis:checksum` existe mais son algorithme n'est
  pas indiqué, il n'est donc pas utilisé) et usagers 2022 (non relevée). Pour
  ces 5 fichiers, seule la taille est vérifiée ; l'empreinte calculée est
  écrite dans `SHA1SUMS`, à confirmer.
- Pas de reprise d'un téléchargement interrompu (en-tête `Range`) : un échec
  recommence le fichier depuis le début, acceptable pour des fichiers de 4 à
  14 Mo.
