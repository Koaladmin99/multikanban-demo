---
name: protocole-ecriture-itsm
description: Circuit obligatoire avant toute écriture dans DeskFlow (réponse, note, statut, groupe) — analyse, brouillon, relecture humaine, puis écriture validée.
---

# Protocole d'écriture dans l'outil de ticketing (DeskFlow)

Aucune écriture dans DeskFlow sans **validation humaine** relayée par le Manager.
La lecture (tickets, groupes, Grafana…) reste libre dans le périmètre de la tâche.

## Circuit
| Étape | Qui | Action | Où |
|---|---|---|---|
| 1 | Manager | Crée le sous-ticket `[COMPLEXE]` avec **Phase : analyse** et l'assigne à l'Agent Complexe | Sous-ticket |
| 2 | Agent Complexe | Lit le ticket DeskFlow, vérifie les données (ex. métriques Grafana), mène les actions éventuelles **hors écriture DeskFlow**, puis commente son retex (`protocole-feedback-agent`) | Sous-ticket |
| 3 | Manager | Valide l'analyse (ou relance), puis commente le sous-ticket avec **Phase : brouillon** | Sous-ticket |
| 4 | Agent Complexe | Commente le **brouillon DeskFlow** (format ci-dessous) | Sous-ticket |
| 5 | Manager | Recopie le brouillon dans le ticket parent, le passe au statut `in_review` (relecture) et demande la validation des humains | Ticket parent |
| 6 | Humain | Répond dans le fil du brouillon : « Validé », ou ses corrections | Ticket parent |
| 7 | Manager | Constate la validation humaine, puis commente le sous-ticket avec **Phase : écriture validée** et la version validée du brouillon | Sous-ticket |
| 8 | Agent Complexe | Écrit dans DeskFlow **exactement** le brouillon validé, puis commente le compte rendu (références créées ou modifiées) | Sous-ticket |
| 9 | Manager | Synthèse à l'humain, statut du ticket parent | Ticket parent |

Corrections humaines à l'étape 6 : le Manager les transmet (retour à l'étape 4) ou les intègre au brouillon validé ; dans le doute, nouvelle relecture.

## Format du brouillon (étape 4)
```
**Statut** : BROUILLON
**Ticket DeskFlow** : #<ID>

**Écritures prévues**
| # | Outil | Paramètres (identifiants issus de conventions-deskflow) |
|---|---|---|
| 1 | reply_ticket / add_note / update_ticket | <ticket, groupe, statut, priorité…> |

**Contenu**
<texte exact de la réponse ou de la note>

**Justification**
<diagnostic et sources : ticket, métriques et horodatages Grafana>
```

## Règles
- Phase absente ou différente de « écriture validée » → **aucune** écriture DeskFlow.
- À l'étape 8, l'agent n'ajoute ni ne modifie rien par rapport au brouillon validé ; un écart nécessaire → `BLOQUÉ`.
- Le Manager ne donne jamais le feu vert sans validation humaine **visible dans le fil** du ticket parent.
- Jamais de suppression.
