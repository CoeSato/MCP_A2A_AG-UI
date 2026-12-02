"""Fala MCP "na unha" por stdio e imprime cada mensagem JSON-RPC (sem SDK no cliente)."""

import json
import subprocess
import sys
from pathlib import Path

SERVIDOR = str(Path(__file__).with_name("servidor.py"))
# Sem handshake: toda requisição leva versão e capacidades em _meta.
META = {
    "io.modelcontextprotocol/protocolVersion": "2026-07-28",
    "io.modelcontextprotocol/clientCapabilities": {},
    "io.modelcontextprotocol/clientInfo": {"name": "cliente-na-unha", "version": "1.0"},
}
PASSOS = [
    ("server/discover", {}),
    ("tools/list", {}),
    ("tools/call", {"name": "consultar_cep", "arguments": {"cep": "99010-000"}}),
    ("resources/list", {}),
    ("resources/read", {"uri": "ibge://estados"}),
]


def mostrar(rotulo, msg):
    texto = json.dumps(msg, ensure_ascii=False, indent=2)
    if len(texto) > 2500 and "--tudo" not in sys.argv:
        texto = texto[:2500] + "\n  ... (cortado; use --tudo)"
    print(f"\n{rotulo}\n{texto}", flush=True)


proc = subprocess.Popen([sys.executable, SERVIDOR], stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE, text=True, encoding="utf-8")
for i, (metodo, params) in enumerate(PASSOS, 1):
    if "--pausa" in sys.argv:
        input(f"\n[Enter] para enviar {metodo} ")
    req = {"jsonrpc": "2.0", "id": i, "method": metodo, "params": {**params, "_meta": META}}
    mostrar(">>> CLIENTE -> SERVIDOR", req)
    proc.stdin.write(json.dumps(req) + "\n")
    proc.stdin.flush()
    while True:
        linha = proc.stdout.readline()
        if not linha:
            sys.exit("O servidor encerrou sem responder.")
        resp = json.loads(linha)
        mostrar("<<< SERVIDOR -> CLIENTE", resp)
        if resp.get("id") == i:
            break
proc.stdin.close()
proc.wait(timeout=5)
