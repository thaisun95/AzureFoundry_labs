"""Lab 1 · Exercice 2 · Le serveur MCP public de Microsoft Learn, en code, avec approbation.

Fichier À COMPLÉTER. Les parties marquées « TODO » sont décrites dans l'énoncé (Lab01_Enonce.pdf,
exercice 2). Tout le reste est fourni : connexion au projet, conversation, affichage de la trace.

Ce que le portail fait en trois clics (exercice 1), vous le refaites ici en code :
  1. un agent avec un outil MCP ;
  2. une question ;
  3. l'agent ne peut pas appeler l'outil seul : il renvoie une « mcp_approval_request » ;
  4. vous approuvez (ou refusez) par une « mcp_approval_response », dans la même conversation ;
  5. l'agent appelle l'outil, lit le résultat et rédige la réponse.

Lancement (depuis la racine du dossier, environnement .venv activé, après az login) :
    python lab-01-mcp/code/01_agent_mcp_public.py            # vous approuvez chaque appel au clavier
    python lab-01-mcp/code/01_agent_mcp_public.py --auto     # approbation automatique
    python lab-01-mcp/code/01_agent_mcp_public.py --refuser  # refuse tout : observez ce que fait l'agent
    python lab-01-mcp/code/01_agent_mcp_public.py --nettoyer # supprime l'agent
"""

import os
import sys
from contextlib import suppress
from pathlib import Path

from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition

load_dotenv(Path(__file__).resolve().parents[2] / ".env")  # .env à la racine du dossier

AGENT = "lab01-agent-mcp"
QUESTION = "Comment connecter un agent Foundry à un serveur MCP privé ? Cite la documentation."
MODE_AUTO = "--auto" in sys.argv
MODE_REFUS = "--refuser" in sys.argv

projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())

if "--nettoyer" in sys.argv:
    with suppress(ResourceNotFoundError):
        projet.agents.delete(agent_name=AGENT)
    print(f"Agent {AGENT} supprimé (toutes ses versions).")
    sys.exit(0)

# --- TODO 1 · L'outil MCP ---------------------------------------------------------------------
# Créez un objet MCPTool avec :
#   - server_label : "microsoft_learn"  (lettres, chiffres et tiret bas uniquement)
#   - server_url   : "https://learn.microsoft.com/api/mcp"
#   - require_approval : "always"
# Question à vous poser : que se passe-t-il si on n'indique pas allowed_tools ?
outil_learn = ...  # TODO 1

# --- TODO 2 · L'agent -------------------------------------------------------------------------
# Créez une version de l'agent AGENT avec projet.agents.create_version(agent_name=..., definition=...).
# La définition est un PromptAgentDefinition avec :
#   - model        : le nom de votre déploiement de conversation (variable CHAT_MODEL_DEPLOYMENT_NAME)
#   - instructions : « Tu es l'assistant technique de l'équipe. Réponds en français, en cinq phrases
#                     au plus. Pour toute question sur un produit Microsoft, utilise l'outil
#                     microsoft_learn et cite les URL. »
#   - tools        : une liste qui contient outil_learn
agent = ...  # TODO 2
print(f"Agent {agent.name}, version {agent.version}")

# --- Fourni · La conversation : le client OpenAI est lié à l'agent par son nom -----------------
client = projet.get_openai_client(agent_name=AGENT)
conversation = client.conversations.create()
print(f"\n[utilisateur] {QUESTION}")
reponse = client.responses.create(conversation=conversation.id, input=QUESTION)

# --- TODO 3 · La boucle d'approbation ---------------------------------------------------------
# Tant que la réponse contient des éléments de type "mcp_approval_request" :
#   a. affichez pour chacun : d.server_label, d.name, d.arguments ;
#   b. décidez : True si MODE_AUTO, False si MODE_REFUS, sinon demandez au clavier (o/N) ;
#   c. construisez la liste des décisions, une par demande :
#        {"type": "mcp_approval_response", "approval_request_id": d.id, "approve": <True/False>}
#   d. renvoyez-les DANS LA MÊME CONVERSATION :
#        reponse = client.responses.create(conversation=conversation.id, input=decisions)
# Attention : une réponse peut contenir zéro, une ou plusieurs demandes, et une deuxième vague peut suivre.
# TODO 3 : écrivez la boucle ici

# --- Fourni · Ce qui s'est passé : la trace, élément par élément -------------------------------
print("\n--- Éléments de la dernière réponse (ce que montre la trace du portail) ---")
for item in reponse.output:
    if item.type == "mcp_call":
        sortie = (item.output or "")[:160].replace("\n", " ")
        print(f"  mcp_call  {item.server_label}.{item.name}({item.arguments}) -> {sortie}…")
    elif item.type == "mcp_list_tools":
        print(f"  mcp_list_tools {item.server_label} : {[t.name for t in item.tools]}")
    else:
        print(f"  {item.type}")

print(f"\n[agent] {reponse.output_text}")
print(f"\nJetons : entrée {reponse.usage.input_tokens}, sortie {reponse.usage.output_tokens}")
