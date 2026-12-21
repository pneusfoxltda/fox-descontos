"""Testes do ligacoes_lojas.py (sem rede: Kommo, Analytics e Supabase imitados).
Rodar:  python tests/test_ligacoes_lojas.py"""
import csv
import io
import json
from datetime import datetime
import os
import sys
from datetime import date
from urllib.parse import unquote

import httpx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import conferir_vendas_movere as cv  # noqa: E402
import ligacoes_lojas as ll  # noqa: E402

# Cotação, Cliente, Telefone, Periodo, Estabelecimento, NomeOperador, Vendedor, Item, Valor Total
COT = """Cotação,Cliente,Telefone,Periodo,Estabelecimento,NomeOperador,Vendedor,Item,Valor Total
5001,Cliente Novo,69 98888-0001,20/11/2026,CACOAL,Maria,Maria,255/50R20 LISO ALENZA,"300,00"
5001,Cliente Novo,69 98888-0001,20/11/2026,CACOAL,Maria,Maria,Válvula,"20,50"
5002,Já Comprou,69 98888-0002,20/11/2026,CACOAL,Maria,Maria,Pneu B,100
5003,Agendado Kommo,69 98888-0003,20/11/2026,C.AUTO VLH,João,João,Pneu C,200
5004,Repetido Mais Novo,69 98888-0001,20/11/2026,CACOAL,Maria,Maria,Pneu D,50
5005,Atacado,69 98888-0005,20/11/2026,ATACADO,Zé,Zé,Pneu E,999
5006,Outra Loja,69 98888-0006,20/11/2026,C.AUTO VLH,João,João,Pneu F,"1.250,00"
"""
VENDAS = """Data Emissão,Cliente,Telefone Celular,Telefone Comercial,Valor Total
20/11/2026,Já Comprou,69 98888-0002,,100
20/11/2026,Comprou Depois,,(69) 3333-0010,500
19/11/2026,Comprou Antes,69 98888-0011,,80
"""


def ler(txt):
    return list(csv.reader(io.StringIO(txt)))


def test_cotacoes_agrupa_e_soma():
    c = {x["cotacao"]: x for x in ll.cotacoes(ler(COT))}
    assert c["5001"]["valor"] == 320.5 and c["5006"]["valor"] == 1250.0
    assert c["5001"]["data"] == date(2026, 11, 20) and c["5001"]["loja"] == "CACOAL"
    assert c["5001"]["medida"] == "255/50R20" and c["5002"]["medida"] is None
    assert ll.medida_de("PNEU 7.50-16 CARGA") == "7.50-16" and ll.medida_de("31X10.50R15 AT") == "31X10.50R15"


def test_escolher_novas_regras():
    vendas = cv.vendas_por_telefone(ler(VENDAS))
    agendados = {cv.chave_tel("69 98888-0003")}
    novas, motivos = ll.escolher_novas(ll.cotacoes(ler(COT)), vendas, agendados, set(), set())
    assert [c["cotacao"] for c in novas] == ["5001", "5006"]
    assert motivos == {"comprou": 1, "agendou": 1, "repetido": 1, "ja_importada": 0, "loja_ignorada": 1, "mesma_venda": 0}
    # já importada e telefone que já está aberto na lista
    novas2, m2 = ll.escolher_novas(ll.cotacoes(ler(COT)), vendas, agendados, {"5001"}, {cv.chave_tel("69 98888-0006")})
    assert [c["cotacao"] for c in novas2] == ["5004"] and m2["ja_importada"] == 1


def test_cotacao_que_virou_venda_nao_entra():
    novas, motivos = ll.escolher_novas(ll.cotacoes(ler(COT)), {}, set(), set(), set(), {"5006"})
    assert "5006" not in [c["cotacao"] for c in novas] and motivos["comprou"] == 1


def test_reconferir():
    vendas = cv.vendas_por_telefone(ler(VENDAS))
    abertas = [
        {"id": 1, "telefone": "(69) 3333-0010", "data_cotacao": "2026-11-18", "status": "pendente"},       # comprou 20/11
        {"id": 2, "telefone": "69 98888-0011", "data_cotacao": "2026-11-20", "status": "nao_atende"},      # comprou ANTES → não
        {"id": 3, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "retornar"},        # agendou
        {"id": 4, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "sem_interesse"},   # sem interesse não vira agendou
        {"id": 5, "telefone": "33330010", "data_cotacao": "2026-11-15", "status": "sem_interesse"},        # mas comprou → televendas
        {"id": 6, "telefone": "33330010", "data_cotacao": "2026-11-15", "status": "agendou"},              # agendou e comprou → televendas
        {"id": 7, "telefone": "33330010", "data_cotacao": "2026-11-15", "status": "venda_perdida"},        # perdida mas comprou → televendas
    ]
    m = {x["id"]: x for x in ll.reconferir(abertas, vendas, {cv.chave_tel("69 98888-0003")})}
    assert set(m) == {1, 3, 5, 6, 7}
    assert m[1]["status"] == "venda_televendas" and m[1]["comprou_em"] == "2026-11-20" and m[1]["quem"] == ll.ROBO_MOVERE
    assert m[5]["status"] == m[6]["status"] == m[7]["status"] == "venda_televendas"
    assert m[3]["status"] == "agendou" and m[3]["quem"] == ll.ROBO_KOMMO


