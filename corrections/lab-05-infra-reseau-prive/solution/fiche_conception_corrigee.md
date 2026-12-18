# Lab 5 · Fiche de conception corrigée

Réponses vérifiées contre la documentation Microsoft Learn (« Set up private networking for Foundry Agent Service », « Connect agents to Model Context Protocol servers ») et les README des modèles 15, 18 et 19 du dépôt `microsoft-foundry/foundry-samples`.

## 1. Les trois configurations

| Question | Basic | Standard, réseau public | Standard, réseau privé |
|---|---|---|---|
| Où sont stockés les conversations, fichiers et vecteurs ? | Dans des ressources gérées par Microsoft | Dans vos ressources : Cosmos DB, Storage, Azure AI Search | Dans vos ressources, joignables par points de terminaison privés |
| Clés gérées par le client (CMK) possibles ? | Non | Oui | Oui |
| Les appels des agents partent-ils de votre réseau virtuel ? | Non | Non | Oui : le runtime est injecté dans un sous-réseau délégué à `Microsoft.App/environments` |
| Un agent peut-il appeler un serveur MCP interne ? | Non | Non (le serveur devrait être joignable depuis Internet) | Oui, avec le modèle 19 et un sous-réseau dédié aux outils |
| Peut-on changer de configuration après la création ? | Non : il faut recréer la ressource | Non | Non |

## 2. Votre choix

| Exigence exprimée | Configuration retenue | Justification |
|---|---|---|
| « On veut tester vite, avec des données fictives » | Basic | Rien à provisionner ; les données sont gérées par Microsoft |
| « Les conversations doivent rester dans notre abonnement » | Standard, réseau public | Cosmos DB, Storage et AI Search vous appartiennent ; CMK possible |
| « Pas d'accès public ; l'agent doit joindre nos systèmes internes » | Standard, réseau privé, modèle 19 | Runtime dans votre réseau, points de terminaison privés, sous-réseau pour les serveurs MCP |

Cas particulier : « isolation, mais sans gérer de réseau virtuel » → réseau virtuel géré (modèle 18, préversion ; Azure CLI, Bicep ou Terraform seulement).

## 3. Le plan d'adressage (modèle 19)

| Sous-réseau | Plage proposée | Rôle | Contrainte à respecter |
|---|---|---|---|
| agent-subnet | 192.168.0.0/24 | Runtime des agents | Délégué à `Microsoft.App/environments` ; réservé à une seule ressource Foundry |
| pe-subnet | 192.168.1.0/24 | Points de terminaison privés (Foundry, Search, Storage, Cosmos DB, Key Vault) | Zones DNS privées liées au réseau virtuel |
| mcp-subnet | 192.168.2.0/24 | Serveurs MCP, OpenAPI, Functions, A2A | Modèle 19 uniquement ; serveur validé sur Azure Container Apps en entrée interne |

Plages RFC 1918 uniquement. La ressource Foundry et le réseau virtuel dans la même région.

## 4. Trois scénarios

| Scénario | Ce qui marche, à quelles conditions | Ce qu'il faudrait tester chez vous |
|---|---|---|
| Un agent Foundry appelle un serveur MCP interne | Standard en réseau privé, modèle 19, serveur sur Container Apps avec entrée interne dans `mcp-subnet`. Serveur sur site : routable depuis le réseau virtuel (VPN ou ExpressRoute) | Résolution DNS du nom interne depuis le sous-réseau des agents ; authentification du serveur ; outils au moindre privilège |
| Copilot Studio appelle un agent Foundry privé | Un flux Power Automate relaie l'appel : son connecteur HTTP passe par le support réseau virtuel de Power Platform jusqu'au point de terminaison privé de Foundry | Environnement Power Platform managé avec sous-réseau délégué ; latence du relais ; droits du flux |
| Un pare-feu filtre la sortie des agents | Pare-feu Azure sur la route du sous-réseau des agents, avec la liste des FQDN à autoriser | Liste des FQDN réellement appelés (modèles, outils, MCP) ; journaux du pare-feu pendant un test d'agent |

## 5. Nettoyage

1. Supprimer la ressource Foundry, puis la purger : elle reste sinon en suppression réversible avec son capability host, qui tient le sous-réseau.
2. Attendre que le sous-réseau soit libéré (jusqu'à 20 minutes).
3. Supprimer le reste du groupe de ressources, le réseau virtuel en dernier.

Dans l'autre ordre, la suppression du réseau échoue tant que l'injection est active.
