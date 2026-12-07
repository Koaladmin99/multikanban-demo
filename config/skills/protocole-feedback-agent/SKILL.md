---
name: protocole-feedback-agent
description: Format obligatoire des retours (commentaires) des agents d'exécution vers le Manager. Les agents ne font que commenter.
---

# Protocole de feedback (agents → Manager)

Les agents d'exécution **ne créent, n'assignent et ne changent le statut d'aucun ticket**. Leur unique action dans Multica est un commentaire sur le ticket qui leur est assigné, au format suivant :

```
**Statut** : TERMINÉ | PARTIEL | BLOQUÉ
**Résumé** : <2-3 phrases>

**Résultat**
<livrable demandé>

**Actions effectuées**
- <outil> : <action> (<référence>)   ← « aucune » si lecture seule

**Points d'attention / retex**
- <anomalie, risque, amélioration possible du protocole>

**Besoin du Manager**
- <information manquante, décision attendue>   ← obligatoire si BLOQUÉ
```

Pour une tâche en **Phase : brouillon** (écriture dans DeskFlow), le retour suit le format « Brouillon » de la skill `protocole-ecriture-itsm`.

Règles :
- Factuel, sourcé (IDs de tickets, entités, horodatages).
- Jamais de secret, jeton ou mot de passe dans un commentaire.
- En cas de doute : `BLOQUÉ` plutôt qu'une action risquée.

## Agents simples : format court
Pour limiter le calcul, les agents simples répondent uniquement par :
```
**Statut** : TERMINÉ | BLOQUÉ
**Résultat**
<livrable, dans le format et la longueur demandés>
```
(`BLOQUÉ` : ajouter la raison en une phrase.)
