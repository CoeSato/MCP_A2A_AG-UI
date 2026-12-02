"""Agente A2A 1.0 mínimo (binding JSON-RPC), escrito direto sobre HTTP, sem o a2a-sdk.

Skill: recebe um texto com CEPs e devolve um relatório. Para obter os dados ele
atua como CLIENTE MCP do nosso servidor (A2A entre agentes, MCP para ferramentas).
"""

import asyncio
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import uvicorn
from mcp import Client, StdioServerParameters
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

PORTA = int(os.getenv("A2A_PORT", "9999"))
ATRASO = float(os.getenv("A2A_ATRASO", "2"))  # só para os estados serem visíveis
SERVIDOR_MCP = str(Path(__file__).parent.parent / "mcp_server" / "servidor.py")
TERMINAIS = {"TASK_STATE_COMPLETED", "TASK_STATE_FAILED"}

CARD = {
    "name": "Agente de Endereços",
    "description": "Gera um relatório de endereços a partir de CEPs.",
    "version": "1.0.0",
    "supportedInterfaces": [{"url": f"http://127.0.0.1:{PORTA}/a2a",
                             "protocolBinding": "JSONRPC", "protocolVersion": "1.0"}],
    "capabilities": {"streaming": False, "pushNotifications": False},
    "defaultInputModes": ["text/plain"],
    "defaultOutputModes": ["application/json"],
    "skills": [{"id": "relatorio-ceps", "name": "Relatório de CEPs",
                "description": "Consulta um ou mais CEPs.", "tags": ["cep", "endereco"],
                "examples": ["Consulte os CEPs 99010-000 e 01001-000"]}],
}

tarefas: dict[str, dict] = {}       # em memória: some ao reiniciar
execucoes: dict[str, asyncio.Task] = {}


def mudar_estado(tarefa, estado, texto=None):
    status = {"state": estado, "timestamp": datetime.now(timezone.utc).isoformat()}
    if texto:
        status["message"] = {"messageId": str(uuid.uuid4()), "role": "ROLE_AGENT",
                             "parts": [{"text": texto}]}
    tarefa["status"] = status
    print(f"[task {tarefa['id'][:8]}] {estado}", flush=True)


async def executar(tarefa, texto):
    try:
        await asyncio.sleep(ATRASO)
        mudar_estado(tarefa, "TASK_STATE_WORKING", "Consultando CEPs via MCP...")
        await asyncio.sleep(ATRASO)
        ceps = re.findall(r"\b\d{5}-?\d{3}\b", texto)[:5]
        if not ceps:
            raise ValueError("Nenhum CEP encontrado na mensagem.")
        resultados, falha = [], None
        mcp = StdioServerParameters(command=sys.executable, args=[SERVIDOR_MCP],
                                    env=dict(os.environ))
        async with Client(mcp) as cliente:
            for cep in ceps:
                r = await cliente.call_tool("consultar_cep", {"cep": cep})
                if r.is_error:
                    falha = r.content[0].text
                    break
                resultados.append(r.structured_content)
        # Levantado fora do "async with" para não virar ExceptionGroup.
        if falha:
            raise ValueError(falha)
        tarefa["artifacts"] = [{"artifactId": str(uuid.uuid4()), "name": "relatorio",
                                "parts": [{"data": {"enderecos": resultados},
                                           "mediaType": "application/json"}]}]
        mudar_estado(tarefa, "TASK_STATE_COMPLETED")
    except Exception as erro:  # a falha vira estado da Task, não erro HTTP
        mudar_estado(tarefa, "TASK_STATE_FAILED", str(erro))


class ErroRPC(Exception):
    def __init__(self, codigo, mensagem):
        self.codigo, self.mensagem = codigo, mensagem


async def send_message(params):
    msg = params.get("message")
    if not isinstance(msg, dict) or not msg.get("messageId") or msg.get("role") != "ROLE_USER":
        raise ErroRPC(-32602, "message precisa de messageId e role ROLE_USER")
    if msg.get("taskId"):
        raise ErroRPC(-32004, "Este agente não continua tarefas existentes")
    texto = " ".join(p.get("text", "") for p in msg.get("parts", []))
    tarefa = {"id": str(uuid.uuid4()), "contextId": msg.get("contextId") or str(uuid.uuid4()),
              "history": [msg]}
    tarefas[tarefa["id"]] = tarefa
    mudar_estado(tarefa, "TASK_STATE_SUBMITTED")
    execucoes[tarefa["id"]] = asyncio.create_task(executar(tarefa, texto))
    # Padrão da especificação: bloquear até terminar, salvo returnImmediately=true.
    if not (params.get("configuration") or {}).get("returnImmediately"):
        await asyncio.shield(execucoes[tarefa["id"]])
    return {"task": tarefa}


async def get_task(params):
    tarefa = tarefas.get(params.get("id"))
    if not tarefa:
        raise ErroRPC(-32001, "Task não encontrada")
    return tarefa


METODOS = {"SendMessage": send_message, "GetTask": get_task}


async def agent_card(request):
    return JSONResponse(CARD)


async def rpc(request):
    rid = None
    try:
        try:
            corpo = await request.json()
        except json.JSONDecodeError:
            raise ErroRPC(-32700, "JSON inválido")
        if not isinstance(corpo, dict) or corpo.get("jsonrpc") != "2.0":
            raise ErroRPC(-32600, "Requisição JSON-RPC inválida")
        rid = corpo.get("id")
        if request.headers.get("A2A-Version") != "1.0":
            raise ErroRPC(-32009, "Versão não suportada: envie A2A-Version: 1.0")
        metodo = METODOS.get(corpo.get("method"))
        if not metodo:
            raise ErroRPC(-32601, "Método não implementado")
        resultado = await metodo(corpo.get("params") or {})
        return JSONResponse({"jsonrpc": "2.0", "id": rid, "result": resultado})
    except ErroRPC as e:
        return JSONResponse({"jsonrpc": "2.0", "id": rid,
                             "error": {"code": e.codigo, "message": e.mensagem}})


app = Starlette(routes=[Route("/.well-known/agent-card.json", agent_card),
                        Route("/a2a", rpc, methods=["POST"])])

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORTA)
