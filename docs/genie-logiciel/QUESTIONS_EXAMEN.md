# Questions d'examen probables — ColocDZ

Réponses argumentées, adossées au code (`backend/app/**`) et à
`docs/SPEC.md`. Pour chaque question : réponse courte + justification.

---

## Domaine et règles métier

**Q1. Pourquoi `Decimal` et jamais `float` pour l'argent ?**
Le binaire IEEE-754 ne représente pas exactement 0.1 : les erreurs
s'accumulent et violent l'invariant « somme des parts = montant ».
`Decimal` + conversion en **centimes entiers** (`to_centimes`/
`from_centimes`, `domain/money.py`) rend chaque calcul exact ; les JSON
montants sont des **chaînes** et int/float sont rejetés
(`schemas/common.py::parse_money_string`).

**Q2. Comment `split_equal` garantit-il l'exactitude ?**
`divmod(centimes(total), n)` : quotient + reste distribués aux plus
petits user_id triés. Aucun arrondi flottant, somme exacte par
construction, déterministe (`domain/splits.py`).

**Q3. À quoi sert `allocate` (largest remainder) ?**
Répartir `amount_dzd` au prorata des `share_original` en mode custom.
Chaque part = floor de la quote-part exacte ; les centimes restants vont
aux plus grands restes (égalité → plus petit user_id). Chaque part est à
moins d'un centime de l'exact (`domain/splits.py:29-63`).

**Q4. Pourquoi `share_dzd` n'est-il pas `share_original × taux` ?**
Parce que convertir chaque part séparément produirait des arrondis dont
la somme ≠ `amount_dzd`. On répartit le **total DZD** déjà converti :
`split_equal(amount_dzd)` ou `allocate(amount_dzd, share_original)` —
Σ share_dzd = amount_dzd exactement (`expense_service.py:94-103`).

**Q5. Comment sont calculés les soldes ?**
`balance(u) = paid_dzd(u) − owed_dzd(u) + sent_completed(u) −
received_completed(u)` (`domain/balances.py:29-68`). Seuls les
règlements **COMPLETED** comptent ; PENDING = promesse, CANCELLED = rien.
Positif = à recevoir. Σ balances = 0 par construction.

**Q6. `simplify_debts` est-il optimal ?**
Non — glouton : plus grand débiteur ↔ plus grand créditeur jusqu'à soldes
nuls. ≤ n−1 transferts, déterministe, mais pas minimal (T9 : 4 vs 3
possible). La spec §3.5 l'exige : « never claim it is ». Travaille sur
une copie, lève `ValueError` si Σ ≠ 0.

**Q7. Qu'est-ce qu'un règlement PENDING change concrètement ?**
Rien aux soldes — mais il consomme de la **limite** : à la création
suivante, `pending_out`/`pending_in` réduisent le disponible
(`settlement_service.py:112-133`). COMPLETED entre dans les soldes à la
confirmation (`settled_at` posé alors).

**Q8. Pourquoi le taux est-il figé sur la dépense ?**
Traçabilité et stabilité : `expenses.exchange_rate` enregistre le taux
**quantifié à 8 décimales** réellement utilisé — jamais recalculé. Le
cache `exchange_rates(base, DZD, rate_date)` est global (mutualisé entre
groupes), sans FK.

## Architecture et conception

**Q9. Décrivez l'architecture en couches.**
`api/routes` (HTTP + mapping exceptions) → `api/deps` (injection) →
`services` (règles, autorisation, **seul commit**) → `repositories`
(requêtes, flush-only) → `models` (ORM) ; `domain` = fonctions pures
sans I/O ; `clients` = HTTP externe ; `core` = config/DB/sécu/dates ;
`schemas` = validation Pydantic. DAG sans cycle (`06-architecture-logicielle.md`).

**Q10. Pourquoi un domaine sans aucune dépendance technique ?**
Testabilité et correction : les règles financières (les plus risquées)
sont vérifiables sans base ni réseau — `test_domain.py` (25 tests +
propriété seedée) tourne sans PostgreSQL. C'est le choix qui rend le
projet « graded on financial accuracy » tenable.

**Q11. Pourquoi `SELECT ... FOR UPDATE` sur la ligne `groups` ?**
Point de sérialisation unique : création/suppression de dépense, retrait
de membre, création/confirm/annulation de règlement se sérialisent tous
sur le même verrou — simple, correct, testé avec deux sessions réelles
(`pg_blocking_pids`). Alternative : optimistic locking, plus complexe
pour des mutations qui doivent relire les soldes.

**Q12. À quoi sert `populate_existing=True` ?**
L'identity map SQLAlchemy peut renvoyer un objet périmé chargé avant
l'attente du verrou. `populate_existing` force la relecture de l'état
**commité** par la transaction concurrente — indispensable après
`get_for_update` (`group_repository.py:16`, `settlement_repository.py:11`).

**Q13. Pourquoi le taux FX est-il résolu AVANT le verrou ?**
Jamais d'appel HTTP pendant une transaction : le verrou est une
ressource rare ; tenir `FOR UPDATE` pendant un timeout réseau de 5 s
 sérialiserait toutes les mutations du groupe derrière un service
externe (SPEC §6, `expense_service.py:64-72`).

**Q14. Qui commit et qui ne commit pas ?**
Uniquement les services (`db.commit()` ; `rollback()` avant chaque
exception métier). Routes = HTTP seul ; repositories = `flush()`
autorisé pour les ids, `commit()` interdit. Une transaction = une
opération métier → atomicité « dépense + parts » ou « règlement ».

