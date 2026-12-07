# Limites assumées

Ce démonstrateur montre une démarche ; il n'est pas une plateforme de production. Ses limites sont connues et documentées.

## Gouvernance des agents

| Limite | Pourquoi c'est un problème | Ce qui compense | Piste |
|---|---|---|---|
| **Jeton de tâche large.** Dans la version testée de Multica (v0.13.0), le jeton qu'un agent reçoit pour une tâche permettait d'agir sur tout le workspace. | Un agent qui exécute du code pourrait créer ou assigner des tickets. | Règles *deny* des CLI d'agents, watcher. | La documentation récente de Multica annonce un jeton limité à l'agent et à la tâche : à vérifier sur la version retenue. |
| **Circuit d'écriture procédural.** La relecture humaine repose sur les consignes et les skills. | Un agent qui ignore sa consigne pourrait écrire dans DeskFlow avant validation. | Clé MCP sans suppression, historique signé dans DeskFlow. | Un relais qui n'accepte une écriture que si elle porte une référence de validation, ou un hook de pré-exécution. |
| **Règles *deny* contournables.** Une règle qui bloque `multica issue create` ne bloque pas le même programme appelé autrement. | Ce n'est pas une frontière de sécurité. | Watcher (détection). | Bac à sable réseau et système, filtrage côté API. |
| **Auto-apprentissage désactivé, pas supprimé.** | Une configuration modifiée pourrait le réactiver. | Les skills de la banque ne changent que par un humain. | Banque de skills versionnée dans Git, importée au push. |

## Identité et accès

| Limite | Détail |
|---|---|
| **Pas de SSO natif dans Multica** | Connexion par code mail (ou Google OAuth). Un SSO d'entreprise passerait par une barrière d'authentification devant l'interface, avec une double connexion. |
| **Rôles non synchronisés** | Les rôles Multica se gèrent dans Multica ; aucun groupe d'annuaire ne s'y reflète. |
| **Comptes de service hors SSO** | Les runtimes se connectent par jeton personnel ; c'est voulu, mais ces jetons sont à protéger et à révoquer. |

## Plateforme

| Limite | Détail |
|---|---|
| **Dépendance à l'API interne de Multica** | L'initialisation automatique utilise des routes non documentées : version figée, à retester à chaque montée de version. |
| **Sortie internet non filtrée** | `net_egress` donne un accès internet complet aux runtimes qui en ont besoin ; en production, il faudrait une liste de domaines autorisés. |
| **Démo locale** | Pas de TLS, authentification basique sur DeskFlow, secrets dans des fichiers. |

## Fournisseurs de modèles

| Limite | Détail |
|---|---|
| **Chemin éprouvé : Anthropic** | Gemini, OpenAI et OpenRouter passent par les fournisseurs natifs d'Hermes et par OpenCode : pris en charge, mais moins testés. |
| **Garde-fous selon le moteur** | Claude Code et OpenCode n'ont pas le même mécanisme d'interdiction ; les règles sont équivalentes, pas identiques. |
| **MCP côté OpenCode** | Les MCP sont déclarés dans la configuration d'OpenCode en plus de la bibliothèque Multica ; leur attribution par Multica à un agent OpenCode reste à vérifier. |
| **Abonnements grand public** | Google AI Pro et ChatGPT ne donnent pas de clé API. Les offres gratuites d'API (ex. Google AI Studio) ont des quotas faibles pour un agent, qui fait plusieurs appels par tâche. |

## Modèle local

| Limite | Détail |
|---|---|
| **Performance sur CPU** | Un petit modèle sur un portable répond lentement, et sa vitesse chute avec la longueur du contexte. La démo principale ne repose pas sur lui. |
| **Qualité** | Un modèle de 1,7 milliard de paramètres suffit pour reformuler ou résumer un texte fourni, pas pour diagnostiquer. |
