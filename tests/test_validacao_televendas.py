"""Testes da validação do televendas (sem rede). Rodar: python tests/test_validacao_televendas.py"""
import os, sys
from datetime import date as D
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import validacao_televendas as vt

OPS = [{"codigo": "294862", "nome": "Graziele Garcia"}, {"codigo": "299497", "nome": "Kessya Marques"},
       {"codigo": "286240", "nome": "Sabrina Rocha"}, {"codigo": "298172", "nome": "Ana Clara"}]


def t_janela():
    assert vt.inicio_janela(D(2026, 12, 8)) == D(2026, 10, 1)
    assert vt.inicio_janela(D(2027, 1, 3)) == D(2026, 11, 1)
    assert vt.inicio_janela(D(2027, 2, 28)) == D(2026, 12, 1)


def t_operador():
    assert vt.operador_da_cotacao("GRAZIELE MACHADO GARCIA", OPS)["codigo"] == "294862"
    assert vt.operador_da_cotacao("SABRINA DUARTE MOREIRA", OPS) is None          # a outra Sabrina não é do televendas
    assert vt.operador_da_cotacao("", OPS) is None


def t_cruzar():
    G, K = OPS[0], OPS[1]
    cots = [{"cotacao": "964685", "data": D(2026, 12, 3), "tels": {"92314455"}, "op": G},     # não virou venda
            {"cotacao": "960000", "data": D(2026, 11, 20), "tels": {"92314455"}, "op": K},    # mais antiga, mesmo cliente
            {"cotacao": "950760", "data": D(2026, 11, 19), "tels": {"81112222"}, "op": K},    # virou O.S.: não conta
            {"cotacao": "970000", "data": D(2026, 12, 6), "tels": {"73334444"}, "op": G},     # depois da venda: não conta
            {"cotacao": "980000", "data": D(2026, 12, 1), "tels": {"65556666"}, "op": None}]  # operadora não reconhecida
    notas = [{"loja": "201", "loja_nome": "PARINTINS", "os": "105656", "nota": "398418", "dia": D(2026, 12, 4), "valor": 438, "tels": {"92314455"}, "tipo": 1},
             {"loja": "201", "loja_nome": "PARINTINS", "os": "105656", "nota": "11428", "dia": D(2026, 12, 4), "valor": 150, "tels": {"92314455"}, "tipo": 1},
             {"loja": "201", "os": "105591", "nota": "1", "dia": D(2026, 12, 4), "valor": 904, "tels": {"81112222"}, "tipo": 1},
             {"loja": "1", "os": "7", "nota": "2", "dia": D(2026, 12, 5), "valor": 300, "tels": {"73334444"}, "tipo": 1},
             {"loja": "1", "os": "8", "nota": "3", "dia": D(2026, 12, 5), "valor": 300, "tels": {"65556666"}, "tipo": 1},
             {"loja": "1", "os": "9", "nota": "4", "dia": D(2026, 12, 5), "valor": 300, "tels": {"92314455"}, "tipo": 4},     # atacado
             {"loja": "6", "os": "10", "nota": "5", "dia": D(2026, 12, 5), "valor": 500, "tels": {"92314455"}, "tipo": 11}]   # já tem operador
    os_info = {("201", "105656"): {"op": "", "cot": "964999"}, ("6", "10"): {"op": "298172", "cot": "1"}}
    pend, resol, cont = vt.cruzar_validacao(cots, {"950760"}, os_info, notas, D(2026, 12, 1), D(2026, 12, 7))
    assert [(p["os"], p["operador_cod"], p["cotacao"], p["valor"]) for p in pend] == [("105656", "294862", "964685", 588.0)]
    assert pend[0]["loja"] == "PARINTINS" and pend[0]["cotacao_os"] == "964999" and pend[0]["dia"] == "2026-12-04"
    assert resol == [{"loja_cod": "6", "os": "10"}] and cont == {"batem": 2, "ja_tem_operador": 1, "sem_operador": 1}
    # fora dos 7 dias: não entra
    assert vt.cruzar_validacao(cots, set(), os_info, notas, D(2026, 12, 6), D(2026, 12, 7))[0] == []


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); print("ok", nome); n += 1
    print(f"✅ {n} testes passaram")
