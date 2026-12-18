"""Lab 6 · Exercice 3 · Partager l'agent par son endpoint (solution complète).

Une application qui utilise l'agent n'a besoin ni du portail ni du SDK du projet : seulement
  - l'URL de l'endpoint de l'agent (stable : elle ne change pas quand vous publiez une nouvelle version) ;
  - un jeton Microsoft Entra ID pour https://ai.azure.com (pas de clé API sur cet endpoint) ;
  - un rôle qui autorise l'appel, attribué à l'utilisateur ou à l'identité de l'application.

Le script appelle l'agent avec un client OpenAI standard, à partir de l'URL seule, puis enchaîne deux
tours de conversation pour montrer que le contexte est conservé.

Lancement (dossier corrections, .venv activé) :
    python lab-06-evaluer-partager/solution/03_appeler_endpoint.py
    python lab-06-evaluer-partager/solution/03_appeler_endpoint.py --url "<URL copiée dans le portail>"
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
jeton = get_bearer_token_provider(DefaultAzureCredential(), "https://ai.azure.com/.default")
client = OpenAI(base_url=url, api_key=jeton, default_query=requete or None)

# --- 3. Deux tours de conversation ---------------------------------------------------------------
conversation = client.conversations.create()
for question in ("Qu'est-ce que Foundry IQ ? Réponds en deux phrases et cite une URL.",
                 "Et comment le brancher à un agent ?"):
    print(f"\n[application] {question}")
    reponse = client.responses.create(conversation=conversation.id, input=question)
    appels = [f"{i.server_label}.{i.name}" for i in reponse.output if i.type == "mcp_call"]
    print(f"[agent] {reponse.output_text}")
    print(f"        outils appelés : {appels or 'aucun'}")

print("\nLe deuxième tour dit « le brancher » sans répéter « Foundry IQ » : l'agent a gardé le contexte.")
