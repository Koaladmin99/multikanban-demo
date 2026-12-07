---
name: protocole-retex
description: Procédure de retour d'expérience — comment le Manager propose l'évolution d'une skill de protocole, soumise à revue humaine.
---

# Protocole de retex (évolution des skills)

Les skills de protocole de la banque Multica sont la source de vérité. Le Manager ne les modifie jamais ; il **propose**.

## Déclenchement
- Un humain ouvre un ticket « Retex : <sujet> » et l'assigne au Manager,
- et un administrateur a activé temporairement l'auto-apprentissage du Manager (voir README).

## Livrable du Manager
Un commentaire sur le ticket de retex :
```
**Skill concernée** : <nom> (ou « nouvelle skill »)
**Constat** : <ce qui a posé problème, tickets à l'appui>
**Proposition** : <SKILL.md complet proposé, dans un bloc de code>
**Impact attendu** : <ce qui change pour le Manager / les agents>
```

## Suite (humaine)
1. Revue par un ingénieur (contenu, sécurité, cohérence avec les autres protocoles).
2. Si validé : mise à jour dans la banque de skills Multica (Skills → éditer / importer).
3. Désactivation de l'auto-apprentissage du Manager.
