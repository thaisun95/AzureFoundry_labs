"""Fonctions partagées par les scripts du lab 6 (fournies complètes)."""
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from azure.identity import DefaultAzureCredential
from azure.ai.projects import AIProjectClient

load_dotenv(Path(__file__).resolve().parents[2] / ".env")  # .env à la racine du dossier

AGENT = os.environ.get("LAB06_AGENT_NAME", "lab06-assistant-docs")
URL_LEARN = "https://learn.microsoft.com/api/mcp"


def client_projet() -> AIProjectClient:
    """Client du projet Foundry. allow_preview=True est nécessaire pour viser l'endpoint d'un agent."""
    try:
        return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                               credential=DefaultAzureCredential(), allow_preview=True)
    except TypeError:  # versions du SDK qui n'ont pas ce paramètre
        return AIProjectClient(endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"], credential=DefaultAzureCredential())


def urls(texte: str) -> set[str]:
    """Les URL learn.microsoft.com d'un texte, sans ancre ni ponctuation finale."""
    trouvees = re.findall(r"https://learn\.microsoft\.com/[^\s\)\]\"'>,]+", texte or "")
    return {u.split("#")[0].rstrip(".;:") for u in trouvees}
