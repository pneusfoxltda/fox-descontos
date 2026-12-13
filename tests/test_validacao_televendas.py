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
    # duas cotações não usadas (Kessya 20/11 e Grazi 03/12): vale a 1ª, quem atendeu primeiro (TI, 08/12/2026)
    ok = [p for p in pend if p.get("situacao") != "proibido"]
    assert [(p["os"], p["operador_cod"], p["cotacao"], p["valor"]) for p in ok] == [("105656", "299497", "960000", 588.0)]
    # tipo de preço ATACADO (4): não conta no Varejo do Jonathan → "proibido incluir" (o robô da 348 nunca mexe)
    pr = [p for p in pend if p.get("situacao") == "proibido"]
    assert [(p["os"], p["motivo_proibido"]) for p in pr] == [("9", "Tipo de preço não é Varejo (4)")]
    assert pend[0]["loja"] == "PARINTINS" and pend[0]["cotacao_os"] == "964999" and pend[0]["dia"] == "2026-12-04"
    assert [{c: r[c] for c in ("loja_cod", "os")} for r in resol] == [{"loja_cod": "6", "os": "10"}] and cont == {"batem": 3, "ja_tem_operador": 1, "sem_operador": 1, "proibido": 1}
    # fora dos 7 dias: não entra
    assert vt.cruzar_validacao(cots, set(), os_info, notas, D(2026, 12, 6), D(2026, 12, 7))[0] == []


def t_codigo_cliente():
    """Comprou com a Kessya em 01/09 (fora do período), com a Grazi em 01/10 e a Kessya em 20/11; voltou em 05/12 e a loja vendeu
    sem operador → Grazi, a 1ª que vendeu no período (o robô só guarda as vendas do período)."""
    G, K = OPS[0], OPS[1]
    ant = {"279047": [{"dia": D(2026, 11, 20), "op": K, "os": "104000", "loja": "201", "loja_nome": "PARINTINS", "nota": None},
                      {"dia": D(2026, 10, 1), "op": G, "os": "101000", "loja": "201", "loja_nome": "PARINTINS", "nota": "390000"}],
           "_": [],
           "1": [{"dia": D(2026, 10, 2), "op": K, "os": "5", "loja": "1", "loja_nome": "MATRIZ", "nota": None}]}
    notas = [{"loja": "201", "loja_nome": "PARINTINS", "os": "105693", "nota": "398456", "dia": D(2026, 12, 5), "valor": 836, "tels": set(), "tipo": 1, "cli": "279047"},
             {"loja": "1", "os": "6", "nota": "7", "dia": D(2026, 12, 5), "valor": 100, "tels": set(), "tipo": 1, "cli": "1"},          # consumidor final
             {"loja": "1", "os": "8", "nota": "9", "dia": D(2026, 12, 5), "valor": 100, "tels": set(), "tipo": 1, "cli": "555"},        # sem venda antes
             {"loja": "6", "os": "10", "nota": "11", "dia": D(2026, 12, 6), "valor": 300, "tels": set(), "tipo": 1, "cli": "279047"}]   # já tem operador
    os_info = {("6", "10"): {"op": "298172", "cot": ""}}
    pend, resol, cont = vt.cruzar_codigo(ant, {"1"}, os_info, notas, D(2026, 12, 1), D(2026, 12, 7))
    assert [(p["os"], p["operador_cod"], p["ref_os"], p["ref_dia"], p["validacao"]) for p in pend] == [("105693", "294862", "101000", "2026-10-01", "codigo")]
    assert [{c: r[c] for c in ("loja_cod", "os")} for r in resol] == [{"loja_cod": "6", "os": "10"}] and cont == {"batem": 2, "ja_tem_operador": 1, "sem_operador": 1}
    # a mesma venda nas duas validações: fica a da cotação, marcada "ambos"
    tel = [{"loja_cod": "201", "os": "105693", "operador_cod": "299497", "cotacao": "964685"}]
    j = vt.juntar(tel, pend)
    assert len(j) == 1 and j[0]["validacao"] == "ambos" and j[0]["operador_cod"] == "294862" and j[0]["ref_os"] == "101000"   # quem vendeu primeiro
    assert j[0]["cotacao"] == "964685"
    assert vt.juntar([], pend)[0]["validacao"] == "codigo"


def t_pendentes_antigas():
    h = D(2026, 12, 8); ini = D(2026, 12, 2)
    assert vt.inicio_com_pendentes(ini, [D(2026, 12, 1), D(2026, 12, 5)], h) == D(2026, 12, 1)
    assert vt.inicio_com_pendentes(ini, [D(2026, 12, 5)], h) == ini
    assert vt.inicio_com_pendentes(ini, [D(2026, 10, 1)], h) == ini          # mais de 30 dias: não volta
    assert vt.inicio_com_pendentes(ini, [], h) == ini


