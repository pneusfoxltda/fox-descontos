"""diag_nota_campos.py · Só LEITURA (TI, 08/12/2026): a API do Movere mostra "185/65R15" em ALGUM campo da nota 398381 (PARINTINS, 01/12)?
O item vem com descricao "II E IPI EM GM". Varre TODOS os campos da nota e de outras rotas da mesma venda (O.S. 105616, Documentos,
NotasFiscaisEmitidasPorEstruturaDeItens). Imprime só o CAMINHO dos campos e os valores que têm a medida / SUNSET / 66100 (texto de produto,
nada de cliente). Dos blocos Cliente/Emissor/Parcelas só os nomes dos campos."""
import re
from datetime import date
import httpx
import movere_api as ma

NOTA, OS_, LOJA, DIA = "398381", "105616", "201", date(2026, 12, 1)
ALVO = re.compile(r"185\s*/?\s*65|SUNSET|66100|ENZO", re.I)
PRIV = re.compile(r"cliente|emissor|destinat|parcela|endere|fone|email|cpf|cnpj|nome|razao", re.I)


def varre(o, cam="", achados=None, campos=None):
    achados = [] if achados is None else achados
    campos = set() if campos is None else campos
    if isinstance(o, dict):
        for k, v in o.items():
            varre(v, f"{cam}.{k}" if cam else k, achados, campos)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            varre(v, f"{cam}[{i}]", achados, campos)
    else:
        campos.add(re.sub(r"\[\d+\]", "[]", cam))
        if ALVO.search(str(o)) and not PRIV.search(cam):
            achados.append((cam, str(o)[:120]))
    return achados, campos


def mostrar(titulo, dados):
    a, c = varre(dados)
    print(f"\n=== {titulo}: {len(c)} campos")
    print("   campos:", sorted(c))
    print("   ✅ achou a medida/produto em:" if a else "   ❌ não aparece 185/65, SUNSET, 66100 nem ENZO em nenhum campo")
    for cam, v in a:
        print(f"      {cam} = {v}")


with httpx.Client(timeout=120) as c:
    tok = ma.login(c)
    nota = None
    for p in range(1, 50):
        l = ma._lista(ma._get(c, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": LOJA, "emissaoInicial": DIA.isoformat(),
                                                                       "emissaoFinal": DIA.isoformat(), "pagina": p}))
        nota = next((x for x in l if str((x.get("NF") or x).get("idnotafiscal")) == NOTA), None)
        if nota or len(l) < 100:
            break
    mostrar("NotasFiscaisEmitidas · nota 398381", nota or {})
    for rota, params in [("/api/NotasFiscaisEmitidasPorEstruturaDeItens", {"codigoLoja": LOJA, "emissaoInicial": DIA.isoformat(), "emissaoFinal": DIA.isoformat(), "pagina": 1}),
                         ("/api/Documentos", {"estabelecimento": LOJA, "notaFiscal": NOTA}),
                         ("/api/Documentos", {"estabelecimento": LOJA, "orcamento": OS_})]:
        try:
            r = ma._get(c, tok, rota, params)
            lst = ma._lista(r) if not isinstance(r, list) else r
            alvo = [x for x in (lst or []) if NOTA in str(x) or OS_ in str(x)] or (lst or [])[:1]
            mostrar(f"{rota} {sorted(params)}", alvo or r)
        except Exception as e:
            print(f"\n=== {rota}: erro {type(e).__name__} {str(e)[:120]}")
    for st in (2,):
        l = ma.buscar_paralelo(c, tok, "/api/ConsultaOrcamentos", date(2026, 11, 25), DIA, {"status": st}, lojas_=[LOJA])
        o = next((x for x in l if str((x.get("orcamento") or x).get("idorcamento")) == OS_), None)
        mostrar(f"ConsultaOrcamentos status {st} · O.S. 105616", o or {})
