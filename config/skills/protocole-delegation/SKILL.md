---
name: protocole-delegation
description: Format obligatoire des instructions que le Manager adresse aux agents d'exécution (sous-tickets Multica).
---

# Protocole de délégation (Manager → agents)

Chaque sous-ticket créé par le Manager suit ce gabarit, sans exception.

## Titre
`[COMPLEXE|SIMPLE] <verbe d'action> <objet>` — ex. `[COMPLEXE] Diagnostiquer l'alerte ShopHighCPU (DeskFlow #12)`

## Description
```
## Objectif
<une phrase : le résultat attendu>

## Phase
<sans objet | analyse | brouillon | écriture validée>   ← écritures DeskFlow : cf. protocole-ecriture-itsm

## Contexte
<éléments utiles issus de la demande humaine ; références : ticket parent, numéro DeskFlow, service ou alerte Grafana>

## Instructions
1. <étape précise>
2. <étape précise>

## Périmètre et limites
- Outils autorisés : <aucun | DeskFlow lecture | Grafana lecture | … écriture DeskFlow explicitement listée>
- Interdits : <ce qu'il ne faut pas faire>

## Livrable attendu
<format du commentaire de retour, cf. protocole-feedback-agent>

## Critère de fin
<condition objective qui permet au Manager de clore>
```

## Règles de routage
| Besoin | Agent |
|---|---|
| Accès DeskFlow / Grafana, diagnostic, raisonnement multi-étapes | Agent Complexe |
| Résumé, reformulation, tri, mise en forme d'un contenu fourni | Agent Simple |

- Une instruction = un exécutant = un livrable.
- Toute écriture dans un outil (DeskFlow, Grafana) doit être **explicitement** listée dans « Périmètre et limites ».
- DeskFlow : une écriture n'est permise qu'en Phase « écriture validée », après relecture humaine (`protocole-ecriture-itsm`).
- Aucune donnée sensible inutile dans la description.

## Tâches [SIMPLE] : format allégé (modèle local, ressources limitées)
Les agents simples tournent sur un petit modèle local : chaque mot compte.
- **Une seule transformation** par ticket (résumer OU reformuler OU trier…).
- **Le texte source est intégralement dans la description**, entre `<source>` et `</source>` : jamais de référence à aller chercher (ID, lien, autre ticket).
- Source **≤ 1 500 caractères** ; au-delà, découper en plusieurs tickets ou passer en [COMPLEXE].
- **Sortie bornée et explicite** : ex. « 3 puces, 60 mots max », « une phrase », « tableau 2 colonnes ».
- Gabarit réduit (pas de Contexte / Périmètre) :

```
## Tâche
<verbe + objet, une phrase>

## Sortie attendue
<format + longueur max>

<source>
<texte à traiter>
</source>
```

Tout ce qui demande un outil, une recherche, un jugement métier ou plus d'une étape → **[COMPLEXE]**.