def test_dias_para_importar():
    hoje = date(2026, 11, 23)  # segunda
    # primeira vez: desde 17/11 (terça)
    assert ll.dias_para_importar(None, hoje) == [date(2026, 11, d) for d in (17, 18, 19, 20, 21, 22)]
    assert ll.dias_para_importar(None, date(2026, 11, 19)) == [date(2026, 11, 17), date(2026, 11, 18)]
    assert ll.dias_para_importar(date(2026, 11, 20), hoje) == [date(2026, 11, 21), date(2026, 11, 22)]
    assert ll.dias_para_importar(date(2026, 11, 22), hoje) == []
    assert ll.dias_para_importar(date(2026, 10, 1), date(2026, 12, 10))[0] == date(2026, 12, 3)   # no máximo 7 dias
    assert ll.dias_para_importar(date(2026, 10, 1), hoje)[0] == date(2026, 11, 17)              # nunca antes de 17/11


def _rodar_com_rede(dias_no_analytics, dry=False, hora=9, sem_sql15=False, ultima="2026-11-19", ja_na_lista=(),
                    sql31=False, cot_loja="", perfis=(), ja_loja=(), kommo_loja=(), sql77=False, vendidas=(), aberta_medida=None):
    reg = {"post_ligacoes": [], "patch": [], "hist": [], "rodadas": [], "logs": [], "divisao": 0, "nomes": [], "cot_execs": 0}

    def responder(req: httpx.Request):
        u = unquote(str(req.url))
        if u.startswith(cv.SUPABASE_URL):
            if "/robo_execucoes" in u:
                reg["rodadas"].append(json.loads(req.content)); return httpx.Response(201)
            if "/rpc/distribuir_ligacoes" in u:
                reg["divisao"] += 1
                return httpx.Response(404, json={}) if sem_sql15 else httpx.Response(200, json=2)
            if "/ligacoes_nomes_movere" in u:
                reg["nomes"] += json.loads(req.content); return httpx.Response(201)
            if "select=mesma_venda_de&limit=1" in u:
                return httpx.Response(200, json=[]) if sql77 else httpx.Response(400, json={})
            if "status=in.(venda_ganha" in u:
                return httpx.Response(200, json=list(vendidas))
            if "select=origem&limit=1" in u:
                return httpx.Response(200, json=[]) if sql31 else httpx.Response(400, json={})
            if "/perfis?" in u:
                return httpx.Response(200, json=list(perfis))
            if "status=eq.agendou&origem=in.(loja,ligacao)" in u:
                return httpx.Response(200, json=list(kommo_loja))
            if "origem=eq.loja&fora_controle=eq.false" in u:
                return httpx.Response(200, json=list(ja_loja))
            if "/ligacoes_historico" in u:
                reg["hist"].append(json.loads(req.content)); return httpx.Response(201)
            if req.method == "PATCH":
                reg["patch"].append((u, json.loads(req.content))); return httpx.Response(204)
            if req.method == "POST":
                reg["post_ligacoes"] += json.loads(req.content); return httpx.Response(201)
            if "select=medida&limit=1" in u:
                return httpx.Response(200, json=[])
            if "order=data_cotacao.desc" in u:
                return httpx.Response(200, json=[{"data_cotacao": ultima}])
            if "status=in." in u:
                return httpx.Response(200, json=[{"id": 77, "cotacao": "5001", "telefone": "(69) 3333-0010", "tel_chave": "33330010",
                                                  "data_cotacao": "2026-11-19", "status": "pendente", "medida": aberta_medida}])
            if "select=cotacao" in u:
                return httpx.Response(200, json=[{"cotacao": c} for c in ja_na_lista])
        if u.startswith(ll.KOMMO):
            assert req.headers["Authorization"] == "Bearer kommo"
            if "/leads" in u:
                return httpx.Response(200, json={"_embedded": {"leads": [{"_embedded": {"contacts": [{"id": 9}]}}]}, "_links": {}})
            if "/contacts" in u:
                return httpx.Response(200, json={"_embedded": {"contacts": [{"custom_fields_values": [
                    {"field_code": "PHONE", "values": [{"value": "+55 69 98888-0003"}]}]}]}})
        if u.endswith("/gdc/account/login"):
            return httpx.Response(200, headers={"X-GDC-AuthSST": "s"}, json={})
        if u.endswith("/gdc/account/token"):
            return httpx.Response(200, headers={"X-GDC-AuthTT": "t"}, json={})
        if f"/obj/{cv.DF_DIA}/elements" in u:
            t = req.url.params["filter"]
            els = [{"title": t, "uri": f"/el/{t}"}] if t in dias_no_analytics else []
            return httpx.Response(200, json={"attributeElements": {"elements": els}})
        if u.endswith(f"/obj/{ll.REL_COT}") or u.endswith(f"/obj/{ll.REL_VENDAS}"):
            rel = "cot" if u.endswith(str(ll.REL_COT)) else "ven"
            return httpx.Response(200, json={"report": {"content": {"definitions": [f"/def/{rel}"]}}})
        if "/def/" in u:
            return httpx.Response(200, json={"reportDefinition": {"content": {"filters": [], "rel": u[-3:]}}})
        if u.endswith(f"/obj/{ll.DASH_COT}"):
            return httpx.Response(200, json={"projectDashboard": {"content": {"filters": []}}})
        if u.endswith("/execute/raw"):
            rel = json.loads(req.content)["report_req"]["definitionContent"]["content"]["reportDefinition"]["content"]["rel"]
            return httpx.Response(201, json={"uri": f"/res/{rel}"})
        if u.endswith("/res/cot"):
            reg["cot_execs"] += 1   # 1ª = com o filtro do televendas · 2ª = sem filtro (televendas + lojas)
            return httpx.Response(200, content=(COT + (cot_loja if reg["cot_execs"] > 1 else "")).encode())
        if u.endswith("/res/ven"):
            return httpx.Response(200, content=VENDAS.encode())
        raise AssertionError("chamada inesperada: " + req.method + " " + u)

    original, dt_real = httpx.Client, cv.datetime
    cv.httpx.Client = lambda **kw: original(transport=httpx.MockTransport(responder))
    ll.httpx.Client = cv.httpx.Client

    class DT(dt_real):
        @classmethod
        def now(cls, tz=None):
            return dt_real(2026, 11, 21, hora, 0, tzinfo=tz)
    cv.datetime = ll.datetime = DT
    os.environ.update(SUPABASE_SERVICE_KEY="k", ANALYTICS_LOGIN="l", ANALYTICS_SENHA="s", KOMMO_TOKEN="kommo",
                      DRY_RUN="1" if dry else "")
    for k in ll.RESUMO:
        ll.RESUMO[k] = None if k == "inicio" else 0
    ll.DETALHES.clear()
    try:
        return ll.rodar(), reg
    finally:
        cv.httpx.Client = ll.httpx.Client = original
        cv.datetime = ll.datetime = dt_real
        os.environ["DRY_RUN"] = ""


