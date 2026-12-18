"""Lab 2 · Bonus 2 : la source de connaissances et la base Foundry IQ, en code.

Ce que fait le portail (Knowledge > Create a knowledge base > Azure Blob Storage), ici pas à pas :
  1. une SOURCE de connaissances « Blob » : Azure AI Search crée tout seul la chaîne d'ingestion
     (source de données, skillset de découpage et de vectorisation, index, indexeur) ;
  2. on attend la fin de l'ingestion des trois PDF ;
  3. une BASE de connaissances qui regroupe une ou plusieurs sources et sait planifier la requête ;
  4. un appel direct à la base : c'est exactement ce que recevra l'agent quand il appellera
     l'outil MCP « knowledge_base_retrieve ».

Prérequis : 01_creer_ressources.ps1 exécuté (Search, stockage, PDF, rôles), az login.
Lancement (depuis le dossier corrections, .venv activé) :
    python lab-02-foundry-iq/solution/bonus_02_creer_base_foundry_iq.py
    python lab-02-foundry-iq/solution/bonus_02_creer_base_foundry_iq.py --question "Quelles tentes ?"
    python lab-02-foundry-iq/solution/bonus_02_creer_base_foundry_iq.py --interroger     # seulement l'étape 4, en 10 s
    python lab-02-foundry-iq/solution/bonus_02_creer_base_foundry_iq.py --nettoyer
"""

import os
from contextlib import suppress
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    AzureBlobKnowledgeSource,
    AzureBlobKnowledgeSourceParameters,
    AzureOpenAIVectorizerParameters,
    KnowledgeBase,
    KnowledgeBaseAzureOpenAIModel,
    KnowledgeSourceContentExtractionMode,
    KnowledgeSourceReference,
)
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    KnowledgeBaseMessage,
    KnowledgeBaseMessageTextContent,
    KnowledgeBaseRetrievalRequest,
    KnowledgeRetrievalLowReasoningEffort,
    KnowledgeSourceAzureOpenAIVectorizer,
    KnowledgeSourceIngestionParameters,
)

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

SOURCE = "ks-contosoproducts"
BASE = "kb-contoso-produits"
CONTENEUR = "contosoproducts"
RG = os.environ["AZURE_RESOURCE_GROUP"]
SEARCH = os.environ["SEARCH_SERVICE_NAME"]
STOCKAGE = os.environ["STORAGE_ACCOUNT_NAME"]
FOUNDRY = os.environ["FOUNDRY_ACCOUNT_NAME"]
ENDPOINT_SEARCH = f"https://{SEARCH}.search.windows.net"
# Les modèles sont appelés par Azure AI Search via le point de terminaison « OpenAI » de la ressource Foundry
ENDPOINT_MODELES = f"https://{FOUNDRY}.openai.azure.com"

cred = DefaultAzureCredential()
index_client = SearchIndexClient(endpoint=ENDPOINT_SEARCH, credential=cred)


def az(*args: str) -> str:
    """Petit utilitaire : lit un secret avec Azure CLI au moment de l'exécution (rien n'est écrit sur disque)."""
    return subprocess.run(["az", *args, "-o", "tsv"], capture_output=True, text=True, check=True,
                          shell=(os.name == "nt")).stdout.strip()


if "--nettoyer" in sys.argv:
    with suppress(ResourceNotFoundError):
        index_client.delete_knowledge_base(BASE)
    with suppress(ResourceNotFoundError):
        index_client.delete_knowledge_source(SOURCE)  # supprime aussi index, indexeur, skillset, source de données
    print(f"Base {BASE} et source {SOURCE} supprimées.")
    sys.exit(0)

# Niveau Free : le service de recherche n'a PAS d'identité managée. Pour ses appels SORTANTS
# (lire le Blob, appeler les modèles), il utilise donc des clés. En Basic et au-dessus, on remplacerait
# les clés par l'identité managée du service (ResourceId=... et rôles Storage Blob Data Reader,
# Cognitive Services OpenAI User) : c'est la cible en production.
cle_stockage = az("storage", "account", "keys", "list", "-n", STOCKAGE, "-g", RG, "--query", "[0].value")
cle_modeles = az("cognitiveservices", "account", "keys", "list", "-n", FOUNDRY, "-g", RG, "--query", "key1")
chaine_stockage = (f"DefaultEndpointsProtocol=https;AccountName={STOCKAGE};AccountKey={cle_stockage};"
                   "EndpointSuffix=core.windows.net")

embedding = AzureOpenAIVectorizerParameters(
    resource_url=ENDPOINT_MODELES,
    deployment_name=os.environ["EMBEDDING_MODEL_DEPLOYMENT_NAME"],
    model_name="text-embedding-3-small",
    api_key=cle_modeles,
)
# PIÈGE RENCONTRÉ : la base n'accepte qu'une liste fermée de modèles de planification, qui dépend de
# la version d'API d'Azure AI Search. gpt-6-luna est refusé en 2026-10-01 (« Unsupported model type
# in Knowledge Base Model Configuration ») : on utilise un petit modèle de la liste, gpt-5.4-mini.
chat = AzureOpenAIVectorizerParameters(
    resource_url=ENDPOINT_MODELES,
    deployment_name=os.environ["KB_MODEL_DEPLOYMENT_NAME"],
    model_name="gpt-5.4-mini",
    api_key=cle_modeles,
)

