"""Proxy stdio: fica entre o Host e o servidor e grava o JSON-RPC em mcp.log.

Configure o Host para executar este arquivo no lugar de servidor.py.
"""

import subprocess
import sys
import threading
from pathlib import Path

AQUI = Path(__file__).parent
LOG = open(AQUI.parent / "mcp.log", "ab", buffering=0)
trava = threading.Lock()


def repassar(origem, destino, rotulo):
    for linha in iter(origem.readline, b""):
        with trava:
            LOG.write(rotulo + linha)
        destino.write(linha)
        destino.flush()
    if rotulo.startswith(b">>>"):
        destino.close()


proc = subprocess.Popen([sys.executable, str(AQUI / "servidor.py")],
                        stdin=subprocess.PIPE, stdout=subprocess.PIPE)
threading.Thread(target=repassar, args=(sys.stdin.buffer, proc.stdin, b">>> "),
                 daemon=True).start()
repassar(proc.stdout, sys.stdout.buffer, b"<<< ")
sys.exit(proc.wait())