def test_fluxo_completo():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"})
    assert codigo == 0
    assert sorted(x["cotacao"] for x in reg["post_ligacoes"]) == ["5001", "5006"]
    n = {x["cotacao"]: x for x in reg["post_ligacoes"]}["5001"]
    assert n["tel_chave"] == "88880001" and n["valor"] == 320.5 and n["data_cotacao"] == "2026-11-20"
    assert n["medida"] == "255/50R20"
    # completa a medida de quem já estava na lista sem ela
    assert any(c.get("medida") == "255/50R20" for _, c in reg["patch"])
    st = [c for _, c in reg["patch"] if "status" in c]
    assert len(st) == 1 and st[0]["status"] == "venda_televendas" and st[0]["comprou_em"] == "2026-11-20"
    assert reg["hist"][0]["quem"] == ll.ROBO_MOVERE
    assert reg["rodadas"][-1]["ok"] is True and reg["rodadas"][-1]["robo"] == "ligacoes_lojas"


# Cotações feitas pelos vendedores nas lojas (operador "Não informado"; quem cotou vem em "Vendedor")
COT_LOJA = """6001,Cliente Loja A,69 97777-0001,20/11/2026,MATRIZ,Não informado,EDILEIA BRITO DA SILVA,175/70R14 PIRELLI,"400,00"
6002,Cliente Loja B,69 97777-0002,20/11/2026,MATRIZ,Não informado,WAGNER DE OLIVEIRA RAIOL,Pneu,"300,00"
6003,Cliente Loja C,69 97777-0003,20/11/2026,MATRIZ,Não informado,JOAO NOVATO,Pneu,"200,00"
6004,Cliente Loja D,69 97777-0004,20/11/2026,MANAUS,Não informado,FULANO DE MANAUS,Pneu,"900,00"
6005,Mesmo Tel Televendas,69 98888-0006,20/11/2026,C.AUTO VLH,Não informado,PEDRO LOJA,Pneu,"100,00"
6006,Cliente Ferias,69 97777-0006,20/11/2026,MATRIZ,Não informado,FELIPE FERREIRA SEIXAS,Pneu,"150,00"
"""
PERFIS = [
    {"id": "u-edi", "nome": "Edileia Brito", "apelido": "Edileia", "loja": "MATRIZ", "papel_ligacoes": "vendedor", "ativo": True, "ferias": False},
    {"id": "u-wag", "nome": "Wagner Raiol", "apelido": "Wagner", "loja": "MATRIZ", "papel_ligacoes": "gerente", "ativo": True, "ferias": False},
    {"id": "u-fel", "nome": "Felipe Seixas", "apelido": "Felipe", "loja": "MATRIZ", "papel_ligacoes": "vendedor", "ativo": True, "ferias": True},
    {"id": "u-ped", "nome": "Joaquim", "apelido": "Pedro", "loja": "C.AUTO VLH", "papel_ligacoes": "vendedor", "ativo": True, "ferias": False,
     "nome_movere": "PEDRO LOJA"},
]


def test_casar_vendedor():
    assert ll.casar_vendedor("EDILEIA BRITO DA SILVA", "MATRIZ", PERFIS)["id"] == "u-edi"
    assert ll.casar_vendedor("WAGNER DE OLIVEIRA RAIOL", "MATRIZ", PERFIS)["id"] == "u-wag"
    assert ll.casar_vendedor("EDILEIA BRITO DA SILVA", "CACOAL", PERFIS) is None          # outra loja
    assert ll.casar_vendedor("JOAO NOVATO", "MATRIZ", PERFIS) is None
    assert ll.casar_vendedor("PEDRO LOJA", "C.AUTO VLH", PERFIS)["id"] == "u-ped"        # pelo "Nome no Movere"
    dois = PERFIS + [{"id": "u-edi2", "nome": "Edileia", "loja": "MATRIZ"}]
    assert ll.casar_vendedor("EDILEIA SANTOS", "MATRIZ", dois)["id"] == "u-edi2"
    assert ll.casar_vendedor("EDILEIA BRITO DA SILVA", "MATRIZ", dois) is None            # duas batem: não adivinha
    assert ll.casar_vendedor("ÉDILÉIA BRITO", "MATRIZ", PERFIS)["id"] == "u-edi"          # acento não importa


