"""Lab 6 · Exercice 2 · Évaluer l'agent avec un jeu de test. Fichier À COMPLÉTER : blocs TODO 1 et TODO 2.

Ce que fait le script :
  1. envoie le jeu de test (donnees/jeu_de_test.jsonl) au projet, comme jeu de données versionné ;
  2. définit l'évaluation : trois évaluateurs intégrés, jugés par votre modèle de conversation ;
  3. lance une exécution CONTRE L'AGENT : Foundry pose chaque question à l'agent, récupère sa réponse
     complète (appels d'outils compris), puis applique les évaluateurs ;
  4. attend la fin, affiche le score par évaluateur et par question, et l'URL du rapport dans le portail.

Lancement (racine du dossier, .venv activé ; l'agent de l'exercice 1 doit exister) :
    python lab-06-evaluer-partager/code/02_evaluer_agent.py
    python lab-06-evaluer-partager/code/02_evaluer_agent.py --version 2   # évaluer une version précise
"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from _commun import AGENT, client_projet

JEU = Path(__file__).resolve().parents[1] / "donnees" / "jeu_de_test.jsonl"
JUGE = os.environ["CHAT_MODEL_DEPLOYMENT_NAME"]  # le modèle qui sert de juge
VERSION = sys.argv[sys.argv.index("--version") + 1] if "--version" in sys.argv else None

projet = client_projet()
client = projet.get_openai_client()

# --- 1. Le jeu de test, versionné dans le projet -------------------------------------------------
jeu = projet.datasets.upload_file(name="lab06-jeu-de-test", version=datetime.now().strftime("%Y%m%d%H%M%S"),
                                  file_path=str(JEU))
print(f"Jeu de test envoyé : {jeu.name}, version {jeu.version}")

# --- 2. L'évaluation : quoi lire dans chaque ligne, quels évaluateurs ----------------------------
data_source_config = {
    "type": "custom",
    "item_schema": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "attendu": {"type": "string"}},
        "required": ["query"],
    },
    "include_sample_schema": True,  # donne accès à {{sample.…}} : la réponse produite par l'agent
}
testing_criteria = [
    {   # L'agent a-t-il respecté ses instructions (outil, sources, refus hors périmètre) ?
        "type": "azure_ai_evaluator", "name": "task_adherence", "evaluator_name": "builtin.task_adherence",
        "initialization_parameters": {"deployment_name": JUGE},
        "data_mapping": {"query": "{{item.query}}", "response": "{{sample.output_items}}"},
    },
    # TODO 1 · Ajoutez deux évaluateurs intégrés, sur le modèle du premier :
    #   - "intent_resolution" (evaluator_name "builtin.intent_resolution") : la réponse traite-t-elle l'intention ?
    #     data_mapping : query <- {{item.query}}, response <- {{sample.output_items}} (réponse complète, outils compris)
    #   - "coherence" (evaluator_name "builtin.coherence") : la réponse est-elle claire ?
    #     data_mapping : query <- {{item.query}}, response <- {{sample.output_text}} (le texte seul)
    #   Les deux sont jugés par un modèle : initialization_parameters {"deployment_name": JUGE}.
]
evaluation = client.evals.create(name="lab06-qualite-agent", data_source_config=data_source_config,
                                 testing_criteria=testing_criteria)
print(f"Évaluation créée : {evaluation.id}")

# --- 3. L'exécution contre l'agent ---------------------------------------------------------------
cible = {"type": "azure_ai_agent", "name": AGENT}
if VERSION:
    cible["version"] = VERSION  # sans version : la dernière
# TODO 2 · Lancez l'exécution contre l'agent : client.evals.runs.create(eval_id=..., name=..., data_source={...})
#   data_source :
#     "type"           : "azure_ai_target_completions"  (Foundry pose les questions à une cible, puis évalue)
#     "source"         : {"type": "file_id", "id": jeu.id}
#     "input_messages" : {"type": "template", "template": [ un message "user" dont le contenu est
#                         {"type": "input_text", "text": "{{item.query}}"} ]}
#     "target"         : cible
run = None  # à remplacer
print(f"Exécution lancée : {run.id} (quelques minutes pour 8 questions)")

# --- 4. Attendre, puis lire les résultats --------------------------------------------------------
while run.status not in ("completed", "failed", "canceled"):
    time.sleep(10)
    run = client.evals.runs.retrieve(run_id=run.id, eval_id=evaluation.id)
    print(f"  … {run.status}")

print(f"\nStatut : {run.status}")
for r in getattr(run, "per_testing_criteria_results", None) or []:
    print(f"  {r.testing_criteria:<20} réussis {r.passed}, échoués {r.failed}")

print("\n--- Détail par question ---")
for ligne in client.evals.runs.output_items.list(run_id=run.id, eval_id=evaluation.id):
    question = (ligne.datasource_item or {}).get("query", "")[:70]
    verdicts = ", ".join(f"{r.name}={'OK' if r.passed else 'KO'}({r.score})" for r in (ligne.results or []))
    print(f"  {question:<72} {verdicts}")

print(f"\nRapport dans le portail : {run.report_url}")
