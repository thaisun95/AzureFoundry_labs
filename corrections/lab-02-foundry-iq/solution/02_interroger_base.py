"""Lab 2 · Solution de l'exercice 4 · Interroger la base Foundry IQ directement, sans agent.

C'est exactement ce que reçoit l'agent quand il appelle l'outil « knowledge_base_retrieve » :
  - l'ACTIVITÉ : le plan de recherche (la question découpée en sous-requêtes) et les jetons consommés ;
  - les RÉFÉRENCES : les documents cités, avec leur score de reclassement ;
  - le CONTENU : les extraits que l'agent lira avant de rédiger sa réponse.

Authentification : la clé d'administration du service de recherche (SEARCH_API_KEY dans .env) si elle
est renseignée, sinon votre identité Entra (rôle « Search Index Data Reader » nécessaire).

Lancement (depuis le dossier corrections, .venv activé) :
    python lab-02-foundry-iq/solution/02_interroger_base.py
    python lab-02-foundry-iq/solution/02_interroger_base.py --question "Quels sacs à dos en taille XL ?"
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.identity import DefaultAzureCredential
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    KnowledgeBaseMessage,
    KnowledgeBaseMessageTextContent,
    KnowledgeBaseRetrievalRequest,
)

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

ENDPOINT_SEARCH = f"https://{os.environ['SEARCH_SERVICE_NAME']}.search.windows.net"
BASE = os.environ.get("KNOWLEDGE_BASE_NAME", "kb-contoso-produits")
cle = os.environ.get("SEARCH_API_KEY", "").strip()
credential = AzureKeyCredential(cle) if cle else DefaultAzureCredential()

question = sys.argv[sys.argv.index("--question") + 1] if "--question" in sys.argv else \
    "Quelles tentes Contoso propose-t-elle pour quatre personnes, et lesquelles sont imperméables ?"
print(f"Base « {BASE} » sur {ENDPOINT_SEARCH}")
print(f"Question : « {question} »")

# 1. Le client de récupération est lié à UNE base de connaissances
retrieval = KnowledgeBaseRetrievalClient(endpoint=ENDPOINT_SEARCH, knowledge_base_name=BASE, credential=credential)

# 2. La requête : une liste de messages (comme une conversation), et la demande de l'activité détaillée
resultat = retrieval.retrieve(KnowledgeBaseRetrievalRequest(
    messages=[KnowledgeBaseMessage(role="user", content=[KnowledgeBaseMessageTextContent(text=question)])],
    include_activity=True,
))

# 3. L'activité : la planification par le modèle, puis une ligne par sous-requête lancée sur une source
print("\n--- Activité (le plan de recherche « agentique ») ---")
for a in resultat.activity or []:
    d = a.as_dict()
    detail = d.get("searchIndexArguments") or d.get("azureBlobArguments") or {}
    recherche = detail.get("search", "") if isinstance(detail, dict) else ""
    jetons = f"jetons : {d['inputTokens']}" if d.get("inputTokens") else ""
    print(f"  {d.get('type'):<28} {recherche}  {jetons}")

# 4. Les références : les documents d'où viennent les extraits
print("\n--- Références (les documents cités) ---")
for r in resultat.references or []:
    d = r.as_dict()
    print(f"  [{d.get('id')}] {d.get('blobUrl') or d.get('docKey')}  score={d.get('rerankerScore')}")

# 5. Le contenu renvoyé : ce que l'agent lit avant de rédiger
print("\n--- Contenu renvoyé à l'agent (début) ---")
taille = 0
for m in resultat.response or []:
    for c in m.content:
        texte = getattr(c, "text", "") or ""
        taille += len(texte)
        print("  " + texte[:600].replace("\n", " ") + "…")
print(f"\nTaille totale renvoyée : {taille} caractères. C'est le contexte injecté à chaque appel de l'agent.")