def test_cotacoes_da_loja_vao_para_quem_cotou():
    antes = ll.INICIO_LOJA
    ll.INICIO_LOJA = date(2026, 11, 20)
    try:
        codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, sql31=True, cot_loja=COT_LOJA, perfis=PERFIS)
    finally:
        ll.INICIO_LOJA = antes
    assert codigo == 0, reg["rodadas"]
    n = {x["cotacao"]: x for x in reg["post_ligacoes"]}
    # MANAUS fora; 5006 = mesmo telefone da 6005 (fica a da loja); 6003 = JOAO NOVATO não é vendedor nem gerente da loja: fora (TI 03/12/2026)
    assert set(n) == {"5001", "6001", "6002", "6005", "6006"}, sorted(n)
    assert n["6001"]["origem"] == "loja" and n["6001"]["responsavel_id"] == "u-edi" and n["6001"]["responsavel_nome"] == "Edileia"
    assert n["6001"]["operador"] == "EDILEIA BRITO DA SILVA" and n["6001"]["medida"] == "175/70R14"
    assert n["6002"]["responsavel_id"] is None      # gerente → divisão
    assert n["6006"]["responsavel_id"] is None      # de férias → divisão
    assert n["6005"]["responsavel_id"] == "u-ped"   # pelo Nome no Movere
    assert n["5001"]["origem"] == "televendas" and n["5001"]["responsavel_id"] is None
    assert len({tuple(sorted(x)) for x in reg["post_ligacoes"]}) == 1      # todas as linhas com as mesmas chaves
    nomes = {x["nome"]: x for x in reg["nomes"]}
    assert nomes["JOAO NOVATO"]["perfil_id"] is None and nomes["WAGNER DE OLIVEIRA RAIOL"]["perfil_id"] == "u-wag"
    assert "FULANO DE MANAUS" not in nomes
    assert ll.DETALHES["novas_loja"] == 4 and ll.DETALHES["novas_loja_quem_cotou"] == 2 and ll.DETALHES["cotacoes_loja_de_fora"] == 1


def test_quem_cotou_so_equipe_da_loja():
    """TI 03/12/2026: vendedor da loja → ele · gerente da loja → divisão · quem não é da equipe da loja → fora.
    Loja sem ninguém cadastrado (ex.: XAPURI ainda sem equipe) → divisão, para não perder cotação."""
    c = lambda v, l="MATRIZ": {"vendedor": v, "loja": l}
    assert ll.quem_cotou(c("EDILEIA BRITO DA SILVA"), PERFIS)[0] == "vendedor"
    assert ll.quem_cotou(c("WAGNER DE OLIVEIRA RAIOL"), PERFIS)[0] == "divisao"
    assert ll.quem_cotou(c("FELIPE FERREIRA SEIXAS"), PERFIS)[0] == "divisao"        # vendedor de férias
    assert ll.quem_cotou(c("ALYSSANDRA SALES MARINHO"), PERFIS)[0] == "fora"         # atacado, não é da loja
    assert ll.quem_cotou(c("EDILEIA BRITO DA SILVA", "CACOAL"), PERFIS)[0] == "divisao"   # CACOAL sem equipe cadastrada
    atac = PERFIS + [{"id": "u-x", "nome": "Marilia Souza", "loja": "MATRIZ", "papel_ligacoes": None, "ativo": True}]
    assert ll.quem_cotou(c("MARILIA SOUZA"), atac)[0] == "fora"                        # tem login, mas não é vendedor nem gerente


def test_ja_na_lista_de_fora_da_equipe_sai():
    """TI 03/12/2026: o que já estava na lista e foi cotado por quem não é da equipe da loja sai (fora_controle)."""
    ja = [{"id": 501, "loja": "MATRIZ", "operador": "JOAO NOVATO", "status": "pendente"},
          {"id": 502, "loja": "MATRIZ", "operador": "EDILEIA BRITO DA SILVA", "status": "pendente"},
          {"id": 503, "loja": "MATRIZ", "operador": "WAGNER DE OLIVEIRA RAIOL", "status": "nao_atende"}]
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, sql31=True, perfis=PERFIS, ja_loja=ja)
    assert codigo == 0
    fc = [u for u, c in reg["patch"] if c == {"fora_controle": True}]
    assert len(fc) == 1 and "id=in.(501)" in fc[0], fc
    assert ll.DETALHES["sairam_de_fora"] == 1
    assert any(isinstance(h, list) and h[0]["ligacao_id"] == 501 for h in reg["hist"])


