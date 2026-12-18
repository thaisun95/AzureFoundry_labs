"""Teste le serveur MCP Contoso Infra comme le ferait un client MCP (Foundry, Copilot Studio…).

    python tester_serveur.py                         # serveur local sans clé
    python tester_serveur.py https://<tunnel>/mcp    # à travers le tunnel
    MCP_API_KEY=... python tester_serveur.py          # avec la clé API
"""

import asyncio
import json
import os
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
CLE = os.getenv("MCP_API_KEY", "")


async def main():
    entetes = {"x-api-key": CLE} if CLE else {}
    async with streamablehttp_client(URL, headers=entetes) as (lecture, ecriture, _):
        async with ClientSession(lecture, ecriture) as session:
            info = await session.initialize()
            print(f"Connecté à « {info.serverInfo.name} » (protocole {info.protocolVersion})")
            outils = await session.list_tools()
            print("Outils exposés :", ", ".join(t.name for t in outils.tools))
            res = await session.call_tool("obtenir_etat_site", {"code_site": "LYO-02"})
            print("obtenir_etat_site(LYO-02) ->", res.content[0].text)
            res = await session.call_tool("lister_incidents", {"statut": "ouvert"})
            print("lister_incidents(ouvert) ->", json.dumps([c.text for c in res.content], ensure_ascii=False)[:300])


if __name__ == "__main__":
    asyncio.run(main())
