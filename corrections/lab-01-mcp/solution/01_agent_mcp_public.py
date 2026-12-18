"""Lab 1 · Solution de l'exercice 2 · Un serveur MCP public (Microsoft Learn), avec approbation.

Ce que fait le portail en trois clics, ici en code, pour voir ce qui se passe vraiment :
  1. on crée (ou on met à jour) un prompt agent avec un outil MCP ;
  2. on pose une question ;
  3. l'agent NE PEUT PAS appeler l'outil tout seul : il renvoie une « mcp_approval_request » ;
  4. on approuve (ou on refuse), on renvoie une « mcp_approval_response » dans la même conversation ;
  5. l'agent appelle l'outil, lit le résultat, et rédige la réponse.

Lancement (depuis le dossier corrections, environnement .venv activé) :
    python lab-01-mcp/solution/01_agent_mcp_public.py            # vous approuvez chaque appel au clavier
    python lab-01-mcp/solution/01_agent_mcp_public.py --auto     # approbation automatique (démonstration)
    python lab-01-mcp/solution/01_agent_mcp_public.py --refuser  # refuse tout : voyez ce que fait l'agent
    python lab-01-mcp/solution/01_agent_mcp_public.py --nettoyer # supprime l'agent
"""

import json
import os
from contextlib import suppress
import sys
from pathlib import Path

from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition

load_dotenv(Path(__file__).resolve().parents[3] / ".env")  # .env (racine du dépôt)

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

# --- 1. L'outil MCP : une URL, un libellé, une politique d'approbation ------------------------
outil_learn = MCPTool(
    server_label="microsoft_learn",            # libellé : lettres, chiffres, tirets bas
    server_url="https://learn.microsoft.com/api/mcp",
    require_approval="always",                 # valeur par défaut ; "never" ou un filtre par outil
    # allowed_tools=["microsoft_docs_search"], # liste blanche ; ABSENTE = tous les outils du serveur
)

# --- 2. L'agent : chaque create_version crée une version immuable ------------------------------
agent = projet.agents.create_version(
    agent_name=AGENT,
    definition=PromptAgentDefinition(
        model=os.environ["CHAT_MODEL_DEPLOYMENT_NAME"],
        instructions=(
            "Tu es l'assistant technique de l'équipe. Réponds en français, en cinq phrases au plus. "
            "Pour toute question sur un produit Microsoft, utilise l'outil microsoft_learn et cite les URL."
        ),
        tools=[outil_learn],
    ),
)
print(f"Agent {agent.name}, version {agent.version}")

# --- 3. Conversation : le client OpenAI est lié à l'agent par son nom --------------------------
client = projet.get_openai_client(agent_name=AGENT)
conversation = client.conversations.create()
print(f"\n[utilisateur] {QUESTION}")
reponse = client.responses.create(conversation=conversation.id, input=QUESTION)

# --- 4. La boucle d'approbation : zéro, une ou plusieurs demandes à chaque tour ----------------
tour = 0
while True:
    demandes = [i for i in reponse.output if i.type == "mcp_approval_request"]
    if not demandes:
        break
    tour += 1
    decisions = []
    for d in demandes:
        print(f"\n--- Demande d'approbation (tour {tour}) ---")
        print(f"  serveur   : {d.server_label}")
        print(f"  outil     : {d.name}")
        print(f"  arguments : {d.arguments}")
        if MODE_AUTO:
            ok = True
        elif MODE_REFUS:
            ok = False
        else:
            ok = input("  Approuver ? (o/N) ").strip().lower() in ("o", "oui", "y", "yes")
        print(f"  décision  : {'APPROUVÉ' if ok else 'REFUSÉ'}")
        decisions.append({"type": "mcp_approval_response", "approval_request_id": d.id, "approve": ok})
    # On renvoie les décisions dans la MÊME conversation : l'agent reprend là où il s'était arrêté
    reponse = client.responses.create(conversation=conversation.id, input=decisions)

# --- 5. Ce qui s'est passé : la trace, élément par élément ------------------------------------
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
