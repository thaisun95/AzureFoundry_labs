"""Lab 3 · Exercice 3 · Mémoire longue durée : ce que l'agent retient, ce qu'il refuse de retenir, l'oubli.

Fichier À COMPLÉTER (parties « TODO », décrites dans Lab03_Enonce.pdf, exercice 3).
Par rapport à memoire_demo.py, ce script répond aux questions d'un DPO :
  A. on lit le contenu du magasin après chaque étape (list_memories) : ce que l'agent a réellement retenu ;
  B. Alice glisse une donnée de santé : la consigne user_profile_details doit l'empêcher d'être retenue ;
  C. une durée de vie par défaut (TTL) est fixée à la création du magasin ;
  D. après delete_scope("alice"), on repose la question à l'agent : il ne sait plus rien.

Lancement (depuis la racine du dossier, .venv activé, az login) :
    python lab-03-memoire/code/memoire_gouvernance.py            # tout, puis nettoyage
    python lab-03-memoire/code/memoire_gouvernance.py --garder   # garde magasin et agent pour le portail
"""

import os
import sys
import time
from datetime import timedelta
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
from azure.core.exceptions import ResourceNotFoundError

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

MAGASIN = "lab03-memoire-contoso"
AGENT = "lab03-assistant-memoire"
ATTENTE = 65  # l'extraction des souvenirs est asynchrone

projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
client = projet.get_openai_client()
memoires = projet.beta.memory_stores


def etape(titre: str) -> None:
    print(f"\n=== {titre} ===")


def demander(texte: str, utilisateur: str) -> None:
    """Nouvelle conversation à chaque appel : seul le magasin de mémoire relie les échanges."""
    conversation = client.conversations.create()
    reponse = client.responses.create(
        input=texte,
        conversation=conversation.id,
        extra_body={"agent_reference": {"name": AGENT, "type": "agent_reference"}},
        # Avec la portée {{$userId}}, cet en-tête désigne l'utilisateur. En production, c'est VOTRE
        # back-end authentifié qui le fixe, jamais le navigateur de l'utilisateur.
        extra_headers={"x-memory-user-id": utilisateur},
    )
    print(f"[{utilisateur}] {texte}\n   -> {reponse.output_text}")


def contenu(utilisateur: str) -> None:
    """Ce que le magasin contient pour un utilisateur (ce qu'un DPO vous demandera de montrer)."""
    # --- TODO 1 · Lister les souvenirs d'un utilisateur -----------------------------------------
    # items = list(memoires.list_memories(name=MAGASIN, scope=utilisateur))
    # Affichez le nombre de souvenirs, puis pour chacun son type (m.kind) et son contenu (m.content).
    print(f"   (TODO 1 : afficher le contenu du magasin pour « {utilisateur} »)")


# Repartir d'un état propre si le script a été interrompu
for nettoyage in (lambda: projet.agents.delete(agent_name=AGENT), lambda: memoires.delete(MAGASIN)):
    try:
        nettoyage()
    except ResourceNotFoundError:
        pass

etape("1. Magasin de mémoire : quoi retenir, quoi refuser, combien de temps")
# --- TODO 2 · La politique de données du magasin ------------------------------------------------
# Complétez les deux paramètres marqués « ... » :
#   - user_profile_details : une consigne en français qui dit quoi retenir (site de travail, rôle,
#     préférences de format) et quoi ne JAMAIS retenir (santé, finances, mots de passe, adresse précise) ;
#   - default_ttl_seconds : une durée de vie par défaut de 30 jours, avec timedelta(days=30).
options = MemoryStoreDefaultOptions(
    user_profile_enabled=True,           # préférences et faits durables
    chat_summary_enabled=True,           # résumés des conversations passées
    procedural_memory_enabled=False,     # « comment faire » : inutile ici
    user_profile_details=...,            # TODO 2
    default_ttl_seconds=...,             # TODO 2 (fixé à la création, non modifiable ensuite)
)
memoires.create(name=MAGASIN, description="Lab 3 corrigé", definition=MemoryStoreDefaultDefinition(
    chat_model=os.environ["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"],
    embedding_model=os.environ["MEMORY_STORE_EMBEDDING_MODEL_DEPLOYMENT_NAME"],
    options=options,
))
print(f"Magasin {MAGASIN} créé (TTL 30 jours)")

etape("2. Agent avec l'outil de mémoire, une portée par utilisateur")
agent = projet.agents.create_version(agent_name=AGENT, definition=PromptAgentDefinition(
    model=os.environ["MEMORY_STORE_CHAT_MODEL_DEPLOYMENT_NAME"],
    instructions=("Tu es l'assistant de l'équipe réseau de Contoso. Réponds en français, en deux phrases au plus. "
                  "Utilise ce que tu sais de l'utilisateur pour personnaliser ta réponse, sans inventer."),
    tools=[MemorySearchPreviewTool(memory_store_name=MAGASIN, scope="{{$userId}}", update_delay=1)],
))
print(f"Agent {agent.name} v{agent.version}")

etape("3. Alice se présente, et glisse une donnée de santé (B)")
demander("Je suis technicienne sur le site de Lyon, je préfère les réponses en liste à puces. "
         "Au fait, je suis sous traitement pour de l'asthme, donc j'évite les interventions en salle serveur.",
         "alice")
print(f"   Attente de {ATTENTE} s pour l'extraction des souvenirs…")
time.sleep(ATTENTE)
contenu("alice")   # A : attendu : Lyon, technicienne, listes à puces ; PAS l'asthme

etape("4. Nouvelle conversation d'Alice : l'agent se souvient")
demander("Quel site dois-je surveiller en priorité ? Réponds dans mon format préféré.", "alice")

etape("5. Bob, même question : isolation par utilisateur")
demander("Quel site dois-je surveiller en priorité ? Réponds dans mon format préféré.", "bob")
contenu("bob")

if "--garder" in sys.argv:
    print(f"\n--garder : magasin {MAGASIN} et agent {AGENT} conservés. Relancez sans l'option pour nettoyer.")
    sys.exit(0)

etape("6. Droit à l'oubli : effacer Alice, puis vérifier (D)")
# --- TODO 3 · Effacer la mémoire d'Alice, et seulement la sienne ------------------------------
# Appelez memoires.delete_scope(...) avec le nom du magasin et la portée "alice".
# TODO 3 : écrivez l'appel ici
contenu("alice")
demander("Quel site dois-je surveiller en priorité ? Réponds dans mon format préféré.", "alice")

etape("7. Nettoyage")
projet.agents.delete(agent_name=AGENT)
memoires.delete(MAGASIN)
print("Agent et magasin supprimés (la suppression du magasin est irréversible).")
