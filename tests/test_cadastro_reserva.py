import os, sys, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import resultados_varejo as rv
d = tempfile.mkdtemp(); rv.CACHE_CAD = os.path.join(d, "cad.json")
def falha(cli, tok): raise RuntimeError("400 Bad Request")
rv._cadastro_api = falha
# sem lista guardada de outro dia: usa a do repositório
r = rv.cadastro_carro(None, None)
assert r == rv.cadastro_reserva() and len(r) > 100, len(r)
# com lista guardada de outro dia: usa a guardada e não grava por cima
json.dump({"dia": "2026-12-08", "itens": ["1", "2", "3"]}, open(rv.CACHE_CAD, "w"))
assert rv.cadastro_carro(None, None) == {"1", "2", "3"}
assert json.load(open(rv.CACHE_CAD))["dia"] == "2026-12-08"
# API funcionando: lê da API e grava o dia de hoje
rv._cadastro_api = lambda c, t: set(list(rv.cadastro_reserva())[:50])
assert len(rv.cadastro_carro(None, None)) == 50 and json.load(open(rv.CACHE_CAD))["dia"] != "2026-12-08"
print("✅ test_cadastro_reserva: tudo certo")
