"""Lab 2 · Exercice 4 · Interroger la base Foundry IQ directement, sans agent.

Fichier À COMPLÉTER (parties « TODO », décrites dans Lab02_Enonce.pdf, exercice 4).

Vous allez voir ce que reçoit l'agent quand il appelle l'outil « knowledge_base_retrieve » :
  - l'ACTIVITÉ : le plan de recherche (la question découpée en sous-requêtes) ;
  - les RÉFÉRENCES : les documents cités, avec leur score ;
  - le CONTENU : les extraits que l'agent lira avant de rédiger.

Authentification : la clé d'administration du service de recherche (SEARCH_API_KEY dans .env) si elle
est renseignée, sinon votre identité Entra (rôle « Search Index Data Reader » nécessaire).

Lancement (depuis la racine du dossier, .venv activé) :
    python lab-02-foundry-iq/code/02_interroger_base.py
    python lab-02-foundry-iq/code/02_interroger_base.py --question "Quels sacs à dos en taille XL ?"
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

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

ENDPOINT_SEARCH = f"https://{os.environ['SEARCH_SERVICE_NAME']}.search.windows.net"
BASE = os.environ.get("KNOWLEDGE_BASE_NAME", "kb-contoso-produits")
cle = os.environ.get("SEARCH_API_KEY", "").strip()
credential = AzureKeyCredential(cle) if cle else DefaultAzureCredential()

question = sys.argv[sys.argv.index("--question") + 1] if "--question" in sys.argv else \
    "Quelles tentes Contoso propose-t-elle pour quatre personnes, et lesquelles sont imperméables ?"
print(f"Base « {BASE} » sur {ENDPOINT_SEARCH}")
print(f"Question : « {question} »")

# --- TODO 1 · Le client de récupération --------------------------------------------------------
# Créez un KnowledgeBaseRetrievalClient avec endpoint=ENDPOINT_SEARCH, knowledge_base_name=BASE
# et credential=credential.
retrieval = ...  # TODO 1

# --- TODO 2 · La requête ----------------------------------------------------------------------
# Appelez retrieval.retrieve(...) avec un KnowledgeBaseRetrievalRequest :
#   - messages : une liste avec UN KnowledgeBaseMessage(role="user", content=[...]) dont le contenu est
#                KnowledgeBaseMessageTextContent(text=question) ;
#   - include_activity=True, pour obtenir le plan de recherche.
resultat = ...  # TODO 2

# --- Fourni · L'activité : la planification, puis une ligne par sous-requête -------------------
print("\n--- Activité (le plan de recherche « agentique ») ---")
for a in resultat.activity or []:
    d = a.as_dict()
    detail = d.get("searchIndexArguments") or d.get("azureBlobArguments") or {}
    recherche = detail.get("search", "") if isinstance(detail, dict) else ""
    jetons = f"jetons : {d['inputTokens']}" if d.get("inputTokens") else ""
    print(f"  {d.get('type'):<28} {recherche}  {jetons}")

# --- TODO 3 · Les références -------------------------------------------------------------------
# Parcourez resultat.references (peut être None) ; pour chaque référence r, d = r.as_dict(), puis
# affichez d["id"], l'URL du document (d.get("blobUrl") ou d.get("docKey")) et d.get("rerankerScore").
print("\n--- Références (les documents cités) ---")
# TODO 3 : écrivez la boucle ici

# --- Fourni · Le contenu renvoyé à l'agent ------------------------------------------------------
print("\n--- Contenu renvoyé à l'agent (début) ---")
taille = 0
for m in resultat.response or []:
    for c in m.content:
        texte = getattr(c, "text", "") or ""
        taille += len(texte)
        print("  " + texte[:600].replace("\n", " ") + "…")
print(f"\nTaille totale renvoyée : {taille} caractères. C'est le contexte injecté à chaque appel de l'agent.")
