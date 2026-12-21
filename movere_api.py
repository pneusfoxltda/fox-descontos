"""
movere_api.py · Vendas pela API OFICIAL do Movere (na hora, sem esperar o Analytics da madrugada)
================================================================================================
Usado pelos robôs da "venda concluída" (conferir_vendas_movere.py, descontos) e das Ligações (ligacoes_lojas.py).
Lê as notas fiscais emitidas (NotasFiscaisEmitidas) de todas as lojas num período e devolve, só das VENDAS
(sem transferência, remessa nem carcaça; devolução de venda fica de fora):
  · por telefone  → {últimos 8 dígitos: [(dia, valor), ...]}  (mesmo formato do Analytics)
  · por orçamento → {nº do orçamento: (dia, valor)}            (para achar o desconto pelo número)
Login com Ambiente + Usuário + Senha (segredos MOVERE_API_AMBIENTE / _USUARIO / _SENHA). Cada login gera um token
novo e NÃO derruba o token de outra integração que usa o mesmo usuário (testado em 25/11/2026).
Nunca imprime telefone, nome nem valor: só contagens.
"""
import os, re
from datetime import date, datetime, timedelta, timezone

import httpx

BASE = "https://api.moveresoftware.com"
POR_PAGINA = 100
# Como foi a última busca (os robôs gravam isto no registro da rodada e o 🩺 Monitor mostra)
ESTADO = {"api_configurada": False, "api_ok": None, "api_notas": 0, "api_vendas": 0, "api_cotacoes_os": 0, "api_erro": None}
DIAS_API = 10          # os robôs buscam pela API só os últimos 10 dias (o Analytics cobre os mais antigos; 45 dias passava de 15 min)


def configurada() -> bool:
    return all(os.environ.get(n, "").strip() for n in ("MOVERE_API_AMBIENTE", "MOVERE_API_USUARIO", "MOVERE_API_SENHA"))


def login(cli: httpx.Client) -> str:
    r = cli.post(f"{BASE}/api/LoginComAmbiente", json={"ambiente": os.environ["MOVERE_API_AMBIENTE"].strip(),
                 "usuario": os.environ["MOVERE_API_USUARIO"].strip(), "senha": os.environ["MOVERE_API_SENHA"].strip()})
    r.raise_for_status()
    tok = (r.json() or {}).get("token")
    if not tok:
        raise RuntimeError("a API do Movere não devolveu o token")
    return tok


def _get(cli, tok, rota, params=None, tentativas=4):
    """GET na API com nova tentativa quando ela demora ou falha de passagem (30/11/2026: das 9h45 em diante a API do Movere
    estourou o tempo em toda rodada, e um único pedido lento derrubava tudo para a rotina 553, que leva ~40 min)."""
    import time
    for t in range(tentativas):
        try:
            r = cli.get(f"{BASE}{rota}", headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"},
                        params=params or {}, timeout=httpx.Timeout(240.0, connect=30.0))
            if r.status_code in (429, 500, 502, 503, 504) and t < tentativas - 1:
                time.sleep(10 * (t + 1))
                continue
            r.raise_for_status()
            return r.json()
        except (httpx.TimeoutException, httpx.TransportError):
            if t == tentativas - 1:
                raise
            time.sleep(10 * (t + 1))


def _lista(j):
    if isinstance(j, list):
        return j
    if isinstance(j, dict):
        return next((v for v in j.values() if isinstance(v, list)), [])
    return []


def lojas(cli, tok) -> list:
    return [x["codigoEstabelecimento"] for x in _lista(_get(cli, tok, "/api/Estabelecimentos"))
            if x.get("codigoEstabelecimento") is not None and x.get("ativo") is not False]


