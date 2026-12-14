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
# 14/12/2026: a API devolve o cadastro inteiro com a família → ficam as famílias de pneu de carro + a lista guardada
res = rv.cadastro_reserva()
inteiro = {c: "33" for c in res} | {f"9{i:05d}": "31" for i in range(len(res) * 3)} | {"880001": "32", "880002": "36"}
json.dump({"dia": "2026-12-08", "itens": ["1"]}, open(rv.CACHE_CAD, "w"))
rv._cadastro_api = lambda c, t: inteiro
r = rv.cadastro_carro(None, None)
assert r == res | {"880001", "880002"}, len(r)          # caminhão (família 31) fora, os 2 pneus de carro novos entram
# sem a família (cadastro inteiro sem o campo): usa a lista guardada, como antes
json.dump({"dia": "2026-12-08", "itens": ["1"]}, open(rv.CACHE_CAD, "w"))
rv._cadastro_api = lambda c, t: {c: "" for c in inteiro}
assert rv.cadastro_carro(None, None) == res
print("✅ test_cadastro_reserva: tudo certo")
