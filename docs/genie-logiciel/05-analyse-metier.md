# 5. Analyse du domaine

## 5.1 Entités métier et relations

| Entité | Définition | Attributs métier clés | Fichier |
|---|---|---|---|
| **Utilisateur** | Personne disposant d'un compte | username, email (unique, minuscules), hashed_password, created_at | `models/user.py` |
| **Groupe** | Ensemble de colocataires partageant des dépenses | name, description, **created_by = owner**, created_at | `models/group.py` |
| **Adhésion** (`GroupMember`) | Appartenance d'un utilisateur à un groupe, **datée et réversible** | group_id, user_id, joined_at, **left_at NULL = actif** | `models/group.py` |
| **Dépense** | Décaissement avancé par un membre, réparti entre participants | group_id, **paid_by**, created_by, description, amount, currency, **exchange_rate figé**, amount_dzd, split_type, expense_date | `models/expense.py` |
| **Part de dépense** (`ExpenseShare`) | Quote-part d'un participant, dans la devise d'origine **et** en DZD | expense_id, user_id, share_original, share_dzd | `models/expense.py` |
| **Taux de change** (`ExchangeRate`) | Cache global de taux vers DZD par date | base_currency, target_currency=DZD, rate_date, source_date, rate N(18,8), fetched_at | `models/exchange_rate.py` |
| **Règlement** (`Settlement`) | Transfert d'argent déclaré entre deux membres | group_id, from_user_id, to_user_id, amount, **status**, created_at, settled_at | `models/settlement.py` |
| **Solde** | Valeur **calculée**, jamais stockée | balance(u) en DZD | `domain/balances.py` |
| **Transfert suggéré** | Vue dérivée des soldes, jamais persistée | debtor → creditor, amount | `simplify_debts` |

### Relations (modèle relationnel)

- `User` 1—n `Group` (via `created_by`) ; `Group` 1—n `GroupMember` n—1 `User` :
  contrainte `UQ(group_id, user_id)` — un utilisateur n'a qu'**une** ligne
  d'adhésion par groupe, réactivable.
- `Group` 1—n `Expense` ; `Expense` 1—n `ExpenseShare` n—1 `User` avec
  `ON DELETE CASCADE` sur `expense_id`.
- `Group` 1—n `Settlement` ; `Settlement` porte **deux** FK vers `users`
  (from/to) + CHECK `from_user_id <> to_user_id`.
- `ExchangeRate` : table de cache **globale**, sans FK — mutualisée entre tous
  les groupes (un taux EUR→DZD du 29/12 est le même pour tous).

### Invariants structurels

- Le **propriétaire** n'est pas une table de rôles : c'est `groups.created_by`.
- L'**état d'adhésion** est porté par `left_at` (soft delete) : un membre qui
  part conserve ses parts dans les dépenses passées.
- Le **statut du règlement** est une machine à états fermée :
  `PENDING → COMPLETED`, `PENDING → CANCELLED` (CHECK + code).

## 5.2 Concepts financiers et règles de calcul

Tout le calcul monétaire vit dans `backend/app/domain/` — fonctions pures,
sans FastAPI ni SQLAlchemy ni réseau — et travaille en **`Decimal` et
centimes entiers** (`to_centimes`/`from_centimes`), jamais en `float`.

### 5.2.1 Validation monétaire (`domain/money.py`)

- `validate_money` : `Decimal` fini, ≤ 2 décimales (la 3ᵉ décimale est
  **rejetée**, pas arrondie silencieusement).
- `validate_amount` : > 0 (ou ≥ 0 si `allow_zero`).
- Plafonds : `MAX_ORIGINAL_AMOUNT = 9 999 999 999,99` (colonne N(12,2)),
  `MAX_DZD_AMOUNT = 9 999 999 999 999 999,99` (colonne N(18,2)).

### 5.2.2 Partage égal (`split_equal`, `domain/splits.py`)

```
ids triés ; q, r = divmod(centimes(total), n)
les r premiers ids reçoivent q+1 centimes, les autres q
```

- Déterministe : le centime restant va au **plus petit user_id**.
- Somme exacte garantie par construction entière.
- Exemple (T1) : 100,00 / 3 → 33,34 / 33,33 / 33,33.

### 5.2.3 Allocation proportionnelle (`allocate`, largest remainder)

```
pour chaque user : base, rem = divmod(total_centimes × weight_centimes, Σweights)
les centimes restants vont aux plus grands restes (égalité → plus petit user_id)
```