def t_proibido():
    """NUNCA operador em venda que não conta no Varejo do Jonathan (TI, 08/12/2026): RECAP-PVH, RECAP-VLH, FOX-GM, equipe do Atacado."""
    base = {"tipo": 1, "atacado": False, "sem_item_varejo": False}
    assert vt.motivo_proibido(dict(base, loja="201")) is None                                         # PARINTINS
    assert vt.motivo_proibido(dict(base, loja="7", loja_nome="RECAP-PVH")) == "Loja fora do Varejo (RECAP-PVH)"
    assert vt.motivo_proibido(dict(base, loja="3", loja_nome="RECAP-VLH")).startswith("Loja fora do Varejo")
    assert vt.motivo_proibido(dict(base, loja="10", loja_nome="FOX-GM")).startswith("Loja fora do Varejo")
    assert vt.motivo_proibido(dict(base, loja="101", atacado=True)) == "Venda da equipe do Atacado"
    assert vt.motivo_proibido(dict(base, loja="1", sem_item_varejo=True)) == "Nenhum item conta no Varejo"
    G = OPS[0]
    cots = [{"cotacao": "929462", "data": D(2026, 10, 28), "tels": {"92314455"}, "op": G}]
    notas = [{"loja": "3", "loja_nome": "RECAP-VLH", "os": "153382", "nota": "36527", "dia": D(2026, 12, 4), "valor": 3730, "tels": {"92314455"}, **base}]
    pend, _, cont = vt.cruzar_validacao(cots, set(), {}, notas, D(2026, 12, 1), D(2026, 12, 7))
    assert pend[0]["situacao"] == "proibido" and cont == {"batem": 1, "proibido": 1}


def t_kommo():
    """💬 Validação via Kommo (TI, 11/12/2026): comprou até 60 dias depois de entrar no Kommo → operadora responsável pelo cartão."""
    G, K = OPS[0], OPS[1]
    leads = [{"lead_id": 1, "entrou": D(2026, 10, 1), "op": G, "tels": {"11112222"}},     # 65 dias antes: fora
             {"lead_id": 2, "entrou": D(2026, 11, 20), "op": K, "tels": {"11112222"}},    # dentro dos 60 dias, outra operadora
             {"lead_id": 3, "entrou": D(2026, 11, 1), "op": G, "tels": {"11112222"}},     # dentro e entrou PRIMEIRO: vale (sem orçamento)
             {"lead_id": 4, "entrou": D(2026, 12, 6), "op": G, "tels": {"33334444"}},     # entrou DEPOIS da venda: fora
             {"lead_id": 5, "entrou": D(2026, 12, 1), "op": G, "tels": {"55556666"}}]
    notas = [{"loja": "1", "loja_nome": "MATRIZ", "os": "1", "nota": "9", "dia": D(2026, 12, 5), "valor": 400, "tels": {"11112222"}, "tipo": 1},
             {"loja": "1", "os": "2", "nota": "8", "dia": D(2026, 12, 5), "valor": 100, "tels": {"33334444"}, "tipo": 1},
             {"loja": "1", "os": "3", "nota": "7", "dia": D(2026, 12, 5), "valor": 100, "tels": {"55556666"}, "tipo": 1},
             {"loja": "8", "os": "4", "nota": "6", "dia": D(2026, 12, 5), "valor": 100, "tels": {"55556666"}, "tipo": 4}]   # atacado: proibido
    os_info = {("1", "3"): {"op": "298172"}}                                                   # já tem operador
    pend, resol, cont = vt.cruzar_kommo(leads, os_info, notas, D(2026, 12, 1), D(2026, 12, 7))
    ok = [p for p in pend if p.get("situacao") != "proibido"]
    assert len(ok) == 1 and ok[0]["os"] == "1" and ok[0]["operador_cod"] == G["codigo"] and ok[0]["lead_id"] == 3
    assert ok[0]["validacao"] == "kommo" and ok[0]["lead_dia"] == "2026-11-01"
    assert [{c: r[c] for c in ("loja_cod", "os")} for r in resol] == [{"loja_cod": "1", "os": "3"}]
    assert cont == {"batem": 3, "ja_tem_operador": 1, "sem_operador": 1, "proibido": 1, "duas_operadoras": 1}
    # duas operadoras e a Kessya FEZ O ORÇAMENTO: vale ela (TI, 11/12/2026), mesmo tendo entrado depois
    cots = [{"cotacao": "900", "data": D(2026, 11, 21), "tels": {"11112222"}, "op": K},
            {"cotacao": "901", "data": D(2026, 12, 6), "tels": {"11112222"}, "op": G}]     # depois da venda: não conta
    pend2, _, c2 = vt.cruzar_kommo(leads, os_info, notas, D(2026, 12, 1), D(2026, 12, 7), cots)
    k1 = next(p for p in pend2 if p["os"] == "1")
    assert k1["operador_cod"] == K["codigo"] and k1["lead_id"] == 2 and c2["desempate_orcamento"] == 1
    # juntar: venda já achada pela cotação ganha só o link do Kommo; a operadora continua a da cotação
    tel = [{"loja_cod": "1", "os": "1", "operador_cod": G["codigo"], "operador_nome": G["nome"]}]
    j = {x["os"]: x for x in vt.juntar(tel, [], pend)}
    assert j["1"]["validacao"] == "telefone" and j["1"]["operador_cod"] == G["codigo"] and j["1"]["lead_id"] == 3
    assert j["4"]["validacao"] == "kommo" and j["4"]["situacao"] == "proibido"


