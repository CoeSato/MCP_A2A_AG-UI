"""Cliente com o SDK oficial: responde à pergunta do servidor (MRTR / elicitation)."""

import asyncio
import os
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters
from mcp.types import ElicitResult

SERVIDOR = str(Path(__file__).with_name("servidor.py"))


async def responder(context, params):
    print(f"\nServidor pergunta: {params.message}")
    uf = input("Sua resposta (UF): ").strip()
    return ElicitResult(action="accept", content={"uf": uf})


async def main():
    servidor = StdioServerParameters(command=sys.executable, args=[SERVIDOR], env=dict(os.environ))
    async with Client(servidor, elicitation_callback=responder) as cliente:
        print("Versão negociada:", cliente.protocol_version)
        r = await cliente.call_tool("buscar_cep_por_rua",
                                    {"cidade": "Passo Fundo", "rua": "General Osório"})
        for bloco in r.content:
            print(bloco.text)


asyncio.run(main())
