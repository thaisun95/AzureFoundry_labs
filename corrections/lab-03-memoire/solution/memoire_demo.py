"""Lab 3 · Mémoire longue durée d'un agent Foundry (préversion).

Ce script suit la documentation Microsoft « Create and use memory in Foundry Agent Service »
et montre trois choses :
  1. l'agent retient une préférence d'Alice d'une conversation à l'autre ;
  2. Bob, autre utilisateur, ne voit pas la mémoire d'Alice (isolation par utilisateur) ;
  3. on peut effacer la mémoire d'un utilisateur, puis tout le magasin.

Prérequis : voir Lab03_Enonce.pdf (rôle Foundry User sur l'identité du projet, deux déploiements).
Lancement (depuis le dossier corrections, .venv activé, après az login) :
    python lab-03-memoire/solution/memoire_demo.py            # démonstration complète, puis nettoyage
    python lab-03-memoire/solution/memoire_demo.py --garder   # garde le magasin et l'agent pour les explorer dans le portail
"""

import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import (
    MemorySearchPreviewTool,
    MemoryStoreDefaultDefinition,
    MemoryStoreDefaultOptions,
    PromptAgentDefinition,
)

load_dotenv(Path(__file__).resolve().parents[3] / ".env")  # .env à la racine du dépôt
GARDER = "--garder" in sys.argv

MAGASIN = "memoire-lab-contoso"
AGENT = "assistant-memoire-lab"
ATTENTE = 65  # secondes : l'extraction des souvenirs est asynchrone

projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
client = projet.get_openai_client()
modele_chat = os.environ["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"]
modele_embedding = os.environ["MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME"]


def etape(titre):
    print(f"\n=== {titre} ===")


def demander(texte, utilisateur):
    """Une nouvelle conversation par appel : seule la mémoire longue durée relie les échanges."""
    conversation = client.conversations.create()
    reponse = client.responses.create(
        input=texte,
        conversation=conversation.id,
        extra_body={"agent_reference": {"name": AGENT, "type": "agent_reference"}},
        extra_headers={"x-memory-user-id": utilisateur},
    )
    print(f"[{utilisateur}] {texte}\n  -> {reponse.output_text}")
    return reponse


etape("1. Création du magasin de mémoire")
options = MemoryStoreDefaultOptions(
    user_profile_enabled=True,      # préférences et faits durables sur l'utilisateur
    chat_summary_enabled=True,      # résumés des conversations passées
    procedural_memory_enabled=False,
    # Ce qu'il NE faut PAS retenir : c'est votre politique de données, écrite noir sur blanc
    user_profile_details="Ne retiens jamais de données sensibles : santé, finances, mots de passe, adresse précise.",
)
magasin = projet.beta.memory_stores.create(
    name=MAGASIN,
    definition=MemoryStoreDefaultDefinition(chat_model=modele_chat, embedding_model=modele_embedding, options=options),
    description="Magasin de mémoire du lab 3",
)
print(f"Magasin créé : {magasin.name}")

etape("2. Création de l'agent avec l'outil de recherche en mémoire")
outil_memoire = MemorySearchPreviewTool(
    memory_store_name=MAGASIN,
    scope="{{$userId}}",  # une mémoire par utilisateur, lue dans l'en-tête x-memory-user-id
    update_delay=1,       # démo : écriture après 1 s d'inactivité (300 s par défaut en production)
)
agent = projet.agents.create_version(
    agent_name=AGENT,
    definition=PromptAgentDefinition(
        model=modele_chat,
        instructions=(
            "Tu es l'assistant de l'équipe Contoso. Réponds en français, en deux phrases au plus. "
            "Utilise ce que tu sais de l'utilisateur pour personnaliser ta réponse, sans inventer."
        ),
        tools=[outil_memoire],
    ),
)
print(f"Agent créé : {agent.name} (version {agent.version})")

etape("3. Alice donne une préférence")
demander("Je travaille sur le site de Lyon et je préfère les réponses sous forme de liste à puces.", "alice")
print(f"Attente de {ATTENTE} s pour l'extraction des souvenirs…")
time.sleep(ATTENTE)

etape("4. Nouvelle conversation d'Alice : l'agent doit se souvenir")
demander("Quel site dois-je surveiller en priorité ? Réponds dans mon format préféré.", "alice")

etape("5. Bob pose la même question : il ne doit rien savoir d'Alice")
demander("Quel site dois-je surveiller en priorité ? Réponds dans mon format préféré.", "bob")

if GARDER:
    print("\n--garder : le magasin et l'agent sont conservés. Supprimez-les ensuite dans le portail ou en relançant sans l'option.")
    sys.exit(0)

etape("6. Effacer la mémoire d'Alice, puis tout le magasin")
projet.beta.memory_stores.delete_scope(name=MAGASIN, scope="alice")
print("Mémoire d'Alice effacée.")
projet.beta.memory_stores.delete(MAGASIN)
print("Magasin supprimé (opération irréversible).")
projet.agents.delete(agent_name=AGENT)
print("Agent supprimé.")
