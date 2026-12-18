"""Lab 6 · Exercice 3 · Partager l'agent par son endpoint. Fichier À COMPLÉTER : blocs TODO 1 et TODO 2.

Une application qui utilise l'agent n'a besoin ni du portail ni du SDK du projet : seulement
  - l'URL de l'endpoint de l'agent (stable : elle ne change pas quand vous publiez une nouvelle version) ;
  - un jeton Microsoft Entra ID pour https://ai.azure.com (pas de clé API sur cet endpoint) ;
  - un rôle qui autorise l'appel, attribué à l'utilisateur ou à l'identité de l'application.

Le script appelle l'agent avec un client OpenAI standard, à partir de l'URL seule, puis enchaîne deux
tours de conversation pour montrer que le contexte est conservé.

Lancement (racine du dossier, .venv activé) :
    python lab-06-evaluer-partager/code/03_appeler_endpoint.py
    python lab-06-evaluer-partager/code/03_appeler_endpoint.py --url "<URL copiée dans le portail>"
"""
import sys

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

from _commun import AGENT, client_projet

# --- 1. L'URL de l'endpoint : copiée dans le portail (Publish) ou calculée à partir du projet -----
requete = {}
if "--url" in sys.argv:
    url = sys.argv[sys.argv.index("--url") + 1].strip()
    if "?" in url:  # un éventuel ?api-version=… est repassé en paramètre de requête
        url, parametres = url.split("?", 1)
        requete = dict(p.split("=", 1) for p in parametres.split("&") if "=" in p)
    url = url.rstrip("/").removesuffix("/responses")  # on garde la base du protocole OpenAI
else:
    url = str(client_projet().get_openai_client(agent_name=AGENT).base_url).rstrip("/")
print(f"Endpoint de l'agent : {url}")

# --- 2. Un client OpenAI standard, authentifié par Entra ID ------------------------------------
# TODO 1 · Créez le client :
#   - jeton : get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default")
#   - client : OpenAI(base_url=url, api_key=jeton, default_query=requete or None)
#   (api_key reçoit une fonction qui renvoie un jeton Entra ID à jour : ce n'est pas une clé)
client = None  # à remplacer

# --- 3. Deux tours de conversation ---------------------------------------------------------------
# TODO 2 · Créez une conversation (client.conversations.create()), puis, pour chacune des deux questions
#   ci-dessous, appelez client.responses.create(conversation=conversation.id, input=question) et affichez
#   reponse.output_text et la liste des appels d'outils (éléments de reponse.output de type "mcp_call").
QUESTIONS = ("Qu'est-ce que Foundry IQ ? Réponds en deux phrases et cite une URL.",
             "Et comment le brancher à un agent ?")

print("\nLe deuxième tour dit « le brancher » sans répéter « Foundry IQ » : l'agent a gardé le contexte.")
