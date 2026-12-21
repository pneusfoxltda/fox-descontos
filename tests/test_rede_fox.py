"""Testes do rede_fox.py (sem rede)."""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rede_fox as rf


def t_regioes():
    casos = {"Vendas Guajará Região Cacoal": "CACOAL", "Vendas Guajará região Ji Parana": "JI-PARANA",
             "Vendas Guajará Região Ariquemes": "ARIQUEMES", "Vendas Guajará Região Porto Velho - Atacado": "ATACADO",
             "Vendas Guajará Região Porto Velho - Recap - PVH": "RECAP-PVH", "Vendas Guajará Região Vilhena - Auto Center VLH": "C.AUTO VLH",
             "Vendas Guajará Região Vilhena - Recap. VLH": "RECAP-VLH", "Vendas Guajará Região Marte": None}
    for t, esperado in casos.items():
        assert rf.loja_da_regiao(t) == esperado, (t, rf.loja_da_regiao(t))


def t_periodo():
    assert rf.periodo(date(2026, 12, 21)) == (date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 20))
    assert rf.periodo(date(2027, 1, 1)) == (date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 31))


def t_somas():
    csv = [["Nome Estabelecimento", "Faturamento"], ["MATRIZ", "605308.99"], ["CACOAL", "556738.38"], ["", "1"]]
    assert rf.somar_por_loja(csv) == {"MATRIZ": 605308.99, "CACOAL": 556738.38}
    assert round(rf.total([["Vendedor", "Faturamento"], ["A", "14274.14"], ["B", "404398.20"]]), 2) == 418672.34


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