def codigo_gm(cli, tok) -> str:
    """Código da loja de Guajará-Mirim (FOX-GM) na lista de estabelecimentos da API (pelo nome)."""
    for x in _lista(_get(cli, tok, "/api/Estabelecimentos")):
        texto = " ".join(str(v) for v in x.values() if isinstance(v, str)).upper()
        if "GUAJAR" in texto or re.search(r"\bFOX[- ]?GM\b", texto):
            return str(x.get("codigoEstabelecimento"))
    return ""


def _dia(s):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(s or "")) or re.match(r"(\d{2})/(\d{2})/(\d{4})", str(s or ""))
    if not m:
        return None
    a, b, c = m.groups()
    return date(int(a), int(b), int(c)) if len(a) == 4 else date(int(c), int(b), int(a))


def cancelada(nf: dict) -> bool:
    """Nota cancelada no Movere (a API devolve a nota com o bloco Cancelamento preenchido, ou a NF-e com cancelamento)."""
    c = nf.get("Cancelamento") or nf.get("cancelamento") or {}
    e = nf.get("NFe") or nf.get("nfe") or {}
    return bool((isinstance(c, dict) and (c.get("dtacancelamento") or c.get("motivocancelamento")))
                or (isinstance(e, dict) and e.get("dtacancelamentonfe")))


def tipo_nota(nf: dict) -> str:
    """'venda', 'devolucao' ou 'outra' (transferência, remessa, carcaça… e nota CANCELADA), pela descrição de entrada/saída.
    Nota cancelada nunca conta (29/11/2026: a API devolve as canceladas; contar elas inflava as vendas, ex.: a Rafaela +8,4%)."""
    if cancelada(nf):
        return "outra"
    d = str(nf.get("descricaoentradaesaida") or "").upper()
    if "DEVOLU" in d and "VENDA" in d:
        return "devolucao"
    if "REMESSA" in d:   # "VENDA P/ ENTREGA FUTURA - REMESSA FÍSICA DA MERCADORIA" (TI, 21/12/2026): só a saída dos pneus de uma venda
        return "outra"   # já faturada antes (nota de faturamento); nunca conta no faturamento do vendedor
    if "VENDA" in d:
        return "venda"
    return "outra"


def simplificar(item: dict, loja) -> dict:
    """Uma nota da API → só o que os robôs usam."""
    nf = item.get("NF") or item.get("nf") or item
    cm, cl = nf.get("Comercial") or nf.get("comercial") or {}, nf.get("Cliente") or nf.get("cliente") or {}
    tels = {re.sub(r"\D", "", str(cl.get(k) or "")) for k in ("fonecelular", "fonecom")}
    return {"dia": _dia(nf.get("dtaemissao")), "valor": float(nf.get("valortotalnota") or 0), "tipo": tipo_nota(nf),
            "orcamento": cm.get("idorcamento"), "tels": {t[-8:] for t in tels if len(t) >= 8}, "loja": loja}


