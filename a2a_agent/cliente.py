"""Descobre o agente, envia uma mensagem e acompanha a Task até o fim."""

import json
import sys
import time
import urllib.request
import uuid

BASE = "http://127.0.0.1:9999"
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def mostrar(rotulo, dado):
    print(f"\n{rotulo}\n{json.dumps(dado, ensure_ascii=False, indent=2)}", flush=True)


def rpc(url, rid, metodo, params):
    corpo = {"jsonrpc": "2.0", "id": rid, "method": metodo, "params": params}
    mostrar(f">>> POST {url}  (A2A-Version: 1.0)", corpo)
    req = urllib.request.Request(url, json.dumps(corpo).encode(),
                                 {"Content-Type": "application/json", "A2A-Version": "1.0"})
    with http.open(req, timeout=30) as r:
        resposta = json.load(r)
    mostrar("<<< resposta", resposta)
    if "error" in resposta:
        sys.exit(1)
    return resposta["result"]


# 1. Descoberta
with http.open(f"{BASE}/.well-known/agent-card.json", timeout=10) as r:
    card = json.load(r)
mostrar("<<< Agent Card", card)
url = next(i["url"] for i in card["supportedInterfaces"] if i["protocolBinding"] == "JSONRPC")

# 2. SendMessage, sem esperar o término
texto = " ".join(sys.argv[1:]) or "Consulte os CEPs 99010-000 e 01001-000"
tarefa = rpc(url, 1, "SendMessage", {
    "message": {"messageId": str(uuid.uuid4()), "role": "ROLE_USER", "parts": [{"text": texto}]},
    "configuration": {"returnImmediately": True},
})["task"]

# 3. Acompanhamento por polling
rid = 1
while tarefa["status"]["state"] not in ("TASK_STATE_COMPLETED", "TASK_STATE_FAILED"):
    time.sleep(1.5)
    rid += 1
    tarefa = rpc(url, rid, "GetTask", {"id": tarefa["id"]})

print("\nEstado final:", tarefa["status"]["state"])