def t_kommo_cliente_voltou():
    """TI 13/12/2026: cartão de julho, cliente voltou a conversar em 11/12 e comprou em 12/12 → conta pela volta (60 dias a partir dela)."""
    A = OPS[3]
    leads = [{"lead_id": 22643526, "entrou": D(2026, 7, 13), "entradas": [D(2026, 7, 13), D(2026, 12, 11)], "op": A, "tels": {"92916554"}}]
    notas = [{"loja": "8", "loja_nome": "C.AUTO PVH", "os": "108712", "nota": "88595", "dia": D(2026, 12, 12), "valor": 1498, "tels": {"92916554"}, "tipo": 1}]
    pend, _, cont = vt.cruzar_kommo(leads, {}, notas, D(2026, 12, 1), D(2026, 12, 13))
    assert len(pend) == 1 and pend[0]["operador_cod"] == A["codigo"] and pend[0]["lead_dia"] == "2026-12-11"
    # sem a volta, o cartão de julho não conta (mais de 60 dias)
    sem = [dict(leads[0], entradas=[D(2026, 7, 13)])]
    assert vt.cruzar_kommo(sem, {}, notas, D(2026, 12, 1), D(2026, 12, 13))[0] == []


def t_vendas_televendas():
    """TI 13/12/2026: a venda que JÁ tem operadora do televendas (a loja usou a cotação) vai para o Kommo como venda ganha."""
    notas = [{"loja": "8", "os": "108712", "nota": "88595", "dia": D(2026, 12, 12), "valor": 1498, "tels": {"1"}, "tipo": 1},
             {"loja": "8", "os": "108713", "nota": "88596", "dia": D(2026, 12, 12), "valor": 100, "tels": {"2"}, "tipo": 1}]
    os_info = {("8", "108712"): {"op": "298172"}, ("8", "108713"): {"op": ""}}
    v = vt.vendas_televendas(notas, os_info, D(2026, 12, 1), D(2026, 12, 13), OPS)
    assert v == [{"loja_cod": "8", "os": "108712", "nota": "88595", "dia": "2026-12-12", "valor": 1498, "operador_nome": "Ana Clara"}]


def t_operador_trocado():
    """TI 13/12/2026: o robô lançou a Graziele e alguém trocou para a Kessya (ou tirou) → aviso; O.S. não lida nesta rodada → não confere."""
    lanc = [{"loja_cod": "201", "os": "105771", "nota": "398532", "loja": "PARINTINS", "operador_cod": "294862", "operador_nome": "Graziele Garcia"},
            {"loja_cod": "8", "os": "1", "nota": "10", "loja": "C.AUTO PVH", "operador_cod": "298172", "operador_nome": "Ana Clara"},
            {"loja_cod": "8", "os": "2", "nota": "11", "loja": "C.AUTO PVH", "operador_cod": "298172", "operador_nome": "Ana Clara"},
            {"loja_cod": "8", "os": "3", "nota": "12", "loja": "C.AUTO PVH", "operador_cod": "298172", "operador_nome": "Ana Clara"}]
    os_info = {("201", "105771"): {"op": "299497"}, ("8", "1"): {"op": "298172"}, ("8", "2"): {"op": ""}}
    l = {x["os"]: x for x in vt.trocados(lanc, os_info, OPS)}
    assert set(l) == {"105771", "1", "2"}
    assert l["105771"]["atual_cod"] == "299497" and l["105771"]["atual_nome"] == "Kessya Marques"
    assert l["1"]["atual_cod"] == "298172" and l["2"]["atual_cod"] == "" and l["2"]["atual_nome"] is None
    a = vt.aviso_trocado([{"nota": "398532", "loja": "PARINTINS", "operador_nome": "Graziele Garcia", "trocado_nome": "Kessya Marques"}])
    assert "398532" in a["corpo"] and "Graziele Garcia" in a["corpo"] and "Kessya Marques" in a["corpo"] and "validacao=1" in a["url"]
    a2 = vt.aviso_trocado([{"nota": "1", "loja": "X", "operador_nome": "Ana Clara", "trocado_nome": None}] * 2)
    assert a2["corpo"].startswith("2 vendas") and "SEM operador" in a2["corpo"]


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); print("ok", nome); n += 1
    print(f"✅ {n} testes passaram")
