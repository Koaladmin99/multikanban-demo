---
name: conventions-deskflow
description: Identifiants DeskFlow de référence (groupes, statuts, priorités) à utiliser par les agents, sans recherche par nom.
---

# Conventions DeskFlow

Les agents utilisent **uniquement** les valeurs ci-dessous. Une valeur manquante ou inadaptée → statut `BLOQUÉ`,
avec le besoin dans « Besoin du Manager ».

## Groupes
| group_id | Nom | Cas d'usage |
|---|---|---|
| 1 | Infrastructure | Serveurs, supervision, alertes, capacité (CPU, disque) |
| 2 | Applicatif | Erreurs applicatives, régressions, comportement métier |
| 3 | Helpdesk | Demandes utilisateurs, accès, postes de travail |

## Statuts
| Valeur | Usage |
|---|---|
| `open` | Pas encore traité |
| `in_progress` | Diagnostic ou action en cours |
| `pending` | En attente du demandeur ou d'un tiers |
| `resolved` | Traité ; la note de résolution dit quoi et comment vérifier |
| `closed` | Uniquement sur demande explicite d'un humain |

## Priorités
1 Basse · 2 Moyenne · 3 Haute · 4 Urgente

## Notes
- Note de diagnostic : **privée**, préfixée `[DIAGNOSTIC]`.
- Note de résolution : **privée**, préfixée `[RÉSOLUTION]` (ce qui a été fait, comment vérifier).
- Réponse au demandeur (`reply_ticket`) : seulement si le brouillon validé la prévoit.
