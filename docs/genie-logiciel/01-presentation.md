# 1. Présentation du projet

## 1.1 Contexte

ColocDZ est une application web de **partage de dépenses de colocation**,
inspirée des services grand public Tricount et Splitwise, et spécifiquement
conçue pour des utilisateurs en Algérie. Le contexte d'usage est celui de
petits groupes de colocataires (typiquement 2 à 7 personnes) qui partagent des
dépenses courantes : courses, factures d'électricité et d'eau, courses
communes, achats ponctuels.

Le marché algérien présente une caractéristique structurante : les dépenses
quotidiennes sont libellées dans plusieurs devises — **dinar algérien (DZD)**,
**euro (EUR)** et **dollar américain (USD)** — dont le taux de change fluctue.
Une application de suivi de dettes destinée à ce contexte doit donc gérer la
conversion de devises de manière fiable, sans jamais altérer les montants
comptables.

## 1.2 Problématique

Dans une colocation, les dépenses communes sont avancées par des personnes
différentes. Sans outil dédié, le suivi se fait de manière informelle (tableur,
notes, calculs manuels), ce qui pose plusieurs problèmes :

- **Précision** : les répartitions « à la française » (50/33/17) et les devises
  multiples génèrent des erreurs d'arrondi qui se cumulent.
- **Confiance** : les calculs manuels ne sont pas auditables ; personne ne peut
  vérifier qu'une dépense a été correctement répartie.
- **Règlement** : savoir « qui doit quoi à qui » après plusieurs dépenses est
  un problème de simplification de dettes non trivial quand le nombre de
  participants croît.
- **Multi-devises** : convertir mentalement un montant en euros vers des
  dinars au taux du jour introduit une imprécision et une absence de trace
  (quel taux a été appliqué ?).
- **Désaccords** : un règlement (« je t'ai payé ») doit être confirmé par les
  deux parties pour être opposable.

## 1.3 Objectifs

Le produit vise à fournir :

1. un registre fiable des dépenses partagées au sein de groupes de colocataires ;
2. une répartition exacte des montants (aucun centime créé ni perdu) ;
3. une conversion DZD/EUR/USD maîtrisée et historisée (taux figé à la date de
   la dépense) ;
4. un calcul des soldes nets par membre, en DZD ;
5. une simplification des dettes en un nombre minimal de transferts (algorithme
   glouton, non nécessairement optimal — assumé et documenté) ;
6. un enregistrement de règlements avec validation bilatérale
   (PENDING → COMPLETED/CANCELLED) ;
7. une interface web simple en français.

## 1.4 Solution proposée

ColocDZ est une application web full-stack :

- un **backend** REST en Python (FastAPI) avec une architecture en couches
  (routes → services → repositories → base de données), un **moteur
  financier pur** isolé dans `app/domain/`, et un client HTTP vers l'API
  publique de taux de change **Frankfurter** ;
- une **base de données** PostgreSQL 16 avec un schéma contraint
  (clés étrangères, CHECK, UNIQUE) et des migrations Alembic ;
- un **frontend** React/Vite — **au stade actuel : squelette uniquement**
  (voir §1.6).

## 1.5 Périmètre

### Inclus dans la v1 (spécifié)

Inscription et connexion par jeton JWT ; gestion des groupes et de leurs
membres ; saisie de dépenses en partage égal ou personnalisé ; devises
DZD/EUR/USD ; soldes par membre ; suggestions de remboursement calculées ;
registre des règlements avec confirmation ; interface React en français ;
tests automatisés ; CI ; jeu de données de démonstration (seed).

### Exclus de la v1 (spécifié comme hors périmètre)

Déploiement, documentation UML/ADR formelle, rapports de sprint, internationalisation,
tests end-to-end, réinitialisation de mot de passe, emails, téléversement de
fichiers, notifications, édition de dépense (contournée par suppression +
recréation).

### Écarts entre périmètre spécifié et périmètre implémenté

| Élément | Statut réel |
|---|---|
| Backend complet (auth → règlements) | **Implémenté et testé** |
| Frontend (5 pages, API wrapper, formulaires) | **Non implémenté** (squelette statique) |
| Seed `python -m app.seed` | **Non implémenté** (SPEC §11) |
| CI GitHub Actions | **Non implémentée** (SPEC §11, `.github/` absent) |

## 1.6 Limites connues

- **Interface absente** : le produit n'est pas encore utilisable par un
  utilisateur final ; seules les API et le moteur financier sont opérationnels.
- **Algorithme de simplification non optimal** : `simplify_debts`
  (`backend/app/domain/balances.py`) est glouton et peut produire plus de
  transferts que le minimum (test T9 de SPEC §10 le démontre). La spec interdit
  de prétendre le contraire.
- **Pas de suppression de groupe ni de compte** via l'API ; les membres
  quittent un groupe par `left_at` (soft delete).
- **Dépense non modifiable** : correction = suppression + recréation.
- **Pas de pagination** : les listes (dépenses, règlements) sont retournées
  en entier — acceptable à l'échelle d'une colocation.
- **Monotransaction par requête** : pas de batch ni d'opérations distribuées ;
  l'atomicité repose sur le commit unique par service.
- **Taux de change externes** : disponibilité dépendante de Frankfurter ;
  panne → erreur 503 explicite, jamais de taux inventé.

## 1.7 Public et qualité visée

Projet académique (AGENTS.md : « University project, graded on financial
accuracy, security, tests and clean architecture »). Les critères de qualité
structurants sont : **exactitude financière** (Decimal, centimes, sommes
invariantes), **sécurité** (autorisation serveur systématique), **testabilité**
(domaine pur, vraies bases en test), **maintenabilité** (couches strictes,
exceptions métier explicites).
