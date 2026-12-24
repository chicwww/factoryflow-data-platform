# Erreurs sans pile d'appels dans l'API du portfolio de visualisation

Jour 35 de la feuille de route (fait le 2026-12-24). Journée consacrée au
second dépôt du portfolio,
[chicwww/Data-Science-Project-](https://github.com/chicwww/Data-Science-Project-)
(site Node.js, Express et PostgreSQL du module « Programmation Web pour la
visualisation », BUT SD parcours VCOD). Comme aux jours 14 et 21, ce dépôt de
cours n'a pas de dossier de documentation : la page et la fiche restent ici.
La refonte visuelle du site, prévue à part, n'est pas touchée.

## Le problème constaté

Une adresse mal encodée, par exemple `/api/preuve/%E0%A4%A`, ne peut pas être
décodée par Express (`decodeURIComponent` lève une `URIError`). L'erreur
partait vers le gestionnaire par défaut d'Express, qui, quand `NODE_ENV`
n'est pas `production`, renvoie **la pile d'appels** dans la page. Reproduit
dans la session avec Express 4.22.3 et un PostgreSQL 16 local :

```
HTTP/1.1 400 Bad Request
X-Powered-By: Express
Content-Type: text/html; charset=utf-8

<pre>URIError: Failed to decode param '%E0%A4%A'
    at decodeURIComponent (<anonymous>)
    at decode_param (/home/.../serveur/node_modules/express/lib/router/layer.js:172:12)
    ...
```

Trois défauts dans une seule réponse : une page HTML là où le site attend du
JSON, les chemins absolus des fichiers du serveur, et le nom et la version
interne du cadriciel (pile et en-tête `X-Powered-By`). Ce sont des
informations utiles à un attaquant et inutiles à un visiteur.

## Ce qui a été construit (dans Data-Science-Project-)

- **Un gestionnaire d'erreurs** déclaré après toutes les routes dans
  `serveur/server.js`, avec quatre arguments `(err, req, res, next)` :
  - si la réponse est déjà commencée, il passe la main à Express
    (`next(err)`), comme le demande la documentation ;
  - le code est gardé s'il est entre 400 et 499 (ici 400, donné par Express),
    sinon il devient 500 ;
  - sous `/api`, la réponse est `{"error": "Requête mal formée"}` (ou
    « Erreur interne du serveur ») ; ailleurs, un simple texte ;
  - le détail d'une erreur 500 est écrit dans le terminal du serveur, jamais
    envoyé au navigateur.
- **`app.disable("x-powered-by")`** : les réponses n'annoncent plus Express.
- **Deux tests** dans `serveur/tests/api.test.js` (20 au total) : trois
  adresses mal encodées (preuve, projet, preuves d'une compétence) doivent
  renvoyer 400 en JSON, sans `node_modules`, `URIError` ni ligne `at `, et
  trois réponses (API, route inconnue, page statique) ne doivent pas avoir
  d'en-tête `X-Powered-By`.
- README : section des routes et section des tests mises à jour.

## Vérifications faites

| Vérification | Résultat |
|---|---|
| Nouveaux tests sur l'ancien `server.js` | 18 réussis, **2 en échec** (les deux nouveaux) |
| Suite complète sur le nouveau code (local) | 20 réussis sur 20 |
| `curl /api/preuve/%E0` après correction | `400` et `{"error":"Requête mal formée"}` |
| Workflow « Tests de l'API » sur GitHub | run n° 7 vert (commit `09ad250`) |

## Pourquoi pas seulement `NODE_ENV=production` ?

La documentation d'Express indique que la pile n'est pas incluse en
production. Mais le serveur est lancé par `npm start` sans `NODE_ENV`, en
local, dans un Codespace et dans la CI : compter sur une variable
d'environnement que personne ne pose laisse le défaut en place. Le
gestionnaire d'erreurs corrige le comportement quel que soit
l'environnement, et donne en plus du JSON à l'API.

## Limites

- Une adresse mal encodée hors de `/api` (par exemple `/%E0`) n'est pas une
  erreur pour le service des fichiers statiques : elle donne toujours la page
  404 d'Express (« Cannot GET /%E0 »), sans pile d'appels.
- Les autres en-têtes de sécurité (Content-Security-Policy, etc., souvent
  posés avec Helmet) ne sont pas ajoutés : la page de la documentation
  d'Express sur ce point n'a pas pu être lue depuis la tâche, à confirmer.
- La règle d'Express sur l'en-tête `X-Powered-By` vient de la liste de
  contrôle de sécurité ; le réglage `app.disable` a été vérifié par le test,
  pas sur une page de documentation.
- Pages non ouvertes dans un navigateur ; seule l'API a été testée.

## Sources

- [Express, Error Handling](https://expressjs.com/en/guide/error-handling/)
  (guide 5.x ; comportement reproduit sur Express 4.22.3 dans la session) : pile d'appels écrite au client hors
  production, gestionnaire à quatre arguments déclaré en dernier,
  `res.headersSent` puis `next(err)`.
- [Express, Security checklist](https://expressjs.com/en/security) :
  gestionnaire d'erreurs après toutes les routes, `NODE_ENV=production`,
  retrait de `X-Powered-By`.
- Code de `finalhandler` installé avec Express 4.22.3
  (`node_modules/finalhandler/index.js`) : `err.stack` envoyé si
  l'environnement n'est pas `production`.
