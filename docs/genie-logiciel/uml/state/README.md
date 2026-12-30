# Diagramme d'états-transitions — Settlement

## Fichier

- `cycle-vie-reglement.puml` → `cycle-vie-reglement.svg`

## Objectif

Modéliser le cycle de vie d'un règlement (`settlements.status`),
strictement conforme à SPEC §5 : **PENDING → COMPLETED** et
**PENDING → CANCELLED**, rien d'autre.

## Éléments

- `[*] → PENDING` : création (`POST /settlements`, commit).
- `PENDING → COMPLETED` : confirmation par le **destinataire**
  (`to_user_id`), `settled_at` posé — seul état affectant les soldes.
- `PENDING → CANCELLED` : annulation par expéditeur ou destinataire,
  `settled_at` reste NULL — libère la limite PENDING.
- `COMPLETED → [*]`, `CANCELLED → [*]` : états terminaux.
- Notes : gardes (403 permission avant 409 statut), rôle de PENDING
  dans `pending_out`/`pending_in`.

## Références fichiers

`docs/SPEC.md` §5 (state machine) ; `app/models/settlement.py`
(`CHECK status IN ('PENDING','COMPLETED','CANCELLED')`) ;
`app/services/settlement_service.py` (`confirm_settlement`,
`cancel_settlement`, `_load_locked_settlement`).

## Traçabilité

| Transition | Exigence | Tests |
|---|---|---|
| create → PENDING | BF-16 | `test_settlements.py` |
| confirm → COMPLETED | BF-17 | T8, double confirm 409, 403 avant 409, concurrence |
| cancel → CANCELLED | BF-18 | cancel→confirm 409, hors limite |

## Limites

- Le cycle de vie de `GroupMember` (ACTIF ↔ ANCIEN via `left_at`,
  réactivation) est documenté en `05-analyse-metier.md` §5.3 et dans
  `test_groups.py`, mais non diagrammé ici (périmètre demandé =
  règlement uniquement).
- Les événements `entry` sont documentés en notes (syntaxe PlantUML
  limitée pour les actions d'entrée dans ce format).
