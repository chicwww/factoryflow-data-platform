# Fiche d'apprentissage : mettre en cache des données, et faire le bilan d'un projet

## Le concept en une phrase

Un **cache** garde le résultat d'un calcul coûteux pour le resservir sans
le refaire ; il échange un peu de fraîcheur contre de la vitesse, et la
question clé est toujours « combien de temps le résultat reste-t-il
valable ? ».

## Ce que fait chaque partie du code

```python
@st.cache_data(ttl=MARTS_CACHE_TTL, show_spinner="Lecture des marts…")
def read_marts(database: str) -> dict[str, pd.DataFrame]:
    conn = get_connection()
    try:
        return load_marts(conn)
    finally:
        conn.close()
```

- `@st.cache_data(...)` : Streamlit retient le résultat de la fonction.
  Au prochain appel avec **le même argument**, il renvoie une copie du
  résultat sans exécuter la fonction.
- `ttl=MARTS_CACHE_TTL` (dix minutes) : *time to live*, durée de vie d'une
  entrée. Passé ce délai, la fonction est réexécutée.
- `database` : n'est pas utilisé dans le corps, il sert de **clé**. Deux
  bases différentes donnent deux clés, donc deux entrées distinctes.
- `try / finally` : la connexion est fermée même si la lecture échoue.
- Si la fonction lève une exception (base injoignable, marts absents),
  rien n'est mis en cache : l'appel suivant réessaie. Un test le vérifie.

Côté tests, `_count_connections` remplace `get_connection` par une version
qui compte ses appels. Deux exécutions de la page avec les marts
construits doivent donner **un seul** appel. Sans le décorateur, le test
échoue avec `2 == 1` : c'est la preuve qu'il teste bien le cache.

## Pourquoi un ttl de dix minutes

Le DAG tourne une fois par jour. Un cache de dix minutes retarde au plus
de dix minutes l'affichage d'un nouveau lot, ce qui est négligeable devant
24 h, et évite de relire sept tables à chaque clic. Un test impose que le
`ttl` reste inférieur à la limite de fraîcheur (26 h) : sinon le cache
pourrait cacher un retard de chargement.

## Le bilan et la fiche d'entretien

- `docs/bilan.md` : ce que le projet montre, les mesures, les bugs
  trouvés, les limites. Chaque ligne renvoie à un fichier.
- `docs/entretien.md` : douze questions probables avec une réponse courte.
- `tests/test_review_docs.py` : un lien cassé ou une mesure absente de
  `docs/results.md` fait échouer la CI. On ne peut donc pas écrire
  « 98 % de couverture » par erreur.

## Pourquoi c'est dans un portfolio de data engineer

Le cache est partout en data : vues matérialisées, tables dbt (au lieu de
vues), cache de requêtes d'un entrepôt, cache d'un tableau de bord. Savoir
dire **ce qu'on gagne, ce qu'on perd et comment on invalide** montre qu'on
pense en système. Le bilan montre qu'on sait prendre du recul sur son
propre travail.

## Question d'entretien préparée

**« Vous mettez des données en cache : comment évitez-vous de montrer des
données périmées ? »**

Réponse type : « Je choisis la durée de vie du cache à partir du rythme de
mise à jour des données. Ici, les tables finales changent une fois par
jour ; un cache de dix minutes retarde l'affichage d'au plus dix minutes.
Un test garantit que cette durée reste plus courte que le seuil d'alerte
de fraîcheur, et un échec de lecture n'est jamais mis en cache. Si les
données changeaient en continu, j'invaliderais le cache à chaque
chargement plutôt que d'attendre une durée fixe. »

**« Racontez-nous un bug que vous avez trouvé dans votre projet. »**

Réponse type : la perte silencieuse due aux identifiants réutilisés
(voir `docs/entretien.md`, question 7). Insister sur le mot
« silencieuse » : aucune erreur, juste des lignes en moins, d'où
l'importance de compter les lignes à chaque étape.

## À retenir

1. Un cache = vitesse contre fraîcheur ; la durée de vie se choisit à
   partir du rythme des données.
2. La clé du cache doit inclure tout ce qui change le résultat (ici, la
   base).
3. Ne jamais mettre en cache un échec.
4. Un document de bilan honnête cite ses preuves, et un test les garde à
   jour.
