"""Lab 4 · Bonus de l'exercice 3 : créer le guardrail et l'affecter à l'agent du lab 2.

Un guardrail = une ressource « raiPolicy » de la ressource Foundry = une liste de CONTRÔLES.
Chaque contrôle = un risque (name) + un point d'intervention (source) + une action (blocking).

Correspondance entre le portail et l'API (format ContentFilters) :
    Portail (Intervention point)   API (source)
    User input                     Prompt
    Tool call (préversion)         PreToolCall
    Tool response (préversion)     PostToolCall
    Output                         Completion

    Portail (risque)               API (name)
    User prompt attacks            Jailbreak            (Prompt Shields)
    Indirect attacks               Indirect Attack      (Prompt Shields pour documents / XPIA)
    PII                            -> non accepté par l'API au 18/12/2026 : à ajouter dans le portail

Affecter le guardrail à l'agent = créer une NOUVELLE VERSION de l'agent avec
rai_config.rai_policy_name = ID ARM complet du guardrail (un nom court est refusé).
Le guardrail de l'agent REMPLACE alors celui du déploiement de modèle.

Lancement (depuis le dossier corrections, .venv activé) :
    python lab-04-guardrails/solution/02_creer_guardrail.py
    python lab-04-guardrails/solution/02_creer_guardrail.py --retirer   # nouvelle version sans guardrail
"""

import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import PromptAgentDefinition, RaiConfig

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

AGENT = "lab02-expert-produits"
GUARDRAIL = "lab04-guardrail-agent"
ID_GUARDRAIL = (f"/subscriptions/{os.environ['AZURE_SUBSCRIPTION_ID']}/resourceGroups/{os.environ['AZURE_RESOURCE_GROUP']}"
                f"/providers/Microsoft.CognitiveServices/accounts/{os.environ['FOUNDRY_ACCOUNT_NAME']}"
                f"/raiPolicies/{GUARDRAIL}")
URL = f"https://management.azure.com{ID_GUARDRAIL}?api-version=2026-09-15-preview"

cred = DefaultAzureCredential()
projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=cred)
derniere = projet.agents.get(agent_name=AGENT).versions.latest
definition = derniere.definition.as_dict()  # on repart de la version en cours : seul le guardrail change

if "--retirer" in sys.argv:
    definition.pop("rai_config", None)
    v = projet.agents.create_version(agent_name=AGENT, definition=PromptAgentDefinition(definition))
    print(f"Agent {AGENT} v{v.version} : plus de guardrail propre (celui du modèle s'applique).")
    sys.exit(0)


def controle(risque: str, point: str, seuil: str | None = None) -> dict:
    c = {"name": risque, "source": point, "enabled": True, "blocking": True}
    if seuil:
        c["severityThreshold"] = seuil
    return c


# --- 1. Le guardrail -------------------------------------------------------------------------
controles = [
    # Les filtres de contenus habituels, en entrée et en sortie (repris du guardrail par défaut)
    *[controle(r, p, "Medium") for r in ("Hate", "Sexual", "Violence", "Selfharm") for p in ("Prompt", "Completion")],
    controle("Jailbreak", "Prompt"),                    # T1 : attaque directe, point User input
    controle("Indirect Attack", "PostToolCall"),        # T2 : instruction cachée dans la réponse d'un outil
    controle("Protected Material Text", "Completion"),  # sortie : texte protégé (paroles, articles…)
]
jeton = cred.get_token("https://management.azure.com/.default").token
r = requests.put(URL, headers={"Authorization": f"Bearer {jeton}"}, timeout=60, json={
    "properties": {"mode": "Blocking", "basePolicyName": "Microsoft.DefaultV2", "contentFilters": controles}})
if not r.ok:
    sys.exit(f"Création refusée : {r.status_code} {r.text}")
print(f"Guardrail {GUARDRAIL} créé avec {len(controles)} contrôles :")
for c in r.json()["properties"]["contentFilters"]:
    print(f"   {c['name']:<24} @ {c['source']:<13} bloquant={c['blocking']}")

# --- 2. L'affecter à l'agent : nouvelle version, même endpoint ---------------------------------
definition["rai_config"] = RaiConfig(rai_policy_name=ID_GUARDRAIL).as_dict()
v = projet.agents.create_version(agent_name=AGENT, definition=PromptAgentDefinition(definition))
print(f"\nAgent {AGENT} : version {derniere.version} -> {v.version}, guardrail {GUARDRAIL} affecté.")
print("Étape suivante : python lab-04-guardrails/solution/jouer_tests.py")
