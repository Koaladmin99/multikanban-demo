# Plan de la masterclass

**Fil conducteur** : faire travailler des agents IA dans une équipe d'exploitation, sans perdre le contrôle.

Durée indicative : 1 h 30.

| # | Partie | Durée | Contenu | Support |
|---|---|---|---|---|
| 1 | Le point de départ | 5 min | Mutualiser le calcul IA, capitaliser les procédures, garder la main ; pouvoir garder un modèle chez soi | — |
| 2 | R&D : Hermes seul ou Multica + Hermes | 15 min | La démarche, les critères, le choix : Multica orchestre, Hermes devient le Manager | [architecture.md](architecture.md) |
| 3 | L'architecture | 10 min | Trois rôles, une règle : seul le Manager assigne, les agents commentent, l'humain valide les écritures | [architecture.md](architecture.md) |
| 4 | Sécurité des flux et portée des jetons | 20 min | Réseaux cloisonnés, un jeton par client, moindre privilège, ce que l'agent voit et ne voit pas, MCP comme gardien des secrets | [securite-flux.md](securite-flux.md) |
| 5 | Démo | 20 min | Une panne réelle traverse toute la chaîne, jusqu'à l'écriture validée par un humain | [scenario-demo.md](scenario-demo.md) |
| 6 | Les limites assumées | 10 min | Jeton de tâche, circuit procédural, règles contournables, pas de SSO natif | [limites.md](limites.md) |
| 7 | Questions | 10 min | — | — |

## Messages clés

1. **Un agent n'est pas un utilisateur comme un autre** : il lui faut des droits plus étroits qu'à un humain, pas plus larges.
2. **Le MCP est une frontière** : le secret reste du côté de l'outil, l'agent n'en voit jamais la valeur.
3. **Séparer décider et exécuter** : le Manager délègue sans pouvoir exécuter.
4. **L'humain valide ce qui sort** : brouillon, relecture, puis écriture.
5. **Une limite documentée vaut mieux qu'une garantie supposée.**

## Pour reproduire

Les participants peuvent cloner le dépôt et lancer la démo avec leur propre accès aux modèles : voir le [README](../README.md).
