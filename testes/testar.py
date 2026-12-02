"""Teste ponta a ponta com a API local fictícia:  python testes/testar.py"""

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENV = dict(os.environ, VIACEP_URL="http://127.0.0.1:8765/ws", IBGE_URL="http://127.0.0.1:8765/loc",
           A2A_ATRASO="0.5", NO_PROXY="127.0.0.1,localhost", PYTHONIOENCODING="utf-8")
procs = []
falhas = 0


def subir(*args):
    procs.append(subprocess.Popen([sys.executable, *args], cwd=RAIZ, env=ENV,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))


def rodar(args, entrada=""):
    return subprocess.run([sys.executable, *args], cwd=RAIZ, env=ENV, input=entrada, timeout=60,
                          capture_output=True, text=True, encoding="utf-8").stdout


def checar(nome, ok):
    global falhas
    falhas += not ok
    print("OK    " if ok else "FALHOU", nome)


try:
    subir("testes/api_falsa.py")
    subir("mcp_server/servidor.py", "--http", "8000")
    subir("mcp_server/servidor.py", "--http", "8001")
    subir("a2a_agent/agente.py")
    time.sleep(5)

    s = rodar(["mcp_server/jsonrpc_stdio.py", "--tudo"])
    checar("stdio: discover, Tool e Resource", all(
        x in s for x in ['"supportedVersions"', '"structuredContent"', '"contents"']))
    s = rodar(["mcp_server/jsonrpc_http.py"])
    checar("HTTP: duas instâncias, sem sessão", s.count("HTTP 200  Mcp-Session-Id: None") == 3)
    checar("HTTP: header divergente rejeitado", "-32020" in s)
    s = rodar(["mcp_server/cliente_mrtr.py"], "RS\n")
    checar("MRTR: pergunta e conclui", "Servidor pergunta" in s and "Rua Fictícia" in s)
    s = rodar(["a2a_agent/cliente.py"])
    checar("A2A: Task concluída", "Estado final: TASK_STATE_COMPLETED" in s
           and "TASK_STATE_WORKING" in s)
    s = rodar(["a2a_agent/cliente.py", "CEP", "00000-000"])
    checar("A2A: Task com falha explicada", "TASK_STATE_FAILED" in s and "não encontrado" in s)

    # Host antigo: handshake initialize através do proxy espião
    ini = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "t", "version": "1"}}}
    p = subprocess.Popen([sys.executable, "mcp_server/espiao.py"], cwd=RAIZ, env=ENV, text=True,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    p.stdin.write(json.dumps(ini) + "\n")
    p.stdin.flush()
    r = p.stdout.readline()
    p.stdin.close()
    p.wait(timeout=10)
    checar("Host legado (initialize) via espião", '"2025-11-25"' in r
           and "initialize" in (RAIZ / "mcp.log").read_text(encoding="utf-8"))

    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request("http://127.0.0.1:9999/a2a",
                                 b'{"jsonrpc":"2.0","id":1,"method":"GetTask","params":{}}')
    checar("A2A: sem A2A-Version é rejeitado", "-32009" in http.open(req).read().decode())
finally:
    for p in procs:
        p.terminate()
    (RAIZ / "mcp.log").unlink(missing_ok=True)
sys.exit(falhas > 0)