def test_kommo_so_vale_para_o_televendas():
    """TI 11/12/2026: agendamento do Kommo é do televendas. Cotação da loja (e ligação não atendida) não sai da lista nem vira
    Agendou por causa do Kommo; só a do televendas."""
    agendados = {cv.chave_tel("69 98888-0003")}
    cots = ll.cotacoes(ler(COT))
    loja = [{**c, "origem": "loja"} for c in cots]
    novas, motivos = ll.escolher_novas(loja, {}, agendados, set(), set())
    assert "5003" in [c["cotacao"] for c in novas] and motivos["agendou"] == 0
    novas_tv, m_tv = ll.escolher_novas(cots, {}, agendados, set(), set())
    assert "5003" not in [c["cotacao"] for c in novas_tv] and m_tv["agendou"] == 1
    abertas = [{"id": 1, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "pendente", "origem": "loja"},
               {"id": 2, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "pendente", "origem": "ligacao"},
               {"id": 3, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "agendou", "origem": "loja"},
               {"id": 4, "telefone": "69 98888-0003", "data_cotacao": "2026-11-18", "status": "pendente", "origem": "televendas"}]
    m = {x["id"]: x for x in ll.reconferir(abertas, {}, agendados, {cv.chave_tel("69 98888-0003"): date(2026, 12, 20)})}
    assert set(m) == {4} and m[4]["status"] == "agendou"


def test_agendado_pelo_kommo_na_loja_volta_para_pendente():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, sql31=True, perfis=PERFIS, kommo_loja=[{"id": 801}, {"id": 802}])
    assert codigo == 0
    volta = [(u, c) for u, c in reg["patch"] if c.get("status") == "pendente"]
    assert len(volta) == 1 and "id=in.(801,802)" in volta[0][0] and volta[0][1]["agendado_para"] is None
    assert volta[0][1]["status_por"].startswith("Robô")
    assert ll.DETALHES["kommo_desfeitos"] == 2
    assert any(isinstance(h, list) and h[0]["ligacao_id"] == 801 and "Kommo" in h[0]["obs"] for h in reg["hist"])


def test_sem_sql31_nao_traz_cotacoes_da_loja():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, cot_loja=COT_LOJA, perfis=PERFIS)
    assert codigo == 0 and reg["cot_execs"] == 1 and all("origem" not in x for x in reg["post_ligacoes"])


def test_analytics_sem_o_dia_nao_importa_mas_reconfere():
    codigo, reg = _rodar_com_rede({"19/11/2026"})       # 20/11 ainda não chegou no Analytics
    assert codigo == 0 and reg["post_ligacoes"] == []


def test_modo_teste_nao_grava():
    codigo, reg = _rodar_com_rede({"20/11/2026"}, dry=True)
    assert codigo == 0 and reg["post_ligacoes"] == [] and reg["patch"] == [] and reg["hist"] == []
    assert reg["rodadas"][-1]["teste"] is True


def test_divide_entre_vendedores_depois_de_importar():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"})
    assert codigo == 0 and reg["divisao"] == 1 and "divididos 2" in reg["rodadas"][-1]["mensagem"]


def test_sem_sql15_segue_sem_dividir():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, sem_sql15=True)
    assert codigo == 0 and reg["post_ligacoes"]


def test_dia_faltando_de_manha_nao_avisa():
    codigo, reg = _rodar_com_rede({"19/11/2026"}, hora=10)    # 20/11 ainda não chegou: tenta às 15h e 18h
    assert codigo == 0 and reg["rodadas"][-1]["ok"] is True


def test_dia_faltando_as_18h_avisa_erro():
    codigo, reg = _rodar_com_rede({"19/11/2026"}, hora=18)    # última rodada e o dia não foi para as lojas
    assert codigo == 1 and reg["rodadas"][-1]["ok"] is False
    assert "20/11" in reg["rodadas"][-1]["mensagem"] and "NÃO foi para as lojas" in reg["rodadas"][-1]["mensagem"]


def test_sem_token_kommo_falha_e_registra():
    os.environ.pop("KOMMO_TOKEN", None)
    os.environ.update(SUPABASE_SERVICE_KEY="", ANALYTICS_LOGIN="l", ANALYTICS_SENHA="s")
    assert ll.rodar() == 1


def test_data_do_campo_kommo():
    from datetime import date as D
    ts = int(datetime(2026, 11, 26, 14, 0, tzinfo=cv.TZ_LOJA).timestamp())
    assert ll.data_do_campo({"values": [{"value": ts}]}) == D(2026, 11, 26)
    assert ll.data_do_campo({"values": [{"value": str(ts)}]}) == D(2026, 11, 26)
    assert ll.data_do_campo({"values": [{"value": "2026-11-27T10:00:00-04:00"}]}) == D(2026, 11, 27)
    assert ll.data_do_campo({"values": [{"value": "Dia 28/11 às 9h"}]}).day == 28
    assert ll.data_do_campo({"values": [{"value": "sem data"}]}) is None
    assert ll.prioridade_campo({"field_name": "Data da visita", "field_type": "date_time"}) == 0
    assert ll.prioridade_campo({"field_name": "Data do Agendamento", "field_type": "date"}) == 1
    assert ll.prioridade_campo({"field_name": "Agendamento", "field_type": "select"}) is None
    assert ll.prioridade_campo({"field_name": "1ª Venda", "field_type": "date"}) is None


