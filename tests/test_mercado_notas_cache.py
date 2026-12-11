import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
d = tempfile.mkdtemp(); os.environ["NOTAS_CACHE"] = d + "/n.json"
import inteligencia_mercado as im, movere_api as real
from datetime import date, datetime, timezone, timedelta
def nota(loja, n, dia, os_, v, canc=False, prod="185/65R15 PNEU"):
    nf = {"idnotafiscal": n, "dtaemissao": dia + "T10:00:00", "valortotalnota": v, "Comercial": {"idorcamento": os_},
          "descricaoentradaesaida": "VENDA", "Produtos": [{"descricao": prod, "quantidade": 2, "valortotalitem": v}], "Cliente": {"idclifor": "9"}}
    if canc: nf["Cancelamento"] = {"dtacancelamento": "2026-12-01"}
    return {"NF": nf, "_loja": loja}
pedidos = []
class MA:
    _dia = staticmethod(real._dia); cancelada = staticmethod(real.cancelada); tipo_nota = staticmethod(real.tipo_nota)
    def lojas(c, t): return []
    def buscar_paralelo(c, t, rota, de, ate, lojas_=None):
        pedidos.append((de, ate)); return LISTA
# 1) noite: completo
os.environ["NOTAS_COMPLETAS"] = "1"
LISTA = [nota("1", "100", "2026-11-02", "50", 1000), nota("1", "101", "2026-12-08", "51", 500), nota("2", "102", "2026-12-07", "52", 300, canc=True)]
o = im.notas_por_os(MA, None, None, date(2026, 9, 1), date(2026, 12, 8))
assert pedidos[-1] == (date(2026, 9, 1), date(2026, 12, 8)) and o[("1", "50")]["valor"] == 1000 and o[("1","50")]["meds"]["185/65R15"] == 2
assert "102" in im.NF_CANCELADAS and ("2", "52") not in o
# 2) manhã: só os novos dias; a 101 foi cancelada de manhã
del os.environ["NOTAS_COMPLETAS"]; os.environ["NOTAS_SO_NOVAS"] = "1"
im.NF_CANCELADAS.clear(); im.NF_VENDAS.clear()
LISTA = [nota("1", "101", "2026-12-08", "51", 500, canc=True), nota("1", "103", "2026-12-09", "53", 700)]
o = im.notas_por_os(MA, None, None, date(2026, 9, 1), date(2026, 12, 9))
assert pedidos[-1] == (date(2026, 12, 7), date(2026, 12, 9)), pedidos[-1]
assert o[("1", "50")]["valor"] == 1000 and o[("1", "53")]["valor"] == 700 and ("1", "51") not in o
assert o[("1","50")]["dia"] == date(2026, 11, 2)
assert "101" in im.NF_CANCELADAS and "102" not in im.NF_CANCELADAS   # a 102 (07/12) foi relida: não veio de novo
# hora
del os.environ["NOTAS_SO_NOVAS"]
tz = timezone(timedelta(hours=-4))
assert im.notas_so_novas(datetime(2026,12,9,6,40,tzinfo=tz)) and not im.notas_so_novas(datetime(2026,12,9,23,0,tzinfo=tz))
assert not im.notas_so_novas(datetime(2026,12,10,2,13,tzinfo=tz))
print("ok notas guardadas")
