"""Préparation · Vérifie votre poste et votre projet Foundry avant les labs.

Ce script ne crée rien et ne modifie rien. Il vérifie, dans l'ordre :
  1. la version de Python ;
  2. que le fichier .env existe et que les variables essentielles sont renseignées ;
  3. que vous pouvez vous connecter au projet Foundry avec votre identité (az login) ;
  4. que les déploiements de modèles cités dans .env existent dans le projet.

Lancement (depuis la racine du dossier, .venv activé, après az login) :
    python 00-preparation/verifier_environnement.py
"""

import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
OK, KO = "[ OK ]", "[ÉCHEC]"
erreurs = 0


def verifier(condition: bool, message: str, conseil: str = "") -> None:
    global erreurs
    print(f"{OK if condition else KO} {message}")
    if not condition:
        erreurs += 1
        if conseil:
            print(f"         -> {conseil}")


# 1. Python
version = sys.version_info
verifier(version[:2] in ((3, 12), (3, 13)), f"Python {version.major}.{version.minor}",
         "Installez Python 3.13 et recréez l'environnement .venv avec cette version.")

# 2. Le fichier .env
fichier_env = RACINE / ".env"
verifier(fichier_env.exists(), f"Fichier {fichier_env}", "Copiez .env.example en .env, puis renseignez-le.")
try:
    from dotenv import load_dotenv
except ImportError:
    sys.exit(f"{KO} Bibliothèques absentes -> pip install -r requirements.txt")
load_dotenv(fichier_env)

essentielles = ["FOUNDRY_PROJECT_ENDPOINT", "CHAT_MODEL_DEPLOYMENT_NAME", "EMBEDDING_MODEL_DEPLOYMENT_NAME"]
for nom in essentielles:
    valeur = os.environ.get(nom, "")
    verifier(bool(valeur) and "<" not in valeur, f"Variable {nom}", "Renseignez-la dans .env.")

# 3. La connexion au projet
try:
    from azure.identity import DefaultAzureCredential
    from azure.ai.projects import AIProjectClient
    projet = AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())
    deploiements = {d.name: d for d in projet.deployments.list()}
    verifier(True, f"Connexion au projet : {len(deploiements)} déploiement(s) visible(s)")
except Exception as e:  # noqa: BLE001 : on veut afficher toute erreur de connexion telle quelle
    verifier(False, "Connexion au projet Foundry",
             f"az login, puis vérifiez le point de terminaison et votre rôle (Foundry User). Détail : {str(e)[:200]}")
    deploiements = None

# 4. Les déploiements cités dans .env
if deploiements is not None:
    for nom in ["CHAT_MODEL_DEPLOYMENT_NAME", "EMBEDDING_MODEL_DEPLOYMENT_NAME", "KB_MODEL_DEPLOYMENT_NAME"]:
        valeur = os.environ.get(nom, "")
        if not valeur or "<" in valeur:
            continue
        verifier(valeur in deploiements, f"Déploiement {valeur} ({nom})",
                 "Déployez ce modèle dans le projet (Models > Deploy), ou corrigez le nom dans .env.")

print()
print("Tout est prêt." if erreurs == 0 else f"{erreurs} point(s) à corriger avant de commencer.")
sys.exit(1 if erreurs else 0)