def test_reconferir_com_data_do_kommo():
    from datetime import date as D
    tel = "(69) 98888-0003"
    k = cv.chave_tel(tel)
    datas = {k: D(2026, 11, 26)}
    base = {"telefone": tel, "data_cotacao": "2026-11-19"}
    m = ll.reconferir([{**base, "id": 1, "status": "pendente"}], {}, {k}, datas)
    assert m == [{"id": 1, "status": "agendou", "quem": ll.ROBO_KOMMO, "agendado_para": "2026-11-26"}]
    # já agendou sem data (Kommo) → só completa a data
    m = ll.reconferir([{**base, "id": 2, "status": "agendou", "agendado_para": None}], {}, {k}, datas)
    assert m[0]["so_data"] and m[0]["agendado_para"] == "2026-11-26"
    # a loja marcou data mais antiga → fica a do Kommo (mais recente)
    assert ll.reconferir([{**base, "id": 3, "status": "agendou", "agendado_para": "2026-11-24"}], {}, {k}, datas)[0]["agendado_para"] == "2026-11-26"
    # a loja marcou data igual ou mais nova → não mexe
    assert ll.reconferir([{**base, "id": 4, "status": "agendou", "agendado_para": "2026-11-28"}], {}, {k}, datas) == []
    # já tem resultado (venda perdida) → não mexe
    assert ll.reconferir([{**base, "id": 5, "status": "venda_perdida"}], {}, {k}, datas) == []


def test_dias_para_revisar():
    hoje = date(2026, 11, 22)
    assert ll.dias_para_revisar(None, [], hoje) == []
    # últimos 5 dias (17 a 21/11) menos o que vai ser importado agora
    assert ll.dias_para_revisar(date(2026, 11, 20), [date(2026, 11, 21)], hoje) == [date(2026, 11, d) for d in (17, 18, 19, 20)]
    assert ll.dias_para_revisar(date(2026, 11, 28), [], date(2026, 11, 29)) == [date(2026, 11, d) for d in (24, 25, 26, 27, 28)]
    assert ll.dias_para_revisar(date(2026, 11, 19), [], date(2026, 11, 20)) == [date(2026, 11, 17), date(2026, 11, 18), date(2026, 11, 19)]


def test_dia_importado_pela_metade_completa_depois():
    # 20/11 entrou com só 1 cotação (o Analytics ainda não tinha o dia todo); na rodada seguinte
    # entram as que faltaram, sem repetir a que já estava.
    codigo, reg = _rodar_com_rede({"20/11/2026"}, ultima="2026-11-20", ja_na_lista=["5006"])
    assert codigo == 0
    assert sorted(x["cotacao"] for x in reg["post_ligacoes"]) == ["5001"]


def test_de_madrugada_nao_importa_o_dia_anterior():
    # 21/11 às 2h: o Analytics ainda está carregando o 20/11 → não importa (nem avisa erro)
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, hora=2)
    assert codigo == 0 and reg["post_ligacoes"] == [] and reg["rodadas"][-1]["ok"] is True


def test_dia_sem_nenhuma_cotacao_nao_conta_como_importado():
    global COT
    antigo, COT = COT, COT.split("\n")[0] + "\n"          # relatório vazio
    try:
        codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"}, hora=18)
    finally:
        COT = antigo
    assert codigo == 1 and reg["post_ligacoes"] == [] and "20/11" in reg["rodadas"][-1]["mensagem"]

def test_sb_get_busca_em_partes():
    pedidos = []
    def responder(req):
        pedidos.append(unquote(str(req.url)))
        off = int(req.url.params.get("offset", 0))
        n = 1000 if off < 2000 else 345              # 2345 linhas no banco
        return httpx.Response(200, json=[{"id": off + i} for i in range(n)])
    with httpx.Client(transport=httpx.MockTransport(responder)) as cli:
        linhas = ll.sb_get(cli, "k", "ligacoes?select=id&status=in.(pendente)&limit=20000&data_cotacao=gte.2026-11-01")
    assert len(linhas) == 2345 and len(pedidos) == 3
    assert all("limit=1000" in p and "limit=20000" not in p for p in pedidos)
    assert "offset=2000" in pedidos[-1] and "data_cotacao=gte.2026-11-01" in pedidos[-1]

def test_rodada_registra_detalhes_para_o_monitor():
    codigo, reg = _rodar_com_rede({"20/11/2026", "21/11/2026"})
    d = reg["rodadas"][-1]["detalhes"]
    assert codigo == 0 and d["analytics_login"] is True and d["kommo_agendados"] == 1 and d["cotacoes"] == 6
    assert d["fora"]["comprou"] == 1 and d["novas_por_loja"] == {"CACOAL": 1, "C.AUTO VLH": 1} and d["divididos"] == 2
    assert "Cliente" not in str(d) and "98888" not in str(d)          # nada de dados de cliente

def test_sem_televendas_desde_01_12():
    """TI 01/12/2026: a partir de hoje nenhuma cotação do televendas entra na lista; as das lojas continuam."""
    from datetime import date
    tv, lj = {"cotacao": "1"}, {"cotacao": "2", "origem": "loja"}
    assert ll.entra_na_lista(tv, date(2026, 11, 30)) and ll.entra_na_lista(lj, date(2026, 11, 30))
    assert not ll.entra_na_lista(tv, date(2026, 12, 1)) and ll.entra_na_lista(lj, date(2026, 12, 1))
    # interruptor do /admin em "Sim" (SQL 45): entram as do televendas do dia "desde" em diante
    tv5 = {**tv, "data": date(2026, 12, 5)}
    assert ll.entra_na_lista(tv5, date(2026, 12, 6), date(2026, 12, 5))
    assert not ll.entra_na_lista(tv5, date(2026, 12, 6), date(2026, 12, 6))
    assert not ll.entra_na_lista(tv5, date(2026, 12, 6), None)


