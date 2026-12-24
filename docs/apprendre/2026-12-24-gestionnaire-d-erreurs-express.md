# Fiche : ne jamais montrer la pile d'appels au visiteur

Jour 35, 2026-12-24. Dépôt : Data-Science-Project- (site du portfolio,
Node.js et Express).

## Le concept en deux phrases

Quand un serveur web plante sur une requête, il doit répondre un message
court et stable au client, et garder le détail technique pour lui (dans ses
journaux). Sinon, il offre gratuitement à un attaquant le nom de ses outils,
leurs versions et l'emplacement de ses fichiers.

## Ce qui se passait

- Une adresse comme `/api/preuve/%E0` contient un `%` suivi de caractères qui
  ne forment pas un caractère valide. Express essaie de la décoder, échoue,
  et crée une erreur.
- Sans gestionnaire d'erreurs à nous, c'est celui d'Express qui répond. Tant
  que `NODE_ENV` ne vaut pas `production`, il envoie la **pile d'appels** :
  la liste des fonctions traversées, avec les chemins complets des fichiers.

## Ce que fait chaque partie du code

```js
app.disable("x-powered-by");
```
Retire l'en-tête `X-Powered-By: Express`, ajouté par défaut à chaque réponse.

```js
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);
  const statut = err.status >= 400 && err.status < 500 ? err.status : 500;
  if (statut === 500) console.error(err);
  const message = statut === 500 ? "Erreur interne du serveur" : "Requête mal formée";
  if (req.path.startsWith("/api")) return res.status(statut).json({ error: message });
  res.status(statut).type("text").send(message);
});
```

- **Quatre arguments** : c'est ce qui fait de la fonction un gestionnaire
  d'erreurs pour Express (une fonction normale en a trois).
- **Déclaré en dernier** : Express parcourt les fonctions dans l'ordre ; le
  gestionnaire doit venir après toutes les routes.
- `res.headersSent` : si la réponse a déjà commencé, on ne peut plus changer
  le code ; on laisse Express fermer la connexion.
- `statut` : une erreur du client (400 à 499) garde son code ; tout le reste
  devient 500, car c'est alors un problème du serveur.
- `console.error(err)` : le détail reste dans le terminal, pour le
  développeur.
- Sous `/api`, la réponse est du JSON, comme toutes les autres réponses de
  l'API, donc le code du site peut l'afficher sans cas particulier.

## Comment le test le prouve

Le test envoie trois adresses mal encodées et vérifie : code 400, type JSON,
message attendu, et **absence** de `node_modules`, `URIError` et `at ` dans
la réponse. Lancé sur l'ancien code, il échoue ; sur le nouveau, il passe.
Un test qui n'a jamais été vu en échec ne prouve rien.

## Pourquoi c'est dans un portfolio de data engineer

Une API de données (FastAPI, Express, Flask) est souvent la porte de sortie
d'un pipeline. Savoir distinguer une erreur du client (4xx) d'une erreur du
serveur (5xx), journaliser sans fuir d'information, et tester ce
comportement, c'est ce qu'on attend d'un service mis en production.

## Question d'entretien et réponse type

**« Votre API renvoie une erreur 500 avec la trace Python ou Node au client.
Qu'est-ce qui ne va pas, et que faites-vous ? »**

Réponse type : « Deux choses. D'abord, la trace révèle les outils, les
versions et les chemins du serveur : c'est une fuite d'information, à
réserver aux journaux. Ensuite, le code est peut-être faux : si c'est la
requête qui est mal formée, c'est une 400, pas une 500. J'ajoute un
gestionnaire d'erreurs global qui renvoie un message court et un code
correct, je garde le détail dans les journaux, et j'écris un test qui envoie
la requête fautive et vérifie qu'aucune trace ne sort. Je ne compte pas
seulement sur une variable comme `NODE_ENV=production`, parce qu'elle peut
être oubliée. Sur le portfolio, l'exemple était une adresse mal encodée,
`/api/preuve/%E0`. »

**Question piège : « Pourquoi 400 et pas 404 ? »** L'adresse n'est pas une
ressource absente, elle est illisible : la requête elle-même est mal formée.