**Q15. Comment l'autorisation est-elle garantie ?**
Double niveau : `get_current_user` (Bearer→JWT→reload user→401) sur
chaque route ; puis par ressource : `require_active_member`,
`require_group_owner`, appartenance des ids du body vérifiée **côté
serveur** (`expense_service.py:76-86`, `settlement_service.py:100-110`).
Charger un objet par id ne suffit jamais.

**Q16. Comment les soldes restent-ils cohérents sans table de soldes ?**
Recalcul à la volée depuis les faits (expenses+shares+settlements
COMPLETED) via `balance_service.load_group_balances` → `compute_balances`.
Source de vérité unique : aucune anomalie de synchronisation possible ;
les suggestions sont « computed, never stored » (SPEC §5).

**Q17. Frontend ↔ backend : que prévoit la spec et que voit-on ?**
SPEC §9 : SPA React, wrapper API unique (token, logout sur 401, `detail`),
5 pages, centimes côté client. **Réel : `App.jsx` = page statique**,
`react-router`/`zustand` absents de `package.json`. La doc le marque
« spécifié, non implémenté » partout — ne jamais présenter le frontend
comme fonctionnel.

## Sécurité

**Q18. Comment le login évite l'énumération de comptes ?**
Email inconnu → `verify_password` sur `_DUMMY_PASSWORD_HASH` (coût
Argon2 identique) puis **même** 401 « Incorrect email or password » que
pour un mauvais mot de passe (`auth_service.py:54-61`).

**Q19. Que protège `parse_money_string` et le handler 422 ?**
Montants = chaînes décimales uniquement (int/float rejetés — un float
JSON corromprait la précision) ; le handler de `RequestValidationError`
retire `input`/`ctx` des erreurs → le mot de passe saisi n'est jamais
reflété dans une réponse 422 (`main.py:16-35`).

**Q20. JWT : forces et limites ?**
HS256, `sub`=id en string, `exp` UTC, secret sans défaut (échec de
démarrage sinon), decode `algorithms=["HS256"]` strict, user **rechargé
en base** à chaque requête (utilisateur supprimé → 401). Limite : pas de
révocation (logout = suppression côté client), pas de refresh — assumé.

**Q21. CORS et injections ?**
CORS = liste explicite validée (`*` et liste vide rejetés dans
`config.py:28-37`), `allow_credentials=False` ; ORM/`select()` uniquement
→ params liés, pas de SQL concaténé.

## Tests et validation

**Q22. Comment les tests évitent-ils les faux positifs et le réseau ?**
Vraie PostgreSQL `colocdz_test` (jamais de mock DB), schéma par **vraies
migrations Alembic**, `TRUNCATE` entre tests, garde `ensure_test_database_url`
(refus si le nom ne finit pas par `_test`), `.env` neutralisé, Frankfurter
mocké — **aucun test ne touche le réseau** (`conftest.py`).

**Q23. Comment la concurrence est-elle testée ?**
Deux sessions SQLAlchemy réelles ; la seconde attend le verrou
`FOR UPDATE` — l'attente est **prouvée** par `pg_stat_activity` +
`pg_blocking_pids`, puis 409 après commit du bloqueur. Mutations
documentées : retirer `with_for_update`/`populate_existing` → tests en
échec (AUDIT_NOTES Phase 5).

**Q24. Citez les scénarios de validation clés (SPEC §10).**
T1 split 100/3 → 33,34/33,33/33,33 ; T3 soldes 5000+3000 →
+2333,33/+333,33/−2666,66 ; T6 100 EUR ×150,25 → amount_dzd 15025,00 ;
T8 PENDING n'affecte rien puis COMPLETED → 0/+333,33/−333,33 ; T9 glouton
non minimal ; + test de propriété seedé (sommes exactes, soldes=0,
transferts ≤ n−1, entrée non mutée).

## Questions pièges

**Q25. « Le propriétaire peut tout faire, c'est une faille ? »**
Non : owner = `groups.created_by` (pas de table de rôles). Ses pouvoirs
sont bornés par SPEC §4 : ajouter/retirer membres (retrait quand même
sous conditions : solde nul, pas de PENDING, owner non retirable),
supprimer une dépense. Il n'accède pas aux données d'autres groupes —
chaque route revérifie l'appartenance active.

**Q26. « Un membre parti garde-t-il ses dettes ? »**
Oui : `left_at` = soft delete, ses `expense_shares` restent et comptent
dans les soldes passés — c'est voulu (l'historique financier ne s'efface
pas). Mais on ne peut plus rien créer avec lui, et son retrait exigeait
un solde nul au moment du départ.

**Q27. « Pourquoi pas de suppression de groupe ? »**
Non spécifié en v1 (SPEC §0/§4) — et le cycle de vie d'un groupe avec
historique financier + membres éventuels n'est pas trivial. Honnêteté :
à assumer comme limite, pas comme oubli caché.

**Q28. « Que se passe-t-il si deux utilisateurs confirment le même
règlement en même temps ? »**
Les deux passent par `_load_locked_settlement` : verrou `FOR UPDATE` sur
la ligne groupe → relecture `populate_existing` → la seconde voit
`COMPLETED` → 409. Jamais de double application (test de concurrence
réel).

**Q29. « Le payeur doit-il être participant ? »**
Non — `paid_by` doit être membre actif, point. Il peut avancer une
dépense dont il ne prend aucune part (crédit maximal). Inversement un
participant peut ne rien payer.

**Q30. « Que modélise le diagramme de déploiement — la production ? »**
Non : **développement local uniquement** (uvicorn:8000, Vite:5173,
PostgreSQL Docker:5433, Frankfurter HTTPS). SPEC §0 exclut le
déploiement ; le diagramme le dit explicitement pour éviter toute
interprétation production.