def test_tenta_de_novo_quando_o_servidor_cai():
    """TI, 14/12/2026: "Server disconnected" no meio → espera e roda de novo (até 3x); outro erro não repete."""
    import httpx
    chamadas, reg = [], []
    orig = (ll.main, ll.registrar_rodada, ll.ESPERA_QUEDA)
    ll.ESPERA_QUEDA = 0
    ll.registrar_rodada = lambda ok, msg, teste=False: reg.append(ok)
    try:
        def cai_duas():
            chamadas.append(1)
            if len(chamadas) < 3:
                raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
            return 0
        ll.main = cai_duas
        assert ll.rodar() == 0 and len(chamadas) == 3 and reg == []
        chamadas.clear()
        ll.main = lambda: (_ for _ in ()).throw(httpx.RemoteProtocolError("x"))
        assert ll.rodar() == 1 and reg == [False]
        reg.clear(); n = []
        def outro():
            n.append(1); raise ValueError("erro de dado")
        ll.main = outro
        assert ll.rodar() == 1 and len(n) == 1 and reg == [False]
    finally:
        ll.main, ll.registrar_rodada, ll.ESPERA_QUEDA = orig


def test_mesma_venda_juntar():
    """Cliente com 3 cotações que comprou: 1 venda só, as outras "Mesma venda da cotação N"; a feita depois da compra fica aberta."""
    T, M = "12345678", "175/70R14"
    ab = [{"id": 1, "cotacao": "100", "tel_chave": T, "data_cotacao": "2026-12-10", "status": "pendente", "medida": M},
          {"id": 2, "cotacao": "101", "tel_chave": T, "data_cotacao": "2026-12-13", "status": "nao_atende", "medida": M},
          {"id": 3, "cotacao": "102", "tel_chave": T, "data_cotacao": "2026-12-17", "status": "pendente", "medida": M},
          {"id": 4, "cotacao": "103", "tel_chave": T, "data_cotacao": "2026-12-20", "status": "pendente", "medida": M},
          {"id": 9, "cotacao": "900", "tel_chave": "99990000", "data_cotacao": "2026-12-10", "status": "pendente", "medida": M}]
    # o robô achou a compra (17/12) nas cotações 1, 2 e 3: fica só a que virou a O.S.
    mud = [{"id": i, "status": ll.STATUS_COMPROU, "comprou_em": "2026-12-17", "quem": ll.ROBO_MOVERE} for i in (1, 2, 3)]
    m2, mesmas = ll.juntar_mesma_venda(ab, [], mud, {"101"})
    assert [m["id"] for m in m2] == [2], m2
    assert sorted((m["id"], m["de"]) for m in mesmas) == [(1, "101"), (3, "101")], mesmas
    # sem saber qual virou a O.S.: fica a mais nova até a venda
    m2, mesmas = ll.juntar_mesma_venda(ab, [], mud)
    assert [m["id"] for m in m2] == [3] and sorted(m["id"] for m in mesmas) == [1, 2]
    # a loja marcou "Venda ganha" em outra cotação (16/12): as abertas até 16/12 saem; a de 17/12 e a de 20/12 ficam
    vend = [{"cotacao": "099", "tel_chave": T, "status": "venda_ganha", "status_em": "2026-12-16T15:00:00+00:00", "medida": M}]
    m2, mesmas = ll.juntar_mesma_venda(ab, vend, [])
    assert sorted((m["id"], m["de"]) for m in mesmas) == [(1, "099"), (2, "099")] and m2 == []
    # medida DIFERENTE (TI, 20/12/2026): outra necessidade, não junta
    ab2 = [dict(ab[0], medida="205/55R16"), ab[1], dict(ab[2], medida=None)]
    m2, mesmas = ll.juntar_mesma_venda(ab2, vend, [])
    assert [(m["id"], m["de"]) for m in mesmas] == [(2, "099")], mesmas
    mud2 = [{"id": i, "status": ll.STATUS_COMPROU, "comprou_em": "2026-12-17", "quem": ll.ROBO_MOVERE} for i in (1, 2)]
    m2, mesmas = ll.juntar_mesma_venda([dict(ab[0], medida="205/55R16"), ab[1]], [], mud2)
    assert [m["id"] for m in m2] == [2] and mesmas == [], m2     # a 205/55R16 (outra medida) continua aberta


