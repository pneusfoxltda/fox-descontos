"""Testes da venda pela API do Movere (sem rede). Rodar: python tests/test_movere_api.py
Números e telefones de mentira."""
import os, sys
from datetime import date
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import movere_api as ma
import conferir_vendas_movere as cv


def nota(desc, valor, orc, cel, dia="2026-11-24T00:00:00"):
    return {"NF": {"descricaoentradaesaida": desc, "valortotalnota": valor, "dtaemissao": dia,
                   "Comercial": {"idorcamento": orc}, "Cliente": {"fonecelular": cel, "fonecom": ""}}}


def t_tipos_de_nota():
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA DE MERCADORIA ADQUIRIDA DE TERCEIROS"}) == "venda"
    assert ma.tipo_nota({"descricaoentradaesaida": "DEVOLUÇÃO DE VENDA"}) == "devolucao"
    assert ma.tipo_nota({"descricaoentradaesaida": "SAIDA DE TRANSFERENCIA"}) == "outra"
    assert ma.tipo_nota({"descricaoentradaesaida": "ENTRADA DE CARCAÇAS P/ REFORMA"}) == "outra"
    # remessa da venda para entrega futura não conta (TI, 21/12/2026: nota 16071 de GM, R$ 100.000, referente à nota 15852)
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA P/ ENTREGA FUTURA - REMESSA FISICA DA MERCAD"}) == "outra"
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA P/ ENTREGA FUTURA - SIMPLES FATURAMENTO"}) == "venda"


def t_vendas_por_telefone_e_orcamento():
    ns = [ma.simplificar(nota("VENDA DE MERCADORIA", 1000.0, 5501, "(69) 9 9999-0001"), 1),
          ma.simplificar(nota("SAIDA DE TRANSFERENCIA", 9999.0, None, "(69) 9 9999-0002"), 1),
          ma.simplificar(nota("DEVOLUÇÃO DE VENDA", -50.0, 5501, "(69) 9 9999-0001"), 1)]
    tel, orc = ma.vendas_por_telefone(ns), ma.vendas_por_orcamento(ns)
    assert tel == {"99990001": [(date(2026, 11, 24), 1000.0)]}, tel   # transferência e devolução ficam de fora
    assert orc == {("1", "5501"): (date(2026, 11, 24), 1000.0)}, orc   # (loja, nº da O.S.)


def t_juntar_sem_repetir():
    a = {"1": [(date(2026, 11, 24), 10.0)]}
    b = {"1": [(date(2026, 11, 24), 10.0), (date(2026, 11, 25), 5.0)], "2": [(date(2026, 11, 25), 1.0)]}
    j = ma.juntar(a, b)
    assert j["1"] == [(date(2026, 11, 24), 10.0), (date(2026, 11, 25), 5.0)] and j["2"] == [(date(2026, 11, 25), 1.0)]


def t_cruzar_pelo_numero_do_orcamento():
    # desconto cadastrado em 24/11 (UTC 13h = 9h em Porto Velho), telefone diferente do da nota: acha pelo número
    d = [{"id": 1, "numero": "005501", "tipo": "orcamento", "telefone_cliente": "69 98888-7777", "criado_em": "2026-11-24T13:00:00Z"},
         {"id": 2, "numero": "777", "tipo": "orcamento", "telefone_cliente": "69 99999-0001", "criado_em": "2026-11-24T13:00:00Z"},
         {"id": 3, "numero": "888", "tipo": "os", "telefone_cliente": "69 91111-2222", "criado_em": "2026-11-25T13:00:00Z"}]
    tel = {"99990001": [(date(2026, 11, 24), 1000.0)]}
    # desconto 1 = "Orçamento" nº 5501 = COTAÇÃO 5501, que virou a O.S. 9001 com nota; 888 = O.S. vendida ANTES do cadastro
    vendas_os = {("1", "9001"): (date(2026, 11, 24), 1000.0), ("1", "888"): (date(2026, 11, 24), 50.0)}
    orc = ma.por_numero(vendas_os, {"5501": ("1", "9001")})
    m = {x["id"]: x for x in cv.cruzar(d, tel, orc)}
    assert m[1]["por"] == "cotação" and m[1]["venda_movere_valor"] == 1000.0
    assert m[2]["por"] == "telefone"
    assert 3 not in m


def t_sem_segredos_segue_sem_api():
    for n in ("MOVERE_API_AMBIENTE", "MOVERE_API_USUARIO", "MOVERE_API_SENHA"):
        os.environ.pop(n, None)
    assert ma.buscar(date(2026, 11, 24), date(2026, 11, 25), log=lambda *a: None) == ({}, {})


def t_os_e_cotacao_nao_se_misturam():
    vendas_os = {("1", "777"): (date(2026, 11, 24), 10.0)}
    orc = ma.por_numero(vendas_os, {})
    d = [{"id": 1, "numero": "777", "tipo": "orcamento", "telefone_cliente": "", "criado_em": "2026-11-24T13:00:00Z"},
         {"id": 2, "numero": "777", "tipo": "os", "telefone_cliente": "", "criado_em": "2026-11-24T13:00:00Z"}]
    m = {x["id"]: x for x in cv.cruzar(d, {}, orc)}
    assert 1 not in m and m[2]["por"] == "O.S."   # cotação 777 ≠ O.S. 777


def t_nota_cancelada_nao_conta():
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA"}) == "venda"
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA", "Cancelamento": {"dtacancelamento": "2026-11-20T10:00:00"}}) == "outra"
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA", "NFe": {"dtacancelamentonfe": "2026-11-20"}}) == "outra"
    assert ma.tipo_nota({"descricaoentradaesaida": "VENDA", "Cancelamento": {"dtacancelamento": None, "idusuariocancelamento": 0}}) == "venda"


def t_os_repetida_entre_lojas():
    # O.S. 4321 existe em XAPURI (101) e em JI-PARANA (5): vale a da loja do desconto; sem loja conhecida, não marca pelo nº
    vendas_os = {("101", "4321"): (date(2026, 11, 24), 900.0), ("5", "4321"): (date(2026, 11, 25), 50.0)}
    orc = ma.por_numero(vendas_os, {"7000": ("5", "4321")})
    assert orc[("cotacao", "7000")] == [("5", date(2026, 11, 25), 50.0)]
    base = {"tipo": "os", "numero": "4321", "telefone_cliente": "", "criado_em": "2026-11-24T13:00:00Z"}
    m = {x["id"]: x for x in cv.cruzar([dict(base, id=1, loja="XAPURI - RIO BRANCO"), dict(base, id=2, loja="CAUTO JIPARANA"),
                                         dict(base, id=3, loja="")], {}, orc)}
    assert m[1]["venda_movere_valor"] == 900.0 and m[2]["venda_movere_valor"] == 50.0 and 3 not in m


if __name__ == "__main__":
    n = 0
    for nome, f in list(globals().items()):
        if nome.startswith("t_"):
            f(); n += 1; print("OK", nome)
    print(f"{n} testes OK")