def notas(cli, tok, desde: date, ate: date, log=print) -> list:
    """Todas as notas de todas as lojas no período (paginado de 100 em 100)."""
    out = []
    for loja in lojas(cli, tok):
        for p in range(1, 400):
            l = _lista(_get(cli, tok, "/api/NotasFiscaisEmitidas",
                            {"codigoLoja": loja, "emissaoInicial": desde.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
            out += [simplificar(x, loja) for x in l]
            if len(l) < POR_PAGINA:
                break
    log(f"🛰️ API do Movere: {len(out)} notas de {desde:%d/%m} a {ate:%d/%m} · vendas: {sum(1 for n in out if n['tipo'] == 'venda')}")
    return out


def buscar_paralelo(cli, tok, rota: str, ini: date, fim: date, extra: dict = None, lojas_: list = None,
                    dias_por_parte: int = 3, trabalhadores: int = 5) -> list:
    """Busca rápida: divide o período em pedaços de poucos dias × loja e pede vários ao mesmo tempo (a API leva alguns
    segundos por página; uma loja de cada vez, o mês inteiro levava ~12 min). Devolve a lista (bruta) de todos os registros.
    Cada pedaço é paginado de 100 em 100. Os pedaços não se sobrepõem (dias inteiros, do primeiro ao último)."""
    from concurrent.futures import ThreadPoolExecutor
    lojas_ = lojas_ if lojas_ is not None else lojas(cli, tok)
    partes, d = [], ini
    while d <= fim:
        f = min(fim, d + timedelta(days=dias_por_parte - 1))
        partes += [(loja, d, f) for loja in lojas_]
        d = f + timedelta(days=1)

    def uma(parte):
        loja, a, b = parte
        out = []
        for p in range(1, 400):
            l = _lista(_get(cli, tok, rota, {"codigoLoja": loja, "emissaoInicial": a.isoformat(), "emissaoFinal": b.isoformat(),
                                             "pagina": p, **(extra or {})}))
            for x in l:
                if isinstance(x, dict):
                    x.setdefault("_loja", loja)   # de que loja veio (Venda GM, Varejo)
            out += l
            if len(l) < POR_PAGINA:
                break
        return out

    with ThreadPoolExecutor(max_workers=trabalhadores) as ex:
        return [x for bloco in ex.map(uma, partes) for x in bloco]


def vendas_por_telefone(ns: list) -> dict:
    v = {}
    for n in ns:
        if n["tipo"] != "venda" or not n["dia"]:
            continue
        for t in n["tels"]:
            v.setdefault(t, []).append((n["dia"], n["valor"]))
    return v


def vendas_por_orcamento(ns: list) -> dict:
    """{(loja, nº da O.S.): (1º dia, valor)}. O nº da O.S. REPETE entre lojas (ARIQUEMES × ATACADO e XAPURI × JI-PARANA,
    conferido em 30/11/2026), por isso a chave leva a loja."""
    v = {}
    for n in ns:
        if n["tipo"] != "venda" or not n["dia"] or not n["orcamento"]:
            continue
        k = (str(n.get("loja") or ""), str(n["orcamento"]))
        dia, val = v.get(k, (n["dia"], 0.0))
        v[k] = (min(dia, n["dia"]), round(val + n["valor"], 2))
    return v


def cotacoes_para_os(cli, tok, desde: date, ate: date, log=print) -> dict:
    """{nº da cotação: (loja, nº da O.S.)} das O.S. que viraram nota no período (ConsultaOrcamentos com status 2 = Nota gerada).
    O nº da cotação não repete entre lojas (conferido em 30/11/2026); o da O.S. repete, por isso vai junto a loja.
    Nos descontos, "Orçamento" = nº da COTAÇÃO e "O.S." = nº da ordem de serviço (a nota traz o nº da O.S.)."""
    out = {}
    for loja in lojas(cli, tok):
        for p in range(1, 400):
            l = _lista(_get(cli, tok, "/api/ConsultaOrcamentos",
                            {"codigoLoja": loja, "emissaoInicial": desde.isoformat(), "emissaoFinal": ate.isoformat(),
                             "status": 2, "pagina": p}))
            for x in l:
                o = x.get("orcamento") or x
                if o.get("idcotacao") and o.get("idorcamento"):
                    out[str(o["idcotacao"])] = (str(loja), str(o["idorcamento"]))
            if len(l) < POR_PAGINA:
                break
    log(f"🛰️ API do Movere: {len(out)} cotações que viraram O.S. com nota")
    return out


def cotacoes_que_viraram_os(cli, tok, desde: date, ate: date, log=print) -> dict:
    """{nº da cotação: (dia, valor, 'nota'|'os')} das cotações que viraram O.S. no período (funil do televendas).
    Regra do TI (27/11/2026): cotação que virou O.S. é VENDA. Status 2 = O.S. com nota (dia = data da nota);
    status 1 = O.S. aberta, ainda sem nota (dia = criação da O.S.). Valor = valor total da O.S."""
    out = {}
    for loja in lojas(cli, tok):
        for status in (2, 1):
            for p in range(1, 400):
                l = _lista(_get(cli, tok, "/api/ConsultaOrcamentos",
                                {"codigoLoja": loja, "emissaoInicial": desde.isoformat(), "emissaoFinal": ate.isoformat(),
                                 "status": status, "pagina": p}))
                for x in l:
                    o = x.get("orcamento") or x
                    if not o.get("idcotacao") or not o.get("idorcamento"):
                        continue
                    if "VENDA" not in str(o.get("descricaoentradaesaida") or "VENDA").upper():
                        continue
                    dia = _dia(o.get("dataemissaonf") if status == 2 else None) or _dia(o.get("datacricaoos"))
                    if not dia:
                        continue
                    k = str(o["idcotacao"])
                    if k not in out or (status == 2 and out[k][2] != "nota"):
                        out[k] = (dia, float(o.get("valortotalorcamento") or 0), "nota" if status == 2 else "os")
                if len(l) < POR_PAGINA:
                    break
    log(f"🛰️ API do Movere: {len(out)} cotações que viraram O.S. ({sum(1 for v in out.values() if v[2] == 'nota')} com nota)")
    return out


def por_numero(vendas_os: dict, cot_os: dict) -> dict:
    """{('os', nº): [(loja, dia, valor), ...], ('cotacao', nº): [(loja, dia, valor)]} para achar o desconto pelo número certo do
    seu tipo. A O.S. pode ter mais de uma loja (o nº repete); a cotação leva à O.S. da MESMA loja (sem confusão)."""
    out = {}
    for (loja, n), (dia, val) in vendas_os.items():
        out.setdefault(("os", n), []).append((loja, dia, val))
    for cot, alvo in cot_os.items():
        loja, os_ = alvo if isinstance(alvo, tuple) else ("", alvo)
        if (loja, os_) in vendas_os:
            dia, val = vendas_os[(loja, os_)]
            out[("cotacao", cot)] = [(loja, dia, val)]
    return out


def juntar(a: dict, b: dict) -> dict:
    """Junta dois {telefone: [(dia, valor)]} sem repetir a mesma venda."""
    out = {k: list(v) for k, v in a.items()}
    for k, l in b.items():
        atual = out.setdefault(k, [])
        for x in l:
            if x not in atual:
                atual.append(x)
    return out


def buscar(desde: date, ate: date, log=print):
    """(por_telefone, por_numero) da API, ou ({}, {}) se a API não estiver configurada ou falhar.
    por_numero = {('os', nº da O.S.) ou ('cotacao', nº da cotação): (dia, valor)}."""
    ESTADO.update(api_configurada=configurada(), api_ok=None, api_notas=0, api_vendas=0, api_cotacoes_os=0, api_erro=None)
    if not configurada():
        log("ℹ️ API do Movere não configurada (segredos MOVERE_API_*): segue só com o Analytics")
        return {}, {}
    try:
        with httpx.Client(timeout=120) as cli:
            tok = login(cli)
            ns = notas(cli, tok, desde, ate, log)
            ESTADO.update(api_ok=True, api_notas=len(ns), api_vendas=sum(1 for n in ns if n["tipo"] == "venda"))
            try:
                cot_os = cotacoes_para_os(cli, tok, desde, ate, log)
            except Exception as e:   # sem a ligação cotação → O.S., ainda acha pela O.S. e pelo telefone
                log(f"⚠️ Cotações da API falharam ({type(e).__name__}): segue pela O.S. e pelo telefone")
                cot_os = {}
            ESTADO["api_cotacoes_os"] = len(cot_os)
        return vendas_por_telefone(ns), por_numero(vendas_por_orcamento(ns), cot_os)
    except Exception as e:
        ESTADO.update(api_ok=False, api_erro=type(e).__name__)
        log(f"⚠️ API do Movere falhou ({type(e).__name__}): segue só com o Analytics")
        return {}, {}
