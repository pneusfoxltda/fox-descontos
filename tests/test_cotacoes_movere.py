"""Testes do cotacoes_movere.py (plano B das Ligações; sem rede, dados inventados).
Rodar:  python tests/test_cotacoes_movere.py"""
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cotacoes_movere as cm  # noqa: E402
import ligacoes_lojas as ll  # noqa: E402

SEG, TER, DOM = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 6)


def test_numero_da_linha():
    assert cm.numero_da_linha("ARIQUEMES969217") == "969217"
    assert cm.numero_da_linha("C.AUTOPVH175744") == "175744"
    assert cm.numero_da_linha("C.AUTO PVH 175744") == "175744"
    assert cm.numero_da_linha("RECAP-PVH175748") == "175748"
    assert cm.numero_da_linha("Loja") is None
    assert cm.numero_da_linha("") is None


def test_telefone_e_nome():
    assert cm.telefone_texto("FULANO DE TAL 69999990001") == "69999990001"
    assert cm.telefone_texto("FULANO (69) 99999-0001") == "69999990001"
    assert cm.telefone_texto("FULANO 69 3333-0001") == "6933330001"
    assert cm.telefone_texto("123456 FULANO CADASTRADO") == ""        # código do cadastro não é telefone
    assert cm.nome_texto("FULANO DE TAL 69999990001") == "FULANO DE TAL"
    assert cm.nome_texto("123456 - FULANO CADASTRADO") == "FULANO CADASTRADO"
    assert cm.nome_texto("69999990001") == ""


def test_telefone_cadastro():
    assert cm.telefone_cadastro({"fonecelular": "(69) 99999-0002"}) == "69999990002"
    assert cm.telefone_cadastro({"fonecelular": "", "fonecom": "3333-0002", "ddd": "69"}) == "6933330002"
    assert cm.telefone_cadastro({"fonecelular": "999990002", "ddd": "069"}) == "69999990002"
    assert cm.telefone_cadastro({"fonecelular": "5569999990002"}) == "69999990002"
    assert cm.telefone_cadastro({"fonecelular": "0"}) == ""
    assert cm.telefone_cadastro(None) == ""


def test_quando_usar():
    # Domingo nunca; dia com o BI cheio também não
    assert cm.dias_suspeitos([SEG, TER, DOM], {SEG: 800, TER: 3}) == [TER]
    assert cm.dias_suspeitos([SEG], {}) == [SEG]
    # API com bem mais que o BI → usa; quase igual → não
    assert cm.dias_incompletos({TER: 3}, {TER: 700}) == [TER]
    assert cm.dias_incompletos({SEG: 300}, {SEG: 330}) == []
    assert cm.dias_incompletos({}, {SEG: 15}) == []          # dia fraco (poucas cotações) não dispara


