# Corrections

À ouvrir après avoir cherché. Chaque lab contient un guide de résolution en PDF et un dossier `solution/` avec les
fichiers complets, sous le même nom que dans l'énoncé.

| Lab | Guide | Dans `solution/` |
|---|---|---|
| 1 · Outils MCP | [Corrigé 1](lab-01-mcp/Lab01_Corrige.pdf) | Les deux fichiers complets, et un script qui lance le serveur et le tunnel |
| 2 · Foundry IQ | [Corrigé 2](lab-02-foundry-iq/Lab02_Corrige.pdf) | Les deux fichiers complets, et trois bonus pour tout créer en code |
| 3 · Mémoire | [Corrigé 3](lab-03-memoire/Lab03_Corrige.pdf) | `memoire_gouvernance.py` complet |
| 4 · Guardrails | [Corrigé 4](lab-04-guardrails/Lab04_Corrige.pdf) | L'outil de test, et les étapes du portail refaites en code |
| 5 · Infrastructure | [Corrigé 5](lab-05-infra-reseau-prive/Lab05_Corrige.pdf) | La fiche de conception corrigée et un script de vérification |
| 6 · Évaluer et partager | [Corrigé 6](lab-06-evaluer-partager/Lab06_Corrige.pdf) | L'évaluation et l'appel de l'endpoint, complets |

## Lancer une solution

Les scripts utilisent le `.env` et le `.venv` de la racine du dépôt : rien à copier. Depuis la racine :

```powershell
.\.venv\Scripts\Activate.ps1
cd corrections
python lab-01-mcp/solution/01_agent_mcp_public.py --auto
```

Les commandes des guides se lancent toutes depuis ce dossier `corrections`.

## Nettoyer

`.\nettoyer_tout.ps1` supprime les agents, la base, **le service de recherche et le compte de stockage** indiqués dans
votre `.env`. Il demande une confirmation avant de commencer.
