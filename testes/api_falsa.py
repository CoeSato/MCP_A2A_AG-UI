"""API local com dados FICTÍCIOS, só para testar sem internet. Não usar no vídeo."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

END = {"cep": "99010-000", "logradouro": "Rua Fictícia", "bairro": "Bairro Teste",
       "localidade": "Cidade Teste", "uf": "RS"}


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.path
        if "municipios" in p:
            d = [{"nome": "Cidade Teste"}]
        elif "estados" in p:
            d = [{"sigla": "RS", "nome": "Rio Grande do Sul"}]
        elif "/00000000/" in p:
            d = {"erro": "true"}
        elif p.count("/") >= 5:
            d = [END]
        else:
            d = END
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(d).encode())

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("127.0.0.1", 8765), H).serve_forever()
