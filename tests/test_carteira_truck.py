"""Testes do robô da Carteira Ativa Truck (sem rede): python tests/test_carteira_truck.py"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import carteira_truck as ct


def t_linha():
    c = {"codigoCliente": 200240, "razaoSocial": "EMPRESA X", "nomeFantasia": "X", "telefoneCelular": "(69) 99999-1234",
         "telefone": "", "cidade": "PORTO VELHO", "uf": "RO", "limiteCredito": 50000, "limiteCreditoDisponivel": "35.000,50",
         "situacaoCreditoDesc": "Aprovado", "vendedorResponsavel": 311580}
    ln = ct.linha_cliente(c, {"311580"}, "x")
    assert ln["cod_cliente"] == 200240 and ln["vendedor_cod"] == "311580" and ln["celular"] == "69999991234"
    assert ln["limite_disp"] == 35000.5 and ln["telefone"] is None
    assert ct.linha_cliente(dict(c, vendedorResponsavel=0), {"311580"}, "x") is None
    assert ct.linha_cliente(dict(c, vendedorResponsavel=324865), {"311580"}, "x") is None


def t_dias():
    assert ct.dias_uteis(2026, 12) == 23        # dezembro/2026: 23 dias de segunda a sexta
    assert ct.por_dia(300, date(2026, 12, 17)) == 14
    assert ct.por_dia(0, date(2026, 12, 17)) == 0


def t_escolher():
    hoje = date(2026, 12, 17)
    cl = [{"cod_cliente": i, "status": "pendente", "dist_dia": None, "ult_mov": None, "na_carteira": True} for i in range(1, 47)]
    cl[0]["dist_dia"] = "2026-12-10"                         # já recebeu neste mês
    cl[1]["ult_mov"] = "2026-12-15T10:00:00+00:00"           # trabalhado neste mês
    cl[2].update(status="agendou", agendado_para="2026-12-19")   # agendado para frente
    cl[3]["dist_dia"] = "2026-11-05"                         # recebeu no mês passado: pode de novo
    cl[4]["na_carteira"] = False
    esc = ct.escolher(cl, hoje)
    cods = [c["cod_cliente"] for c in esc]
    assert len(esc) == 2, len(esc)                           # 45 na carteira ÷ 23 dias = 2
    assert 1 not in cods and 2 not in cods and 3 not in cods and 5 not in cods
    assert cods == [6, 7], cods                              # nunca trabalhados primeiro (4 recebeu em novembro)


if __name__ == "__main__":
    for t in (t_linha, t_dias, t_escolher):
        t()
        print("ok", t.__name__)