def test_montar():
    api = {TER: {
        "1001": {"_loja": "MATRIZ", "valortotalorcamento": 500.5, "cliente": {"nome": "CONSUMIDOR"},
                 "comercial": {"nomevendedor": "EDILEIA DA SILVA "},
                 "produtos": [{"descricao": "VALVULA"}, {"descricao": "PNEU 185/65R15 LISO", "valortotalitem": 500.5}]},
        "1002": {"_loja": "CACOAL", "valortotalorcamento": 0, "cliente": {"nome": "MARIA CADASTRADA", "fonecelular": "99999-0003", "ddd": "69"},
                 "comercial": {"nomevendedor": "JOAO"}, "produtos": [{"descricao": "OLEO", "valortotalitem": 80}]},
        "1003": {"_loja": "MATRIZ", "cliente": {}, "comercial": {}, "produtos": []},      # sem telefone: fica de fora
        "1004": {"_loja": "MATRIZ", "cliente": {}, "comercial": {}, "produtos": []},      # já está no BI
        # do televendas (TI, 14/12/2026): com operador, a Fernanda (IA) ou uma operadora do televendas → fora
        "1005": {"_loja": "MATRIZ", "cliente": {}, "comercial": {"idoperador": 298172, "nomevendedor": "FERNANDA"}, "produtos": []},
        "1006": {"_loja": "ARIQUEMES", "cliente": {}, "comercial": {"nomevendedor": "FERNANDA"}, "produtos": []},
        "1007": {"_loja": "C.AUTO PVH", "cliente": {}, "comercial": {"nomevendedor": "GRAZIELE MACHADO GARCIA"}, "produtos": []},
        "1008": {"_loja": "CACOAL", "cliente": {}, "comercial": {"idoperador": "286240", "nomevendedor": "JOAO"}, "produtos": []},
    }}
    r11 = {"1001": "FULANO DE TAL 69999990001", "1002": "445566", "1003": "SEM FONE", "1004": "X 69999990004",
           "1005": "A 69999990005", "1006": "B 69999990006", "1007": "C 69999990007", "1008": "D 69999990008"}
    cots, cont = cm.montar(api, r11, {"1004"}, ll.medida_de)
    assert [c["cotacao"] for c in cots] == ["1001", "1002"]
    a, b = cots
    assert a == {"cotacao": "1001", "cliente": "FULANO DE TAL", "telefone": "69999990001", "data": TER, "loja": "MATRIZ",
                 "operador": "", "vendedor": "EDILEIA DA SILVA", "valor": 500.5, "medida": "185/65R15", "origem": "loja",
                 "fonte": "movere"}
    assert b["cliente"] == "MARIA CADASTRADA" and b["telefone"] == "69999990003" and b["valor"] == 80 and b["medida"] is None
    assert cont == {"api": 8, "no_bi": 1, "televendas": 4, "tel_rotina11": 1, "tel_cadastro": 1, "sem_telefone": 1, "fora_rotina11": 0}
    # vendedor da loja que só tem nome parecido não sai (a outra Sabrina, Fernanda com sobrenome)
    assert not cm.do_televendas({"comercial": {"nomevendedor": "SABRINA DUARTE MOREIRA"}})
    assert not cm.do_televendas({"comercial": {"nomevendedor": "FERNANDA SOUZA LIMA", "idoperador": 0}})
    # Toda cotação do plano B entra na lista (origem loja), como as do BI
    assert all(ll.entra_na_lista(c, date(2026, 12, 11)) for c in cots)


def test_linhas_pdf():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas
    caminho = os.path.join(tempfile.mkdtemp(), "r11.pdf")
    c = canvas.Canvas(caminho, pagesize=landscape(A4))
    c.setFont("Helvetica", 5)
    h = landscape(A4)[1]
    y = h - 40
    c.drawString(5, y, "Data de Emissão Inicial: 08/12/2026")
    y -= 14
    for txt, x in (("Loja", 5), ("O.S", 49), ("Data/Hora", 82), ("Cliente", 128), ("Placa", 304), ("Veículo", 332),
                   ("Situação", 411), ("Vendedor", 473), ("Valor", 547), ("Total", 569)):
        c.drawString(x, y, txt)
    for loja_num, cliente in (("ARIQUEMES969217", "FULANO DE TAL 69999990001"), ("C.AUTO PVH175744", "445566"),
                              ("MATRIZ900001", "NOME MUITO GRANDE QUE")):
        y -= 12
        c.drawString(5, y, loja_num)
        c.drawString(76, y, "08/12/2026 10:15")       # no PDF real a data começa antes do cabeçalho "Data/Hora"
        c.drawString(128, y, cliente)
        c.drawString(411, y, "Cotação")
        c.drawString(473, y, "VENDEDOR")
        c.drawString(547, y, "100,00")
    y -= 9
    c.drawString(128, y, "QUEBROU 69 99999-0009")      # continuação do nome (sem nº da cotação)
    y -= 20
    c.drawString(5, y, "Quantidade de O.S: 3 Valor Total: 300,00")
    c.save()
    out = cm.linhas_pdf(caminho)
    assert out == {"969217": "FULANO DE TAL 69999990001", "175744": "445566",
                   "900001": "NOME MUITO GRANDE QUE QUEBROU 69 99999-0009"}, out
    assert cm.telefone_texto(out["900001"]) == "69999990009"


def test_plano_b_sem_api(monkeypatch=None):
    # Sem a API configurada (ou BI cheio) o plano B não faz nada e não derruba a rodada
    antes = os.environ.pop("MOVERE_API_SENHA", None)
    try:
        logs = []
        assert cm.plano_b([TER], [], ll.medida_de, log=logs.append) == ([], [])
        cheio = [{"data": TER, "cotacao": str(i)} for i in range(500)]
        assert cm.plano_b([TER], cheio, ll.medida_de, log=logs.append) == ([], [])
    finally:
        if antes is not None:
            os.environ["MOVERE_API_SENHA"] = antes


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("test_"):
            f()
            print("✅", nome)
    print("Tudo certo.")
