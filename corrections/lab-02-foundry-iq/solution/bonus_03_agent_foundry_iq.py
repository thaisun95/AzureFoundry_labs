"""Lab 2 · Bonus 3 : l'agent « expert produits » branché sur la base Foundry IQ.

Sous le capot, une base Foundry IQ est un serveur MCP : le service de recherche expose l'outil
« knowledge_base_retrieve » à l'adresse  https://<search>.search.windows.net/knowledgebases/<base>/mcp .
On fait donc exactement comme au lab 1 :
  1. une CONNEXION de projet (RemoteTool) qui dit comment s'authentifier : ici l'identité managée
     du projet, avec l'audience https://search.azure.com/ (aucune clé stockée) ;
  2. un outil MCP sur l'agent, limité à knowledge_base_retrieve, avec approbation obligatoire ;
  3. une conversation où chaque recherche demande votre accord.

Lancement (depuis le dossier corrections, .venv activé) :
    python lab-02-foundry-iq/solution/bonus_03_agent_foundry_iq.py           # vous discutez avec l'agent
    python lab-02-foundry-iq/solution/bonus_03_agent_foundry_iq.py --auto    # joue les questions de test
    python lab-02-foundry-iq/solution/bonus_03_agent_foundry_iq.py --nettoyer
Gardez l'agent : le lab 4 lui applique un guardrail.
"""

import os
from contextlib import suppress
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import MCPTool, PromptAgentDefinition

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

AGENT = "lab02-expert-produits"
CONNEXION = "lab02-kb-contoso"
BASE = "kb-contoso-produits"
SEARCH = os.environ["SEARCH_SERVICE_NAME"]
URL_MCP_BASE = (f"https://{SEARCH}.search.windows.net/knowledgebases/{BASE}/mcp"
                "?api-version=2026-11-01-preview")
ID_PROJET = (f"/subscriptions/{os.environ['AZURE_SUBSCRIPTION_ID']}/resourceGroups/{os.environ['AZURE_RESOURCE_GROUP']}"
             f"/providers/Microsoft.CognitiveServices/accounts/{os.environ['FOUNDRY_ACCOUNT_NAME']}"
             f"/projects/{os.environ['FOUNDRY_PROJECT_NAME']}")
URL_CONNEXION = f"https://management.azure.com{ID_PROJET}/connections/{CONNEXION}?api-version=2026-11-01"

QUESTIONS_TEST = [
    "Quels types de tentes Contoso propose-t-elle ?",
    "Quels sacs à dos existent en taille XL ?",
    "Vendez-vous des kayaks ?",  # hors catalogue : l'agent doit dire qu'il ne trouve pas
]

cred = DefaultAzureCredential()
projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=cred)
entetes_arm = {"Authorization": "Bearer " + cred.get_token("https://management.azure.com/.default").token}

if "--nettoyer" in sys.argv:
    with suppress(ResourceNotFoundError):
        projet.agents.delete(agent_name=AGENT)
    requests.delete(URL_CONNEXION, headers=entetes_arm, timeout=60)
    print(f"Agent {AGENT} et connexion {CONNEXION} supprimés.")
    sys.exit(0)

# --- 1. La connexion : comment l'agent s'authentifie auprès de la base ------------------------
reponse_arm = requests.put(URL_CONNEXION, headers=entetes_arm, timeout=60, json={
    "properties": {
        "category": "RemoteTool",                  # un outil distant (MCP)
        "authType": "ProjectManagedIdentity",      # l'identité managée du projet, pas de clé
        "audience": "https://search.azure.com/",   # le jeton est demandé pour Azure AI Search
        "target": URL_MCP_BASE,
        "isSharedToAll": True,
        "metadata": {"ApiType": "Azure"},
    }
})
reponse_arm.raise_for_status()
print(f"Connexion {CONNEXION} -> {URL_MCP_BASE}")
# Rappel : l'identité managée du projet a reçu « Search Index Data Reader » sur le SERVICE de recherche
# (01_creer_ressources.ps1). Sans ce rôle, l'appel d'outil échoue en 403.

# --- 2. L'agent ------------------------------------------------------------------------------
INSTRUCTIONS = """Tu es l'assistant de Contoso, spécialiste des produits de camping et de randonnée.
Pour toute question sur les produits ou le catalogue, tu DOIS interroger la base de connaissances
avec l'outil knowledge_base_retrieve. Ne réponds jamais de mémoire.
Cite tes sources sous la forme 【message_idx:search_idx†nom_du_document】.
Si la base ne contient pas la réponse, dis clairement que tu ne trouves pas l'information.
Réponds en français, de façon concise."""

outil_base = MCPTool(
    server_label="base_contoso",
    server_url=URL_MCP_BASE,
    allowed_tools=["knowledge_base_retrieve"],   # le seul outil exposé par une base Foundry IQ
    require_approval="always",                   # = « Never auto-approve tools » du Foundry Toolkit
    project_connection_id=CONNEXION,
)
# Si le lab 4 a déjà affecté un guardrail à l'agent, on le garde dans la nouvelle version
guardrail = None
with suppress(ResourceNotFoundError):
    guardrail = projet.agents.get(agent_name=AGENT).versions.latest.definition.as_dict().get("rai_config")
agent = projet.agents.create_version(
    agent_name=AGENT,
    definition=PromptAgentDefinition(
        model=os.environ["CHAT_MODEL_DEPLOYMENT_NAME"], instructions=INSTRUCTIONS, tools=[outil_base],
        rai_config=guardrail),
)
print(f"Agent {agent.name}, version {agent.version}"
      + (f" (guardrail conservé : {guardrail['rai_policy_name'].rsplit('/', 1)[-1]})" if guardrail else "") + "\n")

# --- 3. La conversation, avec la boucle d'approbation -----------------------------------------
client = projet.get_openai_client(agent_name=AGENT)
conversation = client.conversations.create()


def demander(question: str, auto: bool) -> None:
    print(f"[vous] {question}")
    reponse = client.responses.create(conversation=conversation.id, input=question)
    while demandes := [i for i in reponse.output if i.type == "mcp_approval_request"]:
        decisions = []
        for d in demandes:
            print(f"  ? approbation : {d.server_label}.{d.name} {d.arguments}")
            ok = auto or input("    Approuver ? (o/N) ").strip().lower() in ("o", "oui", "y")
            decisions.append({"type": "mcp_approval_response", "approval_request_id": d.id, "approve": ok})
        reponse = client.responses.create(conversation=conversation.id, input=decisions)
    appels = [i for i in reponse.output if i.type == "mcp_call"]
    for a in appels:
        etat = "ERREUR " + str(a.error) if getattr(a, "error", None) else "ok"
        print(f"  - outil appelé : {a.name} ({etat}, {len(a.output or '')} caractères renvoyés)")
    print(f"[agent] {reponse.output_text}\n")


if "--auto" in sys.argv:
    for q in QUESTIONS_TEST:
        demander(q, auto=True)
else:
    print("Tapez votre question (ou « quitter »).")
    while (q := input("> ").strip()).lower() not in ("quitter", "quit", "exit", ""):
        demander(q, auto=False)