# --interroger : la base existe déjà, on saute la création et l'ingestion.
if "--interroger" not in sys.argv:
    # --- 1. La source de connaissances Blob -------------------------------------------------------
    print(f"[1/4] Source de connaissances {SOURCE} (conteneur {CONTENEUR})")
    source = AzureBlobKnowledgeSource(
        name=SOURCE,
        description="Catalogue produits Contoso : tentes, sacs à dos, accessoires de camping",
        azure_blob_parameters=AzureBlobKnowledgeSourceParameters(
            connection_string=chaine_stockage,
            container_name=CONTENEUR,
            ingestion_parameters=KnowledgeSourceIngestionParameters(
                embedding_model=KnowledgeSourceAzureOpenAIVectorizer(azure_open_ai_parameters=embedding),
                content_extraction_mode=KnowledgeSourceContentExtractionMode.MINIMAL,  # texte seulement
                disable_image_verbalization=True,  # pas d'images à décrire dans ces PDF
            ),
        ),
    )
    index_client.create_or_update_knowledge_source(source)
    cree = index_client.get_knowledge_source(SOURCE).azure_blob_parameters.created_resources
    print(f"      Objets générés par Azure AI Search : {dict(cree) if cree else '(en cours)'}")

    # --- 2. Attendre l'ingestion ------------------------------------------------------------------
    print("[2/4] Ingestion des PDF (découpage + vectorisation)…")
    for _ in range(60):
        statut = index_client.get_knowledge_source_status(SOURCE)
        fin = statut.last_synchronization_state
        if fin is not None:
            print(f"      Terminée : {fin.items_updates_processed} document(s) traité(s), "
                  f"{fin.items_updates_failed} échec(s)")
            break
        print(f"      statut : {statut.synchronization_status}…")
        time.sleep(10)
    else:
        sys.exit("L'ingestion n'est pas terminée après 10 minutes : vérifiez l'indexeur dans le portail Azure.")

    # --- 3. La base de connaissances --------------------------------------------------------------
    print(f"[3/4] Base de connaissances {BASE}")
    base = KnowledgeBase(
        name=BASE,
        description="Base produits Contoso, partagée par les agents du support et des ventes",
        knowledge_sources=[KnowledgeSourceReference(name=SOURCE)],
        # Le modèle sert à PLANIFIER la requête (décomposer la question en sous-requêtes) :
        models=[KnowledgeBaseAzureOpenAIModel(azure_open_ai_parameters=chat)],
        retrieval_reasoning_effort=KnowledgeRetrievalLowReasoningEffort(),
        # extractive_data : la base renvoie des extraits cités ; c'est l'agent qui rédige la réponse.
        output_mode="extractiveData",
        retrieval_instructions="Les documents décrivent le catalogue de produits outdoor de Contoso.",
    )
    index_client.create_or_update_knowledge_base(base)

# --- 4. Interroger la base directement : ce que l'agent recevra -------------------------------
question = sys.argv[sys.argv.index("--question") + 1] if "--question" in sys.argv else \
    "Quelles tentes Contoso propose-t-elle pour quatre personnes, et lesquelles sont imperméables ?"
print(f"[4/4] Appel direct de la base : « {question} »")
retrieval = KnowledgeBaseRetrievalClient(endpoint=ENDPOINT_SEARCH, knowledge_base_name=BASE, credential=cred)
resultat = retrieval.retrieve(KnowledgeBaseRetrievalRequest(
    messages=[KnowledgeBaseMessage(role="user", content=[KnowledgeBaseMessageTextContent(text=question)])],
    include_activity=True,
))

print("\n--- Activité (le plan de recherche « agentique ») ---")
for a in resultat.activity or []:
    d = a.as_dict()
    detail = d.get("searchIndexArguments") or d.get("azureBlobArguments") or {}
    print(f"  {d.get('type'):<28} {detail.get('search', '') if isinstance(detail, dict) else ''}"
          f"  {('jetons: ' + str(d['inputTokens'])) if d.get('inputTokens') else ''}")
print("\n--- Références (les documents cités) ---")
for r in resultat.references or []:
    d = r.as_dict()
    print(f"  [{d.get('id')}] {d.get('blobUrl') or d.get('docKey')}  score={d.get('rerankerScore')}")
print("\n--- Contenu renvoyé à l'agent (extrait) ---")
for m in resultat.response or []:
    for c in m.content:
        print("  " + (getattr(c, "text", "") or "")[:700].replace("\n", " ") + "…")
