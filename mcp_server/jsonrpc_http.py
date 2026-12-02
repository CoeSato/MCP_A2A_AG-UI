"""Mostra o Streamable HTTP sem estado: alterna requisições entre duas instâncias.

Antes, em dois terminais:
    python mcp_server/servidor.py --http 8000
    python mcp_server/servidor.py --http 8001
"""

import json
import urllib.error
import urllib.request

VERSAO = "2026-07-28"
META = {
    "io.modelcontextprotocol/protocolVersion": VERSAO,
    "io.modelcontextprotocol/clientCapabilities": {},
}
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def enviar(porta, rid, metodo, params, nome=None, cabecalho_metodo=None):
    corpo = {"jsonrpc": "2.0", "id": rid, "method": metodo, "params": {**params, "_meta": META}}
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": VERSAO,
        "Mcp-Method": cabecalho_metodo or metodo,
    }
    if nome:
        headers["Mcp-Name"] = nome
    print(f"\n>>> POST http://127.0.0.1:{porta}/mcp")
    for k, v in headers.items():
        print(f"    {k}: {v}")
    print(json.dumps(corpo, ensure_ascii=False))
    req = urllib.request.Request(f"http://127.0.0.1:{porta}/mcp",
                                 json.dumps(corpo).encode(), headers)
    try:
        with http.open(req, timeout=20) as r:
            status, texto, sessao = r.status, r.read().decode(), r.headers.get("Mcp-Session-Id")
    except urllib.error.HTTPError as e:
        status, texto, sessao = e.code, e.read().decode(), e.headers.get("Mcp-Session-Id")
    print(f"<<< HTTP {status}  Mcp-Session-Id: {sessao}")
    print(texto[:1500])


cep = {"name": "consultar_cep", "arguments": {"cep": "99010-000"}}
enviar(8000, 1, "tools/list", {})
enviar(8001, 2, "tools/call", cep, nome="consultar_cep")   # outra instância, sem handshake
enviar(8000, 3, "tools/call", cep, nome="consultar_cep")
print("\n=== Erro proposital: header diz uma coisa, corpo diz outra ===")
enviar(8001, 4, "tools/call", cep, nome="consultar_cep", cabecalho_metodo="tools/list")
