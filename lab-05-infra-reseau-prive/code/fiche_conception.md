# Lab 5 · Fiche de conception à compléter

Complétez chaque case marquée `…`. Une ligne par décision, avec sa justification. Cette fiche sert de support à la discussion en séance (exercices 1 et 3), puis au déploiement hors séance (exercice 2).

## 1. Les trois configurations

| Question | Basic | Standard, réseau public | Standard, réseau privé |
|---|---|---|---|
| Où sont stockés les conversations, fichiers et vecteurs ? | … | … | … |
| Clés gérées par le client (CMK) possibles ? | … | … | … |
| Les appels des agents partent-ils de votre réseau virtuel ? | … | … | … |
| Un agent peut-il appeler un serveur MCP interne ? | … | … | … |
| Peut-on changer de configuration après la création ? | … | … | … |

## 2. Votre choix

| Exigence exprimée | Configuration retenue | Justification |
|---|---|---|
| « On veut tester vite, avec des données fictives » | … | … |
| « Les conversations doivent rester dans notre abonnement » | … | … |
| « Pas d'accès public ; l'agent doit joindre nos systèmes internes » | … | … |

## 3. Le plan d'adressage (modèle avec outils privés)

| Sous-réseau | Plage proposée | Rôle | Contrainte à respecter |
|---|---|---|---|
| agent-subnet | … | … | … |
| pe-subnet | … | … | … |
| mcp-subnet | … | … | … |

## 4. Trois scénarios

| Scénario | Ce qui marche, à quelles conditions | Ce qu'il faudrait tester chez vous |
|---|---|---|
| Un agent Foundry appelle un serveur MCP interne | … | … |
| Copilot Studio appelle un agent Foundry privé | … | … |
| Un pare-feu filtre la sortie des agents | … | … |

## 5. Nettoyage

Dans quel ordre supprimer les ressources, et pourquoi ?

1. …
2. …
3. …
