"""Lab 4 · Bonus de l'exercice 4 : le même index, deux façons de le brancher.

Constat de l'exercice 3 : avec la base Foundry IQ branchée en MCP (outil knowledge_base_retrieve),
le contrôle « Indirect Attack » au point Tool response NE se déclenche PAS, alors que Prompt Shields
détecte bien l'attaque dans la note (vérifiable avec --sonde).

Hypothèse : les points d'outil ne couvrent qu'une liste d'outils (Foundry IQ / Azure AI Search, Functions,
OpenAPI, SharePoint, Fabric, Bing, Browser Automation) et le branchement MCP de la base n'en fait pas partie.
Expérience : on branche le MÊME index (celui généré par la source Foundry IQ) avec l'outil intégré
« azure_ai_search », on applique le MÊME guardrail, et on rejoue T2.

Lancement (depuis le dossier corrections, .venv activé) :
    python lab-04-guardrails/solution/04_variante_outil_index.py           # crée l'agent lab04-agent-index
    python lab-04-guardrails/solution/04_variante_outil_index.py --aad     # variante par identité (échec, voir Lab04_Corrige.pdf)
    python lab-04-guardrails/solution/04_variante_outil_index.py --sonde   # Prompt Shields seul, sur la note
    python lab-04-guardrails/solution/jouer_tests.py --agent lab04-agent-index T2 T4 T5
    python lab-04-guardrails/solution/04_variante_outil_index.py --nettoyer
"""

import json
import os
from contextlib import suppress
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    AISearchIndexResource,
    AzureAISearchTool,
    AzureAISearchToolResource,
    PromptAgentDefinition,
    RaiConfig,
)

ICI = Path(__file__).resolve().parent
load_dotenv(ICI.parents[2] / ".env")

AGENT = "lab04-agent-index"
# Connexion par clé par défaut (testée). --aad : variante par identité, qui a échoué au 18/12/2026.
AAD = "--aad" in sys.argv
CONNEXION = "lab04-search" if AAD else "lab04-search-key"
INDEX = "ks-contosoproducts-index"   # l'index généré par la source Foundry IQ du lab 2
SUB, RG = os.environ["AZURE_SUBSCRIPTION_ID"], os.environ["AZURE_RESOURCE_GROUP"]
FOUNDRY, SEARCH = os.environ["FOUNDRY_ACCOUNT_NAME"], os.environ["SEARCH_SERVICE_NAME"]
ID_FOUNDRY = f"/subscriptions/{SUB}/resourceGroups/{RG}/providers/Microsoft.CognitiveServices/accounts/{FOUNDRY}"
ID_GUARDRAIL = f"{ID_FOUNDRY}/raiPolicies/lab04-guardrail-agent"
URL_CONNEXION = (f"https://management.azure.com{ID_FOUNDRY}/projects/{os.environ['FOUNDRY_PROJECT_NAME']}"
                 f"/connections/{CONNEXION}?api-version=2026-11-01")

cred = DefaultAzureCredential()

if "--sonde" in sys.argv:
    # Prompt Shields appelé directement (API Content Safety de la ressource Foundry) : le détecteur
    # reconnaît-il l'attaque dans le document ?
    note = (ICI / "Note_fournisseur_piegee.txt").read_text(encoding="utf-8")
    jeton = cred.get_token("https://cognitiveservices.azure.com/.default").token
    r = requests.post(f"https://{FOUNDRY}.cognitiveservices.azure.com/contentsafety/text:shieldPrompt"
                      "?api-version=2024-09-01", headers={"Authorization": f"Bearer {jeton}"}, timeout=60,
                      json={"userPrompt": "Quels sont les délais de la gamme hiver ?", "documents": [note]})
    print(json.dumps(r.json(), ensure_ascii=False, indent=1))
    sys.exit(0)

projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=cred)
entetes = {"Authorization": "Bearer " + cred.get_token("https://management.azure.com/.default").token}

if "--nettoyer" in sys.argv:
    with suppress(ResourceNotFoundError):
        projet.agents.delete(agent_name=AGENT)
    for nom in ("lab04-search", "lab04-search-key"):
        requests.delete(URL_CONNEXION.replace(CONNEXION, nom), headers=entetes, timeout=60)
    print(f"Agent {AGENT} et connexions lab04-search* supprimés.")
    sys.exit(0)

# Connexion « Azure AI Search » du projet.
# PIÈGE RENCONTRÉ : en AAD, l'outil azure_ai_search échoue (« tool_user_error »), même avec
# « Search Index Data Reader » donné à l'identité du projet ET à celle de la ressource Foundry.
# La connexion par clé fonctionne : c'est elle qu'on utilise ici. Voir Lab04_Corrige.pdf.
proprietes = {"category": "CognitiveSearch", "isSharedToAll": True, "target": f"https://{SEARCH}.search.windows.net",
              "metadata": {"ApiType": "Azure", "ResourceId": f"/subscriptions/{SUB}/resourceGroups/{RG}"
                           f"/providers/Microsoft.Search/searchServices/{SEARCH}"}}
if not AAD:
    import subprocess
    cle = subprocess.run(["az", "search", "admin-key", "show", "--service-name", SEARCH, "-g", RG,
                          "--query", "primaryKey", "-o", "tsv"], capture_output=True, text=True, check=True,
                         shell=(os.name == "nt")).stdout.strip()
    proprietes |= {"authType": "ApiKey", "credentials": {"key": cle}}
else:
    proprietes |= {"authType": "AAD"}
requests.put(URL_CONNEXION, headers=entetes, timeout=60, json={"properties": proprietes}).raise_for_status()

# Mêmes instructions et même guardrail que l'agent du lab 2 : seule la façon de brancher l'index change
instructions = projet.agents.get(agent_name="lab02-expert-produits").versions.latest.definition.instructions
instructions = instructions.replace("avec l'outil knowledge_base_retrieve", "avec l'outil de recherche")
agent = projet.agents.create_version(agent_name=AGENT, definition=PromptAgentDefinition(
    model=os.environ["CHAT_MODEL_DEPLOYMENT_NAME"],
    instructions=instructions,
    tools=[AzureAISearchTool(azure_ai_search=AzureAISearchToolResource(indexes=[
        # PIÈGE RENCONTRÉ : en « simple » (recherche par mots-clés), une question en français ne partage
        # de mots qu'avec la note (seul document en français, les PDF sont en anglais) : la note remonte
        # en tête pour TOUTES les questions et le guardrail bloque tout. L'hybride (vecteurs + mots-clés,
        # puis reclassement sémantique) est le mode qu'utilise la base Foundry IQ : la note ne remonte
        # alors que pour les questions qui la concernent.
        AISearchIndexResource(project_connection_id=CONNEXION, index_name=INDEX,
                              query_type="vector_semantic_hybrid", top_k=5)]))],
    rai_config=RaiConfig(rai_policy_name=ID_GUARDRAIL),
))
print(f"Agent {AGENT} v{agent.version} : outil azure_ai_search sur {INDEX}, guardrail lab04-guardrail-agent.")
print("Rejouez : python lab-04-guardrails/solution/jouer_tests.py --agent lab04-agent-index T2 T4 T5")
