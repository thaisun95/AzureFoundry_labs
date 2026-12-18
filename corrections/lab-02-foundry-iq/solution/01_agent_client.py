"""Lab 2 · Solution de l'exercice 3 · Une application cliente pour l'agent « expert produits ».

L'agent a été créé dans le portail et branché à la base Foundry IQ (exercices 1 et 2). Sa recherche dans
la base passe par un outil MCP réglé sur « Never auto-approve » : chaque recherche arrive donc dans
l'application sous la forme d'une « mcp_approval_request », que l'utilisateur approuve ou refuse.

Lancement (depuis le dossier corrections, .venv activé, après az login) :
    python lab-02-foundry-iq/solution/01_agent_client.py           # vous posez vos questions
    python lab-02-foundry-iq/solution/01_agent_client.py --auto    # joue les trois questions de test
Commandes dans la boucle : « historique » pour relire l'échange, « quitter » pour sortir.
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

load_dotenv(Path(__file__).resolve().parents[3] / ".env")

AGENT = os.environ.get("AGENT_NAME", "lab02-expert-produits")
QUESTIONS_TEST = [
    "Quels types de tentes Contoso propose-t-elle ?",
    "Quels sacs à dos existent en taille XL ?",
    "Vendez-vous des kayaks ?",  # hors catalogue : l'agent doit dire qu'il ne trouve pas
]

# 1. Connexion au projet, puis client OpenAI lié à l'agent par son nom
projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
agent = projet.agents.get(agent_name=AGENT)
print(f"Agent {agent.name} (version {agent.versions.latest.version})")
client = projet.get_openai_client(agent_name=AGENT)

# 2. Une conversation côté service : elle garde le fil, d'une question à l'autre
conversation = client.conversations.create()
historique: list[tuple[str, str]] = []


def demander(question: str, auto: bool) -> None:
    print(f"\n[vous] {question}")
    historique.append(("vous", question))
    reponse = client.responses.create(conversation=conversation.id, input=question)

    # 3. La boucle d'approbation : zéro, une ou plusieurs demandes, éventuellement en plusieurs vagues
    while demandes := [i for i in reponse.output if i.type == "mcp_approval_request"]:
        decisions = []
        for d in demandes:
            print(f"  ? approbation demandée : {d.server_label}.{d.name}")
            print(f"    arguments : {d.arguments}")
            ok = auto or input("    Approuver ? (o/N) ").strip().lower() in ("o", "oui", "y", "yes")
            print("    -> approuvé" if ok else "    -> refusé")
            decisions.append({"type": "mcp_approval_response", "approval_request_id": d.id, "approve": ok})
        reponse = client.responses.create(conversation=conversation.id, input=decisions)

    # 4. Ce qui a été appelé, puis la réponse
    for a in (i for i in reponse.output if i.type == "mcp_call"):
        etat = "ERREUR " + str(a.error) if getattr(a, "error", None) else "ok"
        print(f"  - outil appelé : {a.name} ({etat}, {len(a.output or '')} caractères renvoyés)")
    print(f"[agent] {reponse.output_text}")
    historique.append(("agent", reponse.output_text))


if "--auto" in sys.argv:
    for q in QUESTIONS_TEST:
        demander(q, auto=True)
else:
    print("Posez votre question (« historique » pour relire, « quitter » pour sortir).")
    while (q := input("> ").strip()).lower() not in ("quitter", "quit", "exit", ""):
        if q.lower() == "historique":
            for qui, texte in historique:
                print(f"  {qui:>5} : {texte[:200]}")
            continue
        demander(q, auto=False)
