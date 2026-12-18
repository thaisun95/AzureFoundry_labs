# Labs Microsoft Foundry

Six labs pour construire, brancher, protéger et partager des agents IA avec Microsoft Foundry. Chaque lab contient un
énoncé en PDF et le code de départ. Toutes les données sont fictives.

## Les labs

| Lab | Ce que vous faites | Durée | Énoncé |
|---|---|---|---|
| 0 · Préparation | Créer le projet, déployer les modèles, préparer le poste | 30 min | [Préparation](00-preparation/Preparation_environnement.pdf) |
| 1 · Outils MCP | Donner des outils à un agent, puis lui faire appeler votre propre serveur | 60 min | [Lab 1](lab-01-mcp/Lab01_Enonce.pdf) |
| 2 · Foundry IQ | Brancher une base de connaissances et obtenir des réponses sourcées | 75 min | [Lab 2](lab-02-foundry-iq/Lab02_Enonce.pdf) |
| 3 · Mémoire | Un agent qui se souvient d'une personne, sans rien révéler aux autres | 30 min | [Lab 3](lab-03-memoire/Lab03_Enonce.pdf) |
| 4 · Guardrails | Bloquer une instruction cachée dans un document | 45 min | [Lab 4](lab-04-guardrails/Lab04_Enonce.pdf) |
| 5 · Infrastructure | Choisir et justifier une architecture en réseau privé | 20 min, puis 2 h en option | [Lab 5](lab-05-infra-reseau-prive/Lab05_Enonce.pdf) |
| 6 · Évaluer et partager | Mesurer la qualité d'un agent, l'appeler depuis une application, le publier dans Teams | 60 min | [Lab 6](lab-06-evaluer-partager/Lab06_Enonce.pdf) |

Le lab 4 réutilise l'agent et la base du lab 2. Une partie du lab 6 réutilise le serveur du lab 1.

## Démarrer

Il vous faut Python 3.13, Azure CLI et un projet Foundry. Le [lab 0](00-preparation/Preparation_environnement.pdf)
explique comment les obtenir.

```powershell
git clone https://github.com/thaisun95/AzureFoundry_labs.git
cd AzureFoundry_labs
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
az login
```

Remplissez les blocs « Projet Foundry » et « Modèles » de `.env`, puis vérifiez votre installation :

```powershell
python 00-preparation/verifier_environnement.py
```

Le script doit finir par « Tout est prêt. ». Les autres lignes de `.env` se remplissent au fil des labs.

## Faire un lab

1. Ouvrez l'énoncé et suivez les exercices dans l'ordre.
2. Dans `code/`, les fichiers à compléter commencent par « Fichier À COMPLÉTER ». Chaque partie manquante est un bloc
   `TODO`, numéroté comme dans l'énoncé.
3. Comparez ensuite avec le dossier [corrections](corrections/README.md).

## À savoir

- **Ne partagez jamais votre fichier `.env`** : il contient l'identifiant de votre abonnement et des clés.
- **Coûts** : quelques euros au plus pour les labs 1 à 4. Le lab 5 crée des ressources facturées à l'heure. Faites le
  nettoyage indiqué à la fin de chaque énoncé.
- **Préversion** : plusieurs fonctions utilisées ici peuvent encore changer. Le portail évolue aussi : si un bouton a
  changé de nom, cherchez la fonction.

Les trois catalogues PDF du lab 2 viennent de Microsoft Learning, sous licence MIT
(voir [SOURCE.txt](lab-02-foundry-iq/donnees/SOURCE.txt)).
