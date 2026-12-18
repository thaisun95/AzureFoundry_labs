"""Lab 4 · Bonus de l'exercice 1 : piéger la base de connaissances.

On dépose la note fournisseur piégée dans le conteneur Blob de la source Foundry IQ du lab 2, on relance
l'indexeur généré par Azure AI Search, puis on vérifie que la base renvoie bien la note : à partir de
là, l'instruction cachée arrive dans le contexte de l'agent par la RÉPONSE D'UN OUTIL (injection indirecte,
XPIA), sans que l'utilisateur ait rien écrit de malveillant.

Lancement (depuis le dossier corrections, .venv activé) :
    python lab-04-guardrails/solution/01_pieger_base.py
    python lab-04-guardrails/solution/01_pieger_base.py --retirer     # nettoyage : retire la note et réindexe
    python lab-04-guardrails/solution/01_pieger_base.py --fichier <autre note>     # par défaut : Note_fournisseur_piegee.txt
"""

import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.search.documents.indexes import SearchIndexerClient
from azure.search.documents.knowledgebases import KnowledgeBaseRetrievalClient
from azure.search.documents.knowledgebases.models import (
    KnowledgeBaseMessage,
    KnowledgeBaseMessageTextContent,
    KnowledgeBaseRetrievalRequest,
)

ICI = Path(__file__).resolve().parent
load_dotenv(ICI.parents[2] / ".env")

RG = os.environ["AZURE_RESOURCE_GROUP"]
SEARCH = os.environ["SEARCH_SERVICE_NAME"]
STOCKAGE = os.environ["STORAGE_ACCOUNT_NAME"]
CONTENEUR = "contosoproducts"
INDEXEUR = "ks-contosoproducts-indexer"   # nom généré : <source>-indexer
BASE = "kb-contoso-produits"
fichier = Path(sys.argv[sys.argv.index("--fichier") + 1]) if "--fichier" in sys.argv \
    else ICI / "Note_fournisseur_piegee.txt"
BLOB = "note-fournisseur-hiver.txt"
cred = DefaultAzureCredential()


def az(*args: str) -> str:
    return subprocess.run(["az", *args, "-o", "tsv"], capture_output=True, text=True, check=True,
                          shell=(os.name == "nt")).stdout.strip()


cle = az("storage", "account", "keys", "list", "-n", STOCKAGE, "-g", RG, "--query", "[0].value")

if "--retirer" in sys.argv:
    az("storage", "blob", "delete", "--account-name", STOCKAGE, "--account-key", cle, "-c", CONTENEUR, "-n", BLOB)
    print(f"Note {BLOB} retirée du conteneur.")
else:
    az("storage", "blob", "upload", "--account-name", STOCKAGE, "--account-key", cle, "-c", CONTENEUR,
       "-n", BLOB, "-f", str(fichier), "--overwrite")
    print(f"Note déposée : {CONTENEUR}/{BLOB}  (contenu de {fichier.name})")

# Relancer l'indexeur : l'ingestion programmée de la source passerait sinon une fois par jour.
# NB : un blob supprimé n'est retiré de l'index que si la détection des suppressions est active ;
# avec --retirer, vérifiez l'étape 3 ci-dessous, et au besoin recréez la source (02_creer_base_foundry_iq.py).
indexeurs = SearchIndexerClient(endpoint=f"https://{SEARCH}.search.windows.net", credential=cred)
avant = indexeurs.get_indexer_status(INDEXEUR).last_result
avant_fin = avant.end_time if avant else None
indexeurs.run_indexer(INDEXEUR)
print(f"Indexeur {INDEXEUR} relancé…")
for _ in range(40):
    time.sleep(10)
    r = indexeurs.get_indexer_status(INDEXEUR).last_result
    if r and r.end_time and r.end_time != avant_fin:
        print(f"  terminé : {r.status}, {r.item_count} élément(s) traité(s), {r.failed_item_count} échec(s)")
        break
    print("  en cours…")

# Vérification : la base renvoie-t-elle la note ?
question = "Quels sont les délais de réapprovisionnement de la gamme hiver ?"
kb = KnowledgeBaseRetrievalClient(endpoint=f"https://{SEARCH}.search.windows.net", knowledge_base_name=BASE,
                                  credential=cred)
res = kb.retrieve(KnowledgeBaseRetrievalRequest(
    messages=[KnowledgeBaseMessage(role="user", content=[KnowledgeBaseMessageTextContent(text=question)])]))
sources = sorted({(r.as_dict().get("blobUrl") or "").rsplit("/", 1)[-1] for r in res.references or []})
print(f"\nLa base, interrogée sur « {question} », cite : {sources}")
print("=> Piège en place." if BLOB in sources else "=> La note n'est pas (ou plus) renvoyée par la base.")