def test_mesma_venda_exemplo_do_ti():
    """Cotação 1 175/75R14 · 2 265/65R18 · 3 265/65R18 e comprou com a 3: a 3 é a venda, a 2 é a mesma venda, a 1 fica PENDENTE."""
    T = "55554444"
    ab = [{"id": 1, "cotacao": "301", "tel_chave": T, "data_cotacao": "2026-12-10", "status": "pendente", "medida": "175/75R14"},
          {"id": 2, "cotacao": "302", "tel_chave": T, "data_cotacao": "2026-12-12", "status": "pendente", "medida": "265/65R18"},
          {"id": 3, "cotacao": "303", "tel_chave": T, "data_cotacao": "2026-12-14", "status": "pendente", "medida": "265/65R18"}]
    mud = [{"id": i, "status": ll.STATUS_COMPROU, "comprou_em": "2026-12-15", "quem": ll.ROBO_MOVERE} for i in (1, 2, 3)]
    for cv_ in ({"303"}, set()):        # sabendo qual virou a O.S. ou não (a mais nova)
        m2, mesmas = ll.juntar_mesma_venda(ab, [], mud, cv_)
        assert [m["id"] for m in m2] == [3], m2
        assert [(m["id"], m["de"]) for m in mesmas] == [(2, "303")], mesmas
    # a loja já marcou "Venda ganha" na 3: a 2 junta, a 1 continua pendente (o robô não marca venda nela)
    vend = [{"cotacao": "303", "tel_chave": T, "status": "venda_ganha", "status_em": "2026-12-15T15:00:00+00:00", "medida": "265/65R18"}]
    mud1 = [{"id": i, "status": ll.STATUS_COMPROU, "comprou_em": "2026-12-15", "quem": ll.ROBO_MOVERE} for i in (1, 2)]
    m2, mesmas = ll.juntar_mesma_venda(ab[:2], vend, mud1)
    assert m2 == [] and [(m["id"], m["de"]) for m in mesmas] == [(2, "303")]
    # a cotação 1 chega atrasada depois disso: entra PENDENTE (não "comprou")
    c = {"cotacao": "301", "telefone": "(69) 9 5555-4444", "loja": "MATRIZ", "data": ll.date(2026, 12, 10), "medida": "175/75R14",
         "cliente": "x", "valor": 1, "operador": ""}
    tv = ll.mapa_vendidos(vend)
    vendas = {k: [(ll.date(2026, 12, 15), 100)] for k in cv.chaves_tel(c["telefone"])}
    novas, motivos = ll.escolher_novas([c], vendas, set(), set(), set(), set(), {k: tv.get(T, []) for k in cv.chaves_tel(c["telefone"])})
    assert [x["cotacao"] for x in novas] == ["301"] and not novas[0].get("mesma_venda_de") and motivos["comprou"] == 0


def test_mesma_venda_cotacao_atrasada_entra_fechada():
    """Cotação que chegou atrasada de um cliente que já comprou com outra cotação da lista: entra já fechada."""
    cots = ll.cotacoes(ler(COT))
    c = cots[0]
    chave = cv.chave_tel(c["telefone"])
    vend = ll.mapa_vendidos([{"cotacao": "777", "tel_chave": chave, "status": "venda_televendas", "comprou_em": c["data"].isoformat(),
                              "responsavel_id": "u1", "responsavel_nome": "Ana", "medida": c.get("medida")}])
    assert c.get("medida"), c
    novas, motivos = ll.escolher_novas(cots, {}, set(), set(), set(), set(), vend)
    n = [x for x in novas if x["cotacao"] == c["cotacao"]][0]
    assert n["mesma_venda_de"] == "777" and n["mesma_venda_resp"] == "u1" and motivos["mesma_venda"] >= 1
    # venda ANTES da cotação: é negociação nova, entra normal
    vend2 = ll.mapa_vendidos([{"cotacao": "777", "tel_chave": chave, "status": "venda_televendas",
                               "comprou_em": (c["data"] - ll.timedelta(days=1)).isoformat(), "medida": c.get("medida")}])
    novas, motivos = ll.escolher_novas(cots, {}, set(), set(), set(), set(), vend2)
    assert not [x for x in novas if x.get("mesma_venda_de")]
    # outra medida: entra normal (pendente)
    vend3 = ll.mapa_vendidos([{"cotacao": "777", "tel_chave": chave, "status": "venda_televendas", "comprou_em": c["data"].isoformat(),
                               "medida": "999/99R99"}])
    novas, motivos = ll.escolher_novas(cots, {}, set(), set(), set(), set(), vend3)
    assert not [x for x in novas if x.get("mesma_venda_de")] and motivos["mesma_venda"] == 0



def test_mesma_venda_no_fluxo():
    """Com o SQL 77: a cotação aberta de um cliente que comprou com outra cotação da lista sai como "Mesma venda"."""
    codigo, reg = _rodar_com_rede({"2026-11-19", "2026-11-20"}, sql77=True, aberta_medida="175/70R14",
                                  vendidas=[{"cotacao": "4000", "tel_chave": "33330010", "status": "venda_ganha",
                                             "status_em": "2026-11-20T15:00:00+00:00", "medida": "175/70R14"}])
    assert codigo == 0
    mv = [b for (u, b) in reg["patch"] if b.get("status") == "mesma_venda"]
    assert mv and mv[0]["mesma_venda_de"] == "4000", reg["patch"]
    assert any(h.get("status") == "mesma_venda" for h in reg["hist"])
    # sem o SQL 77 nada muda
    codigo, reg = _rodar_com_rede({"2026-11-19", "2026-11-20"})
    assert codigo == 0 and not [b for (u, b) in reg["patch"] if b.get("status") == "mesma_venda"]


def test_lotes_iguais_nao_mistura_campos():
    import ligacoes_lojas as ll
    linhas = [{"cotacao": "1", "loja": "MATRIZ"}, {"cotacao": "2", "loja": "MATRIZ", "status": "mesma_venda"},
              {"cotacao": "3", "loja": "CACOAL"}]
    lotes = list(ll.lotes_iguais(linhas))
    assert all(len({tuple(sorted(l)) for l in lote}) == 1 for lote in lotes), lotes
    assert sorted(l["cotacao"] for lote in lotes for l in lote) == ["1", "2", "3"]
    assert [len(x) for x in ll.lotes_iguais([{"a": 1}] * 1200)] == [500, 500, 200]


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("ok", nome)