- Chaque part est à moins d'un centime de sa quote-part exacte.
- Utilisé pour `share_dzd` en mode `custom` : les `share_original` du client
  servent de **poids** pour répartir `amount_dzd`.

### 5.2.4 Conversion (`convert`, `domain/currency.py`)

```
amount_dzd = (amount × rate).quantize(0.01, ROUND_HALF_UP)   # rate = 1 pour DZD
```

- Le taux est **quantifié à 8 décimales** (`RATE_QUANTUM`, `quantize_rate` dans
  `currency_service.py`) **avant** conversion et stockage : le taux enregistré
  dans `expenses.exchange_rate` est exactement celui utilisé dans le calcul —
  traçabilité parfaite, pas de recalcul ultérieur.
- `share_dzd` n'est **jamais** une conversion de `share_original` :
  - `equal` → `split_equal(amount_dzd, ids)` ;
  - `custom` → `allocate(amount_dzd, share_original)`.
  Conséquence : `Σ share_dzd = amount_dzd` exactement (invariant vérifié par
  `compute_balances` qui lève `ValueError` sinon).

### 5.2.5 Soldes (`compute_balances`, `domain/balances.py`)

```
balance(u) = paid_dzd(u) − owed_dzd(u) + sent_completed(u) − received_completed(u)
```

- Uniquement la **part DZD** entre en jeu : la devise d'origine n'apparaît
  jamais dans les soldes.
- Seuls les règlements **COMPLETED** déplacent l'argent : PENDING = promesse
  non débitée, CANCELLED = sans effet.
- Invariants vérifiés par le code : parts d'une dépense = `amount_dzd` ;
  règlement `from ≠ to` ; **Σ balances = 0,00**.
- Positif = l'utilisateur doit recevoir ; négatif = il doit payer.

### 5.2.6 Simplification de dettes (`simplify_debts`)

```
répéter jusqu'à soldes nuls :
  débiteur  = balance la plus négative (égalité → plus petit user_id)
  créditeur = balance la plus positive (égalité → plus petit user_id)
  x = min(−balance[débiteur], balance[créditeur])
  émettre (débiteur → créditeur, x)
```

- Travaille sur une **copie** (l'entrée n'est pas mutée — testé).
- Lève `ValueError` si les soldes ne somment pas à zéro.
- **Au plus n−1 transferts**, déterministe — mais **non minimal** (T9 : 4
  transferts là où 3 suffisent ; la spec interdit de prétendre le contraire).
- Suggestion **calculée à la volée**, jamais stockée : les soldes sont la seule
  source de vérité.

### 5.2.7 Limite des règlements (SPEC §5)

À la création d'un règlement `from → to` :

```
limit = min( −balance[from] − pending_out[from],
             balance[to]   − pending_in[to] )
amount ≤ limit  sinon 409
```

- `pending_out`/`pending_in` = totaux des règlements **PENDING** dans le même
  sens ; COMPLETED déjà dans les soldes, CANCELLED sans effet.
- Effet : la somme des PENDING ne peut jamais engager plus que la dette nette
  réelle — testé (deux PENDING simultanés → 409).

## 5.3 Règles de gestion du cycle de vie

| Objet | Règles |
|---|---|
| Adhésion | Actif ⇔ `left_at IS NULL` ; unique `(group, user)` ; réactivation = même ligne ; retrait exige solde nul **et** aucun PENDING ; owner non retirable |
| Dépense | payeur et participants ⊆ membres actifs **au moment de la création** ; non modifiable (delete+recreate) ; suppression interdite si payeur/participant parti |
| Règlement | PENDING → COMPLETED (destinataire seul) ou → CANCELLED (deux parties) ; `settled_at` posé à la confirmation seulement |
| Taux | figé à la création de la dépense ; cache global `(base, DZD, date)` ; jamais recalculé |
| Date métier | « aujourd'hui » = `Africa/Algiers` (dates de dépense, de taux, défauts) |

## 5.4 Distinction QUOI / COMMENT (aperçu)

Le **domaine** (`app/domain/`) exprime le QUOI — les invariants financiers —
sous forme de fonctions pures testables sans infrastructure. Le **service**
exprime le COMMENT — quand appliquer ces règles, dans quelle transaction, avec
quelles autorisations. Cette séparation est le choix architectural central du
projet (détaillé en §6 du présent dossier et dans `06-architecture-logicielle.md`).
