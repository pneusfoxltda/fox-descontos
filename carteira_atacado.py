"""Carteira Atacado 2.0 (TI, 30/12/2026) · robô carteira_atacado.py (workflow carteira-atacado.yml).

Cópia SEPARADA do robô da Carteira de Clientes 2.0 (Truck), com tabelas próprias (carteira_atacado*, SQL 110). Nada daqui muda o Truck.
O que é diferente do Truck: qualquer item ou serviço conta para o Cont. e o Positivado (sem famílias); não tem a pausa de 25 dias; a base do Cont.
é a rotina 718; a volta do mês vale desde o 1º dia; a conferência da noite começa depois da do Truck (mesmo login do Movere).

1. Cadastro (/api/Clientes): copia os clientes cujo "Vendedor 1" é uma das vendedoras de carteira_atacado_vendedores. São ~10 clientes por
   segundo e a API não filtra: vai em partes, continuando da página em que parou (carteira_atacado_estado). Depois da 1ª leitura completa,
   1x por dia à noite, junto com a conferência da rotina 718 (só sai da carteira quem não está em nenhuma das duas).
2. Distribuição, 1x por dia útil do ✏️ Editar metas: quem ainda não passou no mês ÷ dias úteis que faltam; 2 são o Desafio do dia (S/C e
   maior Cont.), o resto do menor Cont. para o maior. Sem pausa depois da compra (TI, 31/12/2026). Só Pendente de contato entra.
3. Em toda rodada: orçamentos, compras (últimos dias e, aos poucos, 12 meses para trás), faturamento do mês pela vendedora da nota e o
   recálculo (carteira_atacado_recalcular). O custo NUNCA é guardado.
4. Rotina 718 (Excel por vendedora), 1x por dia: o Cont. de quem ainda não tem base (cont_base_mes, gravado uma vez por cliente).

O registro do GitHub Actions é PÚBLICO: só contagens, códigos e nomes de vendedores. Nunca nome, telefone ou documento de cliente.
DRY_RUN=1 mostra o que faria sem gravar. MINUTOS = tempo de leitura por rodada."""
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
PVH = timezone(timedelta(hours=-4))
AO_MESMO_TEMPO = 10


def _h(chave):
    return {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}


def digitos(v) -> str:
    return "".join(ch for ch in str(v or "") if ch.isdigit())


def numero(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def linha_cliente(c: dict, vendedores: set, agora: str):
    """Cliente da API → linha da carteira (só os do Atacado; os outros → None)."""
    cod_v = str(c.get("vendedorResponsavel") or "").strip()
    cod = c.get("codigoCliente")
    if cod_v not in vendedores or cod in (None, ""):
        return None
    return {"cod_cliente": int(cod), "nome": str(c.get("razaoSocial") or c.get("nome") or "").strip()[:150] or None,
            "fantasia": str(c.get("nomeFantasia") or "").strip()[:150] or None,
            "celular": digitos(c.get("telefoneCelular"))[:15] or None, "telefone": digitos(c.get("telefone"))[:15] or None,
            "cidade": str(c.get("cidade") or "").strip()[:80] or None, "uf": str(c.get("uf") or c.get("estado") or "").strip()[:2] or None,
            "limite": numero(c.get("limiteCredito")), "limite_disp": numero(c.get("limiteCreditoDisponivel")),
            "situacao_credito": str(c.get("situacaoCreditoDesc") or "").strip()[:60] or None,
            "tabela_preco": str(c.get("tabelaDePreco") or "").strip()[:60] or None,   # TI, 31/12/2026 (SQL 114): 👑 = ATACADO PREMIUM
            "vendedor_cod": cod_v, "na_carteira": True, "atualizado_em": agora}


DESAFIO = 2          # TI, 22/12/2026: "Desafio do dia" = 2 clientes por dia, os de maior Cont., dentro da quantidade do dia
CONT_SEM = 12        # Cont. desconhecido conta como 12 (12 meses ou mais sem comprar)


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo de Meeus/Jones/Butcher, calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    return date(ano, mes, (h + l - 7 * m + 114) % 31 + 1)


def feriados_nacionais(ano: int) -> set:
    """TI, 22/12/2026: o robô pula sozinho os feriados nacionais (o ✏️ Editar metas só mostra o mês atual: 01/01 não dá para marcar
    antes). Fixos + Carnaval (segunda e terça) e Sexta-feira Santa, que mudam com a Páscoa."""
    p = pascoa(ano)
    fixos = {(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (11, 20), (12, 25)}
    return {date(ano, m, d) for m, d in fixos} | {p - timedelta(days=48), p - timedelta(days=47), p - timedelta(days=2)}


def dia_util(d: date, feriados: set) -> bool:
    """Calendário do ✏️ Editar metas: domingo nunca conta; o dia marcado (feriado_DD) e o feriado nacional também não."""
    return d.weekday() != 6 and d.day not in feriados and d not in feriados_nacionais(d.year)


def dias_uteis_restantes(hoje: date, feriados: set) -> int:
    d, n = hoje, 0
    while d.month == hoje.month:
        n += dia_util(d, feriados)
        d += timedelta(days=1)
    return n


def _data(v):
    try:
        return date.fromisoformat(str(v)[:10]) if v else None
    except ValueError:
        return None


def unidades(clientes: list) -> list:
    """O que entra na distribuição: clientes soltos e grupos (empresa de grupo, grupo vazio e cliente tirado da carteira não)."""
    com_empresa = {c.get("grupo_cod") for c in clientes if c.get("grupo_cod") and c.get("na_carteira", True)}
    out = []
    for c in clientes:
        if not c.get("na_carteira", True) or c.get("grupo_cod"):
            continue
        if c.get("retirado_de") and c.get("retirado_de") == c.get("vendedor_cod"):
            continue
        if c["cod_cliente"] < 0 and c["cod_cliente"] not in com_empresa:
            continue
        out.append(c)
    return out


def escolher_dia(clientes: list, hoje: date, feriados: set) -> tuple:
    """Clientes de UM vendedor → (desafio, distribuição) de hoje (TI, 22/12/2026).
    Volta = o mês: só quem ainda não entrou na lista neste mês. Quantidade = os que faltam ÷ dias úteis que faltam (com hoje).
    Desafio do dia: os S/C (Cont. vazio) primeiro, depois os 2 de maior Cont. (empate: comprou há mais tempo). Distribuição: de baixo para cima (menor Cont.; empate:
    comprou mais recente; nunca comprou por último). Sem pausa depois da compra (TI, 31/12/2026: o
    cliente do Atacado compra várias vezes no mês; no Truck a pausa de 25 dias continua)."""
    if not dia_util(hoje, feriados):
        return [], []
    mes0 = hoje.replace(day=1).isoformat()
    # TI, 24/12/2026: cliente com orçamento do vendedor neste mês (fora_mes) sai das tarefas futuras do mês
    # TI, 29/12/2026: só quem está em Pendente de contato entra na roleta (com qualquer outro status, inclusive agendado para frente, não
    # é tarefa do mês; na virada do mês os status voltam para Pendente, menos o Agendou)
    faltam = [c for c in unidades(clientes) if (c.get("dist_dia") or "") < mes0 and (c.get("fora_mes") or "") < mes0
              and (c.get("status") or "pendente") == "pendente"]
    n = math.ceil(len(faltam) / max(1, dias_uteis_restantes(hoje, feriados))) if faltam else 0
    cont = lambda c: c["cont"] if c.get("cont") is not None else CONT_SEM
    ordem_u = lambda c: (_data(c.get("ult_compra")) or date.min).toordinal()
    # TI, 23/12/2026: S/C (Cont. vazio no Movere) é prioridade: vem antes de todos no Desafio do dia (acima de 158, 190 meses…),
    # então no começo do mês os S/C são os desafios da equipe; na distribuição eles ficam por último (guardados para o desafio).
    sc = lambda c: c.get("cont") is None
    des = sorted(faltam, key=lambda c: (not sc(c), -cont(c), ordem_u(c), c["cod_cliente"]))[:min(DESAFIO, n)]
    ja = {c["cod_cliente"] for c in des}
    dist = sorted((c for c in faltam if c["cod_cliente"] not in ja),
                  key=lambda c: (sc(c), cont(c), -ordem_u(c) if c.get("ult_compra") else 1, c["cod_cliente"]))[:n - len(des)]
    return des, dist


class Supa:
    def __init__(self, cli, chave, dry):
        self.cli, self.chave, self.dry = cli, chave, dry

    def get(self, tabela, params: str) -> list:
        out, ini = [], 0
        while True:
            r = self.cli.get(f"{SUPABASE_URL}/rest/v1/{tabela}?{params}", headers={**_h(self.chave), "Range": f"{ini}-{ini + 999}"})
            r.raise_for_status()
            lote = r.json()
            out += lote
            if len(lote) < 1000:
                return out
            ini += 1000

    def upsert(self, tabela, linhas, conflito):
        if self.dry or not linhas:
            return
        for i in range(0, len(linhas), 500):
            r = self.cli.post(f"{SUPABASE_URL}/rest/v1/{tabela}?on_conflict={conflito}", json=linhas[i:i + 500],
                              headers={**_h(self.chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
            if r.status_code >= 300:
                raise RuntimeError(f"gravar {tabela}: {r.status_code} {r.text[:200]}")

    def inserir(self, tabela, linhas):
        if self.dry or not linhas:
            return
        for i in range(0, len(linhas), 500):
            r = self.cli.post(f"{SUPABASE_URL}/rest/v1/{tabela}", json=linhas[i:i + 500], headers={**_h(self.chave), "Prefer": "return=minimal"})
            if r.status_code >= 300:
                raise RuntimeError(f"gravar {tabela}: {r.status_code} {r.text[:200]}")

    def mudar(self, tabela, filtro, campos):
        if self.dry:
            return
        r = self.cli.patch(f"{SUPABASE_URL}/rest/v1/{tabela}?{filtro}", json=campos, headers={**_h(self.chave), "Prefer": "return=minimal"})
        if r.status_code >= 300:
            raise RuntimeError(f"mudar {tabela}: {r.status_code} {r.text[:200]}")

    def apagar(self, tabela, filtro):
        if self.dry:
            return
        r = self.cli.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?{filtro}", headers={**_h(self.chave), "Prefer": "return=minimal"})
        if r.status_code >= 300:
            raise RuntimeError(f"apagar {tabela}: {r.status_code} {r.text[:200]}")

    def estado(self, chave):
        r = self.get("carteira_atacado_estado", f"chave=eq.{chave}&select=valor")
        return (r[0]["valor"] if r else None) or {}

    def guardar(self, chave, valor):
        self.upsert("carteira_atacado_estado", [{"chave": chave, "valor": valor, "atualizado_em": datetime.now(timezone.utc).isoformat()}], "chave")


def feriados_do_mes(sb: Supa, hoje: date) -> set:
    """Dias marcados como "não conta" no calendário do ✏️ Editar metas."""
    l = sb.get("carteira_atacado_metas", f"select=vendedor_cod&mes=eq.{hoje:%Y-%m}&vendedor_cod=like.feriado_*")
    return {int(x["vendedor_cod"][8:]) for x in l if x["vendedor_cod"][8:].isdigit()}


def distribuir(sb: Supa, vendedores: dict, agora_pvh: datetime) -> int:
    hoje = agora_pvh.date()
    feriados = feriados_do_mes(sb, hoje)
    if not dia_util(hoje, feriados) or agora_pvh.hour < 6:
        print("📅 Distribuição: só nos dias úteis do calendário (✏️ Editar metas), a partir das 6h")
        return 0
    if sb.estado("distribuicao").get("dia") == hoje.isoformat():
        print(f"📅 Distribuição de {hoje:%d/%m/%Y} já feita")
        return 0
    todos = sb.get("carteira_atacado", "select=cod_cliente,vendedor_cod,status,agendado_para,dist_dia,ult_mov,na_carteira,cont,ult_compra,grupo_cod,"
                                     "retirado_de,fora_mes&na_carteira=is.true")
    print(f"📅 {dias_uteis_restantes(hoje, feriados)} dia(s) útil(eis) até o fim do mês (contando hoje)"
          + (f" · dias que não contam: {', '.join(map(str, sorted(feriados)))}" if feriados else ""))
    total, hist, m0 = 0, [], hoje.replace(day=1).isoformat()
    for cod_v, nome in vendedores.items():
        meus = [c for c in todos if c["vendedor_cod"] == cod_v]
        des, dist = escolher_dia(meus, hoje, feriados)
        u = unidades(meus)
        fora = sum(1 for c in u if (c.get("fora_mes") or "") >= m0 and (c.get("dist_dia") or "") < m0)
        faltam = sum(1 for c in u if (c.get("dist_dia") or "") < m0 and (c.get("fora_mes") or "") < m0)
        print(f"📥 {nome} ({cod_v}): {len(u)} na carteira · {faltam} ainda não passaram no mês"
              + (f" · {fora} com orçamento do vendedor no mês (fora das tarefas)" if fora else "")
              + f" · entraram {len(des) + len(dist)} ({len(des)} desafio do dia)")
        for tipo, lista in (("desafio", des), ("distribuicao", dist)):
            cods = sorted(c["cod_cliente"] for c in lista)
            for i in range(0, len(cods), 200):
                sb.mudar("carteira_atacado", f"cod_cliente=in.({','.join(map(str, cods[i:i + 200]))})",
                         {"dist_dia": hoje.isoformat(), "status": "pendente", "agendado_para": None, "dist_tipo": tipo})
            hist += [{"cod_cliente": c, "por_nome": "🤖 Sistema (distribuição)", "tipo": "distribuicao", "status": "pendente",
                      "texto": f"📥 Entrou na lista de {hoje:%d/%m/%Y}" + (" · Desafio do dia" if tipo == "desafio" else "")} for c in cods]
            total += len(cods)
    sb.inserir("carteira_atacado_hist", hist)
    sb.guardar("distribuicao", {"dia": hoje.isoformat(), "clientes": total})
    print(f"✅ Distribuição de {hoje:%d/%m/%Y}: {total} clientes")
    return total


N_DESAFIO = 2   # TI, 31/12/2026: Desafio do Dia = 2 clientes por vendedor (antes 3), no topo da carteira


def fila_desafio(meus: list, orc: dict) -> list:
    """A fila dos 🎯 Desafios do Dia (TI, 31/12/2026): sem orçamento em 30 dias primeiro, do Cont. mais antigo para o mais novo (S/C antes de
    todos); depois o menor valor em orçamentos. orc = {cliente: valor em 30 dias}, só de quem tem; o grupo soma as empresas dele."""
    soma = {}
    for c in meus:
        if c["cod_cliente"] in orc:
            u = c.get("grupo_cod") or c["cod_cliente"]
            soma[u] = soma.get(u, 0) + orc[c["cod_cliente"]]
    return sorted(unidades(meus), key=lambda c: (soma.get(c["cod_cliente"], -1), c.get("cont") is not None, -(c.get("cont") or 0),
                                                 str(c.get("ult_compra") or ""), c["cod_cliente"]))


def escolher_desafio(fila: list, volta: str) -> tuple:
    """Rodízio: os próximos da fila que ainda não apareceram nesta volta (volta = dia em que ela começou). Faltou gente: a volta recomeça."""
    ja = lambda c: c.get("dist_tipo") == "desafio" and (c.get("dist_dia") or "") >= volta
    esc = [c for c in fila if not ja(c)][:N_DESAFIO]
    recomeca = len(esc) < min(N_DESAFIO, len(fila))
    if recomeca:
        esc += [c for c in fila if c not in esc][:N_DESAFIO - len(esc)]
    return esc, recomeca


def desafios_do_dia(sb: Supa, vendedores: dict, agora_pvh: datetime) -> int:
    """Escolhe os 2 de cada vendedor, 1 vez por dia útil. Grava só dist_dia e dist_tipo (não mexe em status nem no histórico)."""
    hoje = agora_pvh.date()
    if agora_pvh.hour < 6 or not dia_util(hoje, feriados_do_mes(sb, hoje)) or not sb.estado("compras").get("vendedor3"):
        return 0
    todos = sb.get("carteira_atacado", "select=cod_cliente,vendedor_cod,na_carteira,cont,ult_compra,grupo_cod,retirado_de,dist_dia,dist_tipo"
                                       "&na_carteira=is.true&order=cod_cliente")
    fazer = [v for v in vendedores if not any(c["vendedor_cod"] == v and c.get("dist_tipo") == "desafio" and c.get("dist_dia") == hoje.isoformat()
                                              for c in todos)]
    if not fazer:
        return 0
    orc = {}
    for o in sb.get("carteira_atacado_orcamentos", f"select=numero,cod_cliente,valor&dia=gt.{hoje - timedelta(days=30)}&dia=lte.{hoje}&order=numero"):
        orc[o["cod_cliente"]] = orc.get(o["cod_cliente"], 0) + (numero(o.get("valor")) or 0)
    voltas, total = dict(sb.estado("desafio").get("voltas") or {}), 0
    for v in fazer:
        fila = fila_desafio([c for c in todos if c["vendedor_cod"] == v], orc)
        esc, recomeca = escolher_desafio(fila, voltas.get(v) or "")
        if not esc:
            continue
        if recomeca or not voltas.get(v):
            voltas[v] = hoje.isoformat()
        sb.mudar("carteira_atacado", f"cod_cliente=in.({','.join(str(c['cod_cliente']) for c in esc)})",
                 {"dist_dia": hoje.isoformat(), "dist_tipo": "desafio"})
        total += len(esc)
    sb.guardar("desafio", {"dia": hoje.isoformat(), "voltas": voltas})
    print(f"🎯 Desafios do Dia de {hoje:%d/%m/%Y}: {total} clientes para {len(fazer)} vendedores", flush=True)
    return total


def _instante(v):
    """Texto de data e hora (com fuso) → datetime para comparar; vazio = o começo dos tempos."""
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")) if v else datetime.min.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)


PRAZO_RETIRAR = 2 * 24 * 3600   # TI, 22/12/2026: 2 dias para o supervisor tirar no Movere depois de confirmar o pedido


def conferir_retiradas(sb: Supa) -> int:
    """Tirar da carteira: depois que o supervisor conclui, confere na leitura do cadastro do Movere se o cliente saiu mesmo
    da carteira do vendedor. O cliente SÓ sai da lista pela leitura do cadastro (TI, 22/12/2026), nunca pelo Concluir. Saiu (outro Vendedor 1 ou fora do Atacado) → ok. Lido de novo e ainda com o vendedor → "nao_saiu"
    (o supervisor vê o aviso na tela). Só contagens no registro."""
    pedidos = sb.get("carteira_atacado_retiradas", "select=id,cod_cliente,vendedor_cod,resp_em,prazo_desde,movere"
                                                 "&situacao=eq.concluido&or=(movere.is.null,movere.eq.nao_saiu)")
    if not pedidos:
        return 0
    cods = sorted({p["cod_cliente"] for p in pedidos})
    linhas = {}
    for i in range(0, len(cods), 200):
        for c in sb.get("carteira_atacado", f"select=cod_cliente,vendedor_cod,na_carteira,retirado_de&cod_cliente=in.({','.join(map(str, cods[i:i + 200]))})"):
            linhas[c["cod_cliente"]] = c
    agora, ok, nao, hist = datetime.now(timezone.utc).isoformat(), 0, 0, []
    volta = sb.estado("varredura").get("fim_ini_em") or ""      # começo da última volta COMPLETA do cadastro
    for p in pedidos:
        c = linhas.get(p["cod_cliente"])
        if not c or not c.get("na_carteira") or c.get("vendedor_cod") != p["vendedor_cod"]:
            ok += 1
            sb.mudar("carteira_atacado_retiradas", f"id=eq.{p['id']}", {"movere": "ok", "movere_em": agora})
            if c and c.get("retirado_de") == p["vendedor_cod"]:
                sb.mudar("carteira_atacado", f"cod_cliente=eq.{p['cod_cliente']}", {"retirado_de": None})
            hist.append({"cod_cliente": p["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "retirada",
                         "texto": "Conferido no Movere: saiu da carteira do vendedor"})
        elif p.get("movere") is None and _instante(volta) > _instante(p.get("prazo_desde") or p.get("resp_em")) \
                and (_instante(agora) - _instante(p.get("prazo_desde") or p.get("resp_em"))).total_seconds() >= PRAZO_RETIRAR:
            # TI, 22/12/2026: 2 dias depois da confirmação do supervisor (ou do "Continuar") e o cadastro lido de novo: ainda com o vendedor
            nao += 1
            sb.mudar("carteira_atacado_retiradas", f"id=eq.{p['id']}", {"movere": "nao_saiu", "movere_em": agora})
    sb.inserir("carteira_atacado_hist", hist)
    if ok or nao:
        print(f"🚪 Tirar da carteira: {ok} conferido(s) no Movere · {nao} ainda com o vendedor no Movere (aviso para o supervisor)")
    return ok + nao


def sumiram_da_api(sb: Supa, ja: dict, vistos: set, vendedores: dict, ler718=None) -> int:
    """Fim de uma volta completa do cadastro (TI, 24/12/2026): a API e a rotina 718 de cada vendedor do Atacado precisam concordar.
      · a API não mostra mais o cliente com o vendedor E ele não está na 718 do vendedor → sai da carteira (na_carteira = false),
        sem perguntar. O histórico fica (é pelo código do cliente): se ele for para outro vendedor do Atacado, a API devolve com esse
        vendedor e ele aparece para essa pessoa com o histórico;
      · a API não mostra, mas ainda está na 718 → NÃO sai e vira aviso 'sem_api' (carteira_atacado_alerta_718);
      · a API mostra com o vendedor, mas ele não está na 718 desse vendedor → aviso 'sem_718';
      · a 718 do vendedor falhou → não mexe nos clientes dele (confere de novo na próxima volta).
    Os avisos aparecem só para os supervisores do Atacado e o admin. Aviso que se resolveu é apagado."""
    cand = sorted(c for c, x in ja.items() if c > 0 and x.get("na_carteira") and c not in vistos)
    avisos = {int(a["cod_cliente"]): a for a in sb.get("carteira_atacado_alerta_718", "select=cod_cliente,vendedor_cod,tipo")}
    antes = {c: a.get("tipo") for c, a in avisos.items()}
    vends = sorted(str(v) for v in vendedores)
    try:
        membros = (ler718 or membros_718)(vends)
    except Exception as e:
        print(f"   ⚠️ rotina 718 não abriu ({type(e).__name__}); ninguém sai nesta volta")
        membros = {}
    sairam, alertas, sem_718 = [], {}, 0
    for c in cand:
        m = membros.get(str(ja[c].get("vendedor_cod")))
        if m is None:
            sem_718 += 1
        elif c in m:
            alertas[c] = "sem_api"
        else:
            sairam.append(c)
    na_api_fora = 0
    for c in sorted(vistos):
        x = ja.get(c) or {}
        if c > 0 and x.get("na_carteira"):
            m = membros.get(str(x.get("vendedor_cod")))
            if m is not None and c not in m:
                alertas[c] = "sem_718"
                na_api_fora += 1
    for k in range(0, len(sairam), 200):
        sb.mudar("carteira_atacado", f"cod_cliente=in.({','.join(map(str, sairam[k:k + 200]))})", {"na_carteira": False})
    sb.inserir("carteira_atacado_hist", [{"cod_cliente": c, "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                        "texto": "Saiu da carteira de " + str(vendedores.get(ja[c].get("vendedor_cod"), ja[c].get("vendedor_cod")))
                                                 + ": a API do Movere não mostra mais o cliente com um vendedor do Atacado no Vendedor 1"
                                                 + " e ele não está mais na carteira do vendedor no Movere (rotina 718)"}
                                       for c in sairam])
    for c in sairam:
        ja[c]["na_carteira"] = False
    agora = datetime.now(timezone.utc).isoformat()

    def linha(c, novo):
        ln = {"cod_cliente": c, "vendedor_cod": ja[c].get("vendedor_cod"), "cliente_nome": ja[c].get("nome"), "visto_em": agora, "tipo": alertas[c]}
        if novo:
            ln["ok_em"] = None      # aviso novo ou que mudou de situação: aparece de novo mesmo se tinha OK
        return ln
    mudou = [c for c in alertas if c in antes and (antes[c] != alertas[c] or str(avisos[c].get("vendedor_cod")) != str(ja[c].get("vendedor_cod")))]
    sb.upsert("carteira_atacado_alerta_718", [linha(c, False) for c in alertas if c not in mudou], "cod_cliente")
    sb.upsert("carteira_atacado_alerta_718", [linha(c, True) for c in mudou], "cod_cliente")
    # resolvido = não é mais aviso; se a 718 do vendedor falhou nesta volta, o aviso antigo fica
    resolvidos = sorted(a for a in avisos if a not in alertas and (
        not (ja.get(a) or {}).get("na_carteira") or membros.get(str((ja.get(a) or {}).get("vendedor_cod"))) is not None))
    for k in range(0, len(resolvidos), 200):
        sb.apagar("carteira_atacado_alerta_718", f"cod_cliente=in.({','.join(map(str, resolvidos[k:k + 200]))})")
    print(f"🔎 Conferência API × 718 ({len(membros)} de {len(vends)} vendedores com a 718): {len(cand)} cliente(s) que a API não mostrou"
          f" · {len(sairam)} saíram (também não estão na 718) · {len(cand) - len(sairam) - sem_718} ainda na 718 (aviso)"
          f" · {na_api_fora} na API mas fora da 718 (aviso) · {sem_718} sem a 718 (confere na próxima volta)")
    return len(sairam)


def varrer(cli, tok, sb: Supa, vendedores: dict, minutos: float) -> bool:
    """Lê o cadastro de onde parou. Devolve True se ainda falta (1ª leitura não terminou)."""
    est = sb.estado("varredura") or {}
    pagina, ciclo, completa = int(est.get("pagina") or 1), int(est.get("ciclo") or 1), bool(est.get("completa"))
    # Tirar da carteira: quando começou a volta atual (ini_em) e a última volta COMPLETA (fim_ini_em, fim_em).
    # Uma volta que começou depois que o supervisor concluiu o pedido leu com certeza o cadastro do cliente.
    agora0 = datetime.now(timezone.utc).isoformat()
    marcas = {"ini_em": est.get("ini_em") or (agora0 if pagina == 1 else None),
              "fim_ini_em": est.get("fim_ini_em"), "fim_em": est.get("fim_em")}
    ja = {c["cod_cliente"]: c for c in sb.get("carteira_atacado", "select=cod_cliente,vendedor_cod,na_carteira,nome")}
    try:
        sb.get("carteira_atacado", "select=tabela_preco&cod_cliente=eq.0")
        com_tabela = True
    except httpx.HTTPStatusError:
        com_tabela = False
        print("⚠️ Sem a tabela de preço dos clientes: rodou o SQL 114?")
    # TI, 24/12/2026: quem a API devolveu nesta volta com um vendedor do Atacado no Vendedor 1. No fim da volta, cliente da
    # carteira que NÃO apareceu = saiu da carteira (a API deixa de devolver o cliente que vai para um vendedor que não
    # acompanhamos). Só vale a volta lida desde a página 1 com a lista guardada (vistos_ok).
    if pagina == 1:
        vistos, vistos_ok = set(), True
    else:
        vistos, vistos_ok = {int(x) for x in (est.get("vistos") or [])}, bool(est.get("vistos_ok"))
    print(f"📚 Cadastro de clientes: continuo da página {pagina} (volta {ciclo}; 1ª leitura {'completa' if completa else 'em andamento'}) · {len(ja)} já na carteira")
    agora = datetime.now(timezone.utc).isoformat()
    cods_v, t0, lidos, achados, saiu, mudou, fim, sumiu = set(vendedores), time.time(), 0, 0, 0, 0, False, 0

    def pag(p):
        return ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": p, "somenteModificados": "false"}))
    with ThreadPoolExecutor(AO_MESMO_TEMPO) as ex:
        while time.time() - t0 < minutos * 60:
            paginas = list(range(pagina, pagina + AO_MESMO_TEMPO))
            try:
                lotes = list(ex.map(pag, paginas))
            except Exception as e:      # página que falhou: a próxima rodada continua dela (não pula clientes)
                print(f"⚠️ API: {type(e).__name__} perto da página {pagina}; continuo daqui na próxima rodada")
                break
            linhas, hist, sairam = [], [], []
            for lote in lotes:
                for c in lote:
                    lidos += 1
                    ln = linha_cliente(c, cods_v, agora)
                    cod = c.get("codigoCliente")
                    antes = ja.get(int(cod)) if str(cod or "").isdigit() else None
                    if ln:
                        if not com_tabela:
                            ln.pop("tabela_preco")
                        linhas.append(ln)
                        vistos.add(ln["cod_cliente"])
                        if antes and antes.get("na_carteira") and antes["vendedor_cod"] != ln["vendedor_cod"]:
                            mudou += 1
                            hist.append({"cod_cliente": ln["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                         "texto": f"Vendedor 1 mudou: {vendedores.get(antes['vendedor_cod'], antes['vendedor_cod'])} → {vendedores[ln['vendedor_cod']]}"})
                        elif antes and not antes.get("na_carteira"):
                            hist.append({"cod_cliente": ln["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                         "texto": f"Voltou para a carteira ({vendedores[ln['vendedor_cod']]} no Vendedor 1)"})
                        ja[ln["cod_cliente"]] = {"cod_cliente": ln["cod_cliente"], "vendedor_cod": ln["vendedor_cod"], "na_carteira": True,
                                                 "nome": ln.get("nome")}
                    elif antes and antes.get("na_carteira"):
                        sairam.append(antes["cod_cliente"])
                        hist.append({"cod_cliente": antes["cod_cliente"], "por_nome": "🤖 Sistema (Movere)", "tipo": "vendedor",
                                     "texto": "Saiu da carteira: o Vendedor 1 no cadastro do Movere não é mais do Atacado"})
                        antes["na_carteira"] = False
            achados += len(linhas)
            saiu += len(sairam)
            sb.upsert("carteira_atacado", linhas, "cod_cliente")
            if sairam:
                sb.mudar("carteira_atacado", f"cod_cliente=in.({','.join(map(str, sairam))})", {"na_carteira": False})
            sb.inserir("carteira_atacado_hist", hist)
            vazias = [p for p, l in zip(paginas, lotes) if not l]
            if vazias and all(not l for l in lotes[paginas.index(vazias[0]):]):
                fim = True
                if vistos_ok:
                    sumiu += sumiram_da_api(sb, ja, vistos, vendedores)
                pagina, ciclo, completa = 1, ciclo + 1, True
                marcas = {"ini_em": None, "fim_ini_em": marcas["ini_em"], "fim_em": agora}
                sb.guardar("varredura", {"pagina": 1, "ciclo": ciclo, "completa": True, **marcas, "vistos": [], "vistos_ok": True})
                break
            pagina += AO_MESMO_TEMPO
            sb.guardar("varredura", {"pagina": pagina, "ciclo": ciclo, "completa": completa, **marcas,
                                     "vistos": sorted(vistos), "vistos_ok": vistos_ok})
            print(f"   ⏱️ página {pagina - 1}: {lidos} clientes lidos, {achados} da carteira em {time.time() - t0:.0f}s", flush=True)
    print(f"📚 Nesta rodada: {lidos} clientes lidos · {achados} da carteira gravados · {mudou} mudaram de vendedor · {saiu} saíram"
          + (f" · {sumiu} saíram (a API não devolveu mais com vendedor do Atacado)" if sumiu else "")
          + (f" · ✅ cheguei ao fim do cadastro (volta {ciclo - 1} completa)" if fim else f" · parei na página {pagina}"))
    varrer.terminou = fim
    return not completa


varrer.terminou = False


def hora_da_conferencia(agora_pvh: datetime, est: dict) -> bool:
    """A conferência dos clientes (cadastro inteiro: Vendedor 1 + rotina 718) é 1x por dia, DEPOIS da conferência do Truck, que usa o
    mesmo login do Movere e leva 3 a 4 h: seg–sex a partir das 23h, sáb a partir das 17h. Domingo não tem."""
    dow = agora_pvh.weekday()
    if dow == 6 or est.get("dia") == agora_pvh.date().isoformat():
        return False
    return agora_pvh.hour >= (17 if dow == 5 else 23)


def truck_lendo(estados: dict, agora_pvh: datetime) -> bool:
    """A conferência da noite da Carteira Truck ainda está lendo o cadastro? (só olha o estado do robô dela, nunca muda nada)."""
    conf, var = estados.get("conferencia") or {}, estados.get("varredura") or {}
    return conf.get("dia") == agora_pvh.date().isoformat() and int(var.get("pagina") or 1) != 1


def esperar_truck(sb: "Supa", agora_pvh: datetime, limite_min: float = 25, dormir=time.sleep):
    """Espera a conferência do Truck terminar (até 25 min); passou disso, segue assim mesmo."""
    t0 = time.time()
    while time.time() - t0 < limite_min * 60:
        try:
            est = {r["chave"]: r["valor"] for r in sb.get("carteira_truck_estado", "select=chave,valor&chave=in.(conferencia,varredura)")}
        except Exception:
            return
        if not truck_lendo(est, agora_pvh):
            return
        print("⏳ A conferência do Truck ainda está lendo o cadastro: espero 5 min", flush=True)
        dormir(300)


def recomecar_volta(sb: Supa):
    """A conferência da noite lê o cadastro desde a página 1 (assim vale a regra de quem sumiu da API)."""
    est = sb.estado("varredura") or {}
    if int(est.get("pagina") or 1) != 1:
        sb.guardar("varredura", {**est, "pagina": 1, "ini_em": None, "vistos": [], "vistos_ok": True})


def nomes_lojas(cli, tok) -> dict:
    """{código do estabelecimento: nome} de todas as lojas ativas."""
    nomes = {}
    for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos")):
        if x.get("codigoEstabelecimento") is not None and x.get("ativo") is not False:
            nomes[str(x.get("codigoEstabelecimento"))] = str(x.get("nomeFantasia") or x.get("nome") or x.get("razaoSocial") or "").strip()
    return nomes


def lojas_dos_vendedores(cli, tok, sb: Supa, vendedores: dict, nomes: dict):
    """Loja de cada vendedor do Atacado (/api/Vendedores → /api/Estabelecimentos), para a coluna Loja do supervisor."""
    try:
        linhas = []
        for p in range(1, 30):
            lote = ma._lista(ma._get(cli, tok, "/api/Vendedores", {"pagina": p, "somenteModificados": "false"}))
            for v in lote:
                cod = str(v.get("codigo"))
                if cod in vendedores:
                    linhas.append({"cod": cod, "loja": nomes.get(str(v.get("loja"))) or str(v.get("loja") or "") or None,
                                   "atualizado_em": datetime.now(timezone.utc).isoformat()})
            if not lote:
                break
        for l in linhas:   # PATCH (o upsert com só cod+loja esbarrava no "nome" obrigatório)
            sb.mudar("carteira_atacado_vendedores", f"cod=eq.{l['cod']}", {"loja": l["loja"], "atualizado_em": l["atualizado_em"]})
        print("🏪 Lojas dos vendedores: " + ", ".join(sorted({f"{vendedores[l['cod']]} = {l['loja']}" for l in linhas})))
    except Exception as e:
        print(f"⚠️ Não li as lojas dos vendedores ({type(e).__name__} {str(e)[:80]}); sigo sem")


# ------------------------------- Etapa 2: compras e orçamentos -------------------------------
RX_MEDIDAS = (re.compile(r"(\d{3})\s*/\s*(\d{2,3})\s*Z?R\s*-?\s*(\d{2}(?:[.,]5)?)\b", re.I),     # 295/80R22.5 · 215/75R17,5
              re.compile(r"\b(\d{1,2})[.,]?(00)\s*[-R]\s*(\d{2})\b", re.I),                    # 11.00R22 · 1000R20 · 9.00-20
              re.compile(r"\b(\d{2})[.,](5)\s*[-]\s*(\d{2})\b", re.I))                         # 12.5-80 (agrícola)


def medida(desc: str) -> str:
    """Medida do pneu no nome do produto, num formato só (295/80R22.5, 11.00R22, 12.5-80). Sem medida → ''."""
    d = str(desc or "").upper()
    m = RX_MEDIDAS[0].search(d)
    if m:
        return f"{m.group(1)}/{m.group(2)}R{m.group(3).replace(',', '.')}"
    m = RX_MEDIDAS[1].search(d)
    if m and "PNEU" in d or (m and re.search(r"\bR\b|R\d", d[m.start():m.end()])):
        return f"{int(m.group(1))}.00R{m.group(3)}"
    m = RX_MEDIDAS[2].search(d)
    if m and "PNEU" in d:
        return f"{m.group(1)}.5-{m.group(3)}"
    return ""


def _cod_cliente(bloco: dict):
    cl = bloco.get("Cliente") or bloco.get("cliente") or {}
    v = str(cl.get("idclifor") or "").strip()
    return int(v) if v.isdigit() else None


# Famílias de pneu do cadastro do Movere (carro, caminhonete, caminhão, agrícola). Câmara e protetor ficam nelas, mas não são pneu.
FAMILIAS_PNEU = {"1", "17", "30", "31", "32", "33", "34", "35", "36"}
RX_NAO_PNEU = re.compile(r"\s*(CAMARA|CÂMARA|PROTETOR|BICO|VALVULA|VÁLVULA|FLAP)", re.I)


def cadastro_pneus(cli, tok, sb: Supa, hoje: date) -> tuple:
    """TI, 31/12/2026: {código do item: nome} de TODOS os pneus do cadastro (carro e caminhão). Na nota, o Movere troca o nome de muitos
    pneus por um texto fiscal ("II E IPI EM GM"), então a quantidade de pneus não pode depender do nome da nota. Lido 1 vez por dia.
    Devolve (cadastro, lido agora)."""
    est = sb.estado("pneus")
    guardado = est.get("itens") or {}
    if guardado and est.get("dia") == hoje.isoformat():
        return guardado, False

    def pagina(p):
        for _ in range(3):
            try:
                return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception:
                time.sleep(5)
        raise RuntimeError(f"página {p}")
    t0, out, p = time.time(), {}, 1
    try:
        with ThreadPoolExecutor(8) as ex:
            while p < 3000:
                lotes = list(ex.map(pagina, range(p, p + 8)))
                for x in (x for l in lotes for x in l):
                    nome = str(x.get("descricao") or "").strip()[:120]
                    if str(x.get("codigoFamiliaDeItens")) in FAMILIAS_PNEU and x.get("codigoItem") is not None and nome and not RX_NAO_PNEU.match(nome):
                        out[str(x["codigoItem"])] = nome
                if any(not l for l in lotes):
                    break
                p += 8
    except Exception as e:
        print(f"⚠️ Cadastro dos pneus: {type(e).__name__}; uso o guardado ({len(guardado)})")
        return guardado, False
    if not out or len(out) < 0.9 * len(guardado):
        print(f"⚠️ Cadastro dos pneus veio pequeno ({len(out)} × {len(guardado)}): uso o guardado")
        return guardado, False
    print(f"🛞 Cadastro dos pneus: {len(out)} itens lidos em {time.time() - t0:.0f}s")
    sb.guardar("pneus", {"dia": hoje.isoformat(), "itens": out})
    return out, True


def marcar_pneus(itens: list, pneus: dict) -> bool:
    """Põe o nome do cadastro e p = pneu nos itens da compra, pelo código. Devolve True se mudou algum."""
    mudou = False
    for i in itens or []:
        nome = pneus.get(str(i.get("c") or ""))
        if nome and (i.get("d") != nome or not i.get("p")):
            i.update(d=nome, m=medida(nome), p=True)
            mudou = True
    return mudou


def arrumar_compras(sb: Supa, pneus: dict) -> int:
    """Passa o cadastro nas compras já guardadas (1 vez por dia, quando o cadastro é lido)."""
    linhas = sb.get("carteira_atacado_compras", "select=loja,nota,loja_nome,cod_cliente,dia,valor,vendedor_cod,itens&order=loja,nota")
    muda = [ln for ln in linhas if marcar_pneus(ln.get("itens"), pneus)]
    sb.upsert("carteira_atacado_compras", muda, "loja,nota")
    print(f"🛞 Pneus das compras pelo cadastro: {len(muda)} de {len(linhas)} compras acertadas")
    return len(muda)


def compra_de(x: dict, carteira: set, nomes: dict = None):
    """Nota da API → linha de carteira_atacado_compras (só VENDA, não cancelada, de cliente da carteira)."""
    nf = x.get("NF") or x.get("nf") or x
    if ma.tipo_nota(nf) != "venda":
        return None
    cod = _cod_cliente(nf)
    if cod not in carteira:
        return None
    dia = ma._dia(nf.get("dtaemissao"))
    cm = nf.get("Comercial") or {}
    numero_nf = str(nf.get("idnotafiscal") or "").strip()
    if not dia or not numero_nf:
        return None
    itens = []
    for p in nf.get("Produtos") or nf.get("produtos") or []:
        q = numero(p.get("quantidade")) or 0
        if q <= 0:
            continue
        desc = str(p.get("descricao") or "").strip()[:120]
        itens.append({"c": str(p.get("codigo") or ""), "d": desc, "m": medida(desc), "q": q,
                      "t": round(numero(p.get("valortotalitem")) or 0, 2)})
    loja = str(x.get("_loja") or (nf.get("Emissor") or {}).get("idestab") or "")
    return {"loja": loja, "loja_nome": (nomes or {}).get(loja) or loja, "nota": numero_nf, "cod_cliente": cod,
            "dia": dia.isoformat(), "valor": round(numero(nf.get("valortotalnota")) or numero(cm.get("valortotalnota")) or 0, 2),
            "vendedor_cod": str(cm.get("idvendedor") or "").strip() or None,   # faturamento do cliente só do dono
            "itens": itens}


def orcamento_de(o: dict, carteira: set, nomes: dict):
    """Cotação aberta (ConsultaOrcamentos status 5) → linha de carteira_atacado_orcamentos (sem o custo)."""
    cod = _cod_cliente(o)
    num = str(o.get("idcotacao") or "").strip()
    if cod not in carteira or not num:
        return None
    loja = str(o.get("_loja") or (o.get("emissor") or {}).get("idestab") or "")
    criado = str(o.get("dtcriacaocotacao") or "")
    dia = ma._dia(criado)
    itens = []
    for p in o.get("produtos") or []:
        q = numero(p.get("quantidade")) or 0
        if q <= 0:
            continue
        itens.append({"c": str(p.get("codigo") or ""), "d": str(p.get("descricao") or "").strip()[:120],
                      "f": str(p.get("codFabricacao") or "").strip()[:40], "q": q,
                      "u": round(numero(p.get("precotabela")) or 0, 2), "p": round(numero(p.get("precounitario")) or 0, 2),
                      "t": round(numero(p.get("valortotalitem")) or 0, 2)})
    cm = o.get("comercial") or {}
    em = None
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})", criado)
    if m:
        em = f"{m.group(1)}T{m.group(2)}:00-04:00"
    return {"numero": num, "cod_cliente": cod, "loja": loja, "loja_nome": nomes.get(loja) or loja,
            "dia": dia.isoformat() if dia else None, "criado_em": em, "valor": round(numero(o.get("valortotalorcamento")) or 0, 2),
            "situacao": "aberto", "vendedor": str(cm.get("nomevendedor") or "").strip()[:80] or None,
            "vendedor_cod": digitos(cm.get("idvendedor")) or None, "pagamento": None,
            "itens": itens, "atualizado_em": datetime.now(timezone.utc).isoformat()}


# Cotação avulsa (TI, 18/12/2026): orçamento que um vendedor do Atacado abriu SEM o cadastro da empresa (sem código de cliente,
# código 0/1 ou "consumidor final"). Não entra na carteira de ninguém; vira só uma contagem por vendedor e dia. Nada de cliente é guardado.
AVULSO_NOMES = ("CONSUMIDOR", "NAO INFORMADO", "NAO IDENTIFICADO", "AVULS")


def _sem_acento(t) -> str:
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").upper().strip()


def sem_cadastro(o: dict) -> bool:
    cl = o.get("cliente") or o.get("Cliente") or {}
    v = digitos(cl.get("idclifor"))
    if not v or int(v) <= 1:
        return True
    nome = _sem_acento(" ".join(str(cl.get(k) or "") for k in ("razaosocial", "nome", "nomefantasia")))
    return any(x in nome for x in AVULSO_NOMES)


def vendedor_atacado(o: dict, por_cod: dict, por_nome: dict):
    """Código do vendedor do Atacado que fez a cotação (pelo código; senão pelo nome completo). None = não é do Atacado."""
    cm = o.get("comercial") or {}
    cod = digitos(cm.get("idvendedor"))
    if cod in por_cod:
        return cod
    return por_nome.get(_sem_acento(cm.get("nomevendedor")))


def avulsa_de(o: dict, por_cod: dict, por_nome: dict, nomes: dict):
    num = str(o.get("idcotacao") or "").strip()
    if not num or not sem_cadastro(o):
        return None
    vc = vendedor_atacado(o, por_cod, por_nome)
    if not vc:
        return None
    criado = str(o.get("dtcriacaocotacao") or "")
    dia = ma._dia(criado)
    if not dia:
        return None
    loja = str(o.get("_loja") or (o.get("emissor") or {}).get("idestab") or "")
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})", criado)
    return {"numero": num, "vendedor_cod": vc, "loja": loja, "loja_nome": nomes.get(loja) or loja, "dia": dia.isoformat(),
            "criado_em": f"{m.group(1)}T{m.group(2)}:00-04:00" if m else None,
            "valor": round(numero(o.get("valortotalorcamento")) or 0, 2), "atualizado_em": datetime.now(timezone.utc).isoformat()}


def gravar_avulsas(sb: Supa, abertas: list, nomes: dict, hoje: date, ini: date = None, fechadas: set = ()):
    """Conta as cotações avulsas dos vendedores do Atacado. A que virou O.S. (fechadas) ou sumiu da lista de cotações abertas do período
    lido (ini) fica aberta = false."""
    vend = sb.get("carteira_atacado_vendedores", "select=cod,nome&ativo=is.true")
    por_cod = {digitos(v["cod"]): v["cod"] for v in vend}
    por_nome = {_sem_acento(v["nome"]): v["cod"] for v in vend}
    linhas = {}
    for o in abertas:
        ln = avulsa_de(o, por_cod, por_nome, nomes)
        if ln:
            ln["aberta"] = True
            linhas[ln["numero"]] = ln
    sb.upsert("carteira_atacado_avulsas", list(linhas.values()), "numero")
    fechar = set(fechadas) - set(linhas)
    if ini:   # estava aberta no período lido e não veio mais: virou O.S. (ou foi apagada)
        antes = sb.get("carteira_atacado_avulsas", f"select=numero&aberta=is.true&dia=gte.{ini.isoformat()}")
        fechar |= {a["numero"] for a in antes} - set(linhas)
    fechar = sorted(fechar)
    for k in range(0, len(fechar), 200):
        sb.mudar("carteira_atacado_avulsas", f"aberta=is.true&numero=in.({','.join(fechar[k:k + 200])})",
                 {"aberta": False, "atualizado_em": datetime.now(timezone.utc).isoformat()})
    if not sb.dry:
        sb.cli.delete(f"{SUPABASE_URL}/rest/v1/carteira_atacado_avulsas?dia=lt.{(hoje - timedelta(days=40)).isoformat()}",
                      headers={**_h(sb.chave), "Prefer": "return=minimal"})
    de_hoje = sum(1 for x in linhas.values() if x["dia"] == hoje.isoformat())
    print(f"📝 Cotações avulsas (sem o cadastro da empresa) dos vendedores do Atacado: {len(linhas)} abertas lidas · {de_hoje} de hoje"
          + f" · {len(fechar)} conferidas como fechadas", flush=True)


def por_marca(sb: Supa, orcs: list):
    """Põe a marca (b) nos itens dos orçamentos, pelo código do item na tabela precos_estoque."""
    cods = sorted({i["c"] for o in orcs for i in o["itens"] if i["c"] and "b" not in i})
    marcas = {}
    for k in range(0, len(cods), 150):
        try:
            for r in sb.get("precos_estoque", f"select=codigo_item,marca&marca=not.is.null&codigo_item=in.({','.join(cods[k:k + 150])})"):
                marcas.setdefault(r["codigo_item"], r["marca"])
        except Exception:
            return
    for o in orcs:
        for i in o["itens"]:
            if i["c"] in marcas:
                i["b"] = marcas[i["c"]]


def ler_compras(cli, tok, sb: Supa, carteira: set, nomes: dict, ini: date, fim: date, pneus: dict = None) -> int:
    t0 = time.time()
    brutas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, fim, lojas_=list(nomes), dias_por_parte=3, trabalhadores=8)
    linhas, canceladas = {}, set()
    for x in brutas:
        ln = compra_de(x, carteira, nomes)
        if ln:
            marcar_pneus(ln["itens"], pneus or {})
            linhas[(ln["loja"], ln["nota"])] = ln
        else:
            nf = x.get("NF") or x.get("nf") or x
            num = str(nf.get("idnotafiscal") or "").strip()
            if num and ma.cancelada(nf):
                canceladas.add((str(x.get("_loja") or ""), num))
    sb.upsert("carteira_atacado_compras", list(linhas.values()), "loja,nota")
    tirar_canceladas(sb, "carteira_atacado_compras", canceladas - set(linhas))
    print(f"🛒 Compras de {ini:%d/%m/%Y} a {fim:%d/%m/%Y}: {len(brutas)} notas lidas · {len(linhas)} vendas de clientes da carteira"
          f" · {time.time() - t0:.0f}s", flush=True)
    return len(linhas)


def tirar_canceladas(sb: Supa, tabela: str, chaves: set) -> int:
    """TI, 23/12/2026: nota cancelada depois (vendeu dia 22, cancelou dia 23) = não teve a venda: sai da tabela."""
    if sb.dry or not chaves:
        return 0
    por_loja = {}
    for loja, nota in chaves:
        por_loja.setdefault(loja, []).append(nota)
    for loja, notas in por_loja.items():
        for k in range(0, len(notas), 200):
            sb.cli.delete(f"{SUPABASE_URL}/rest/v1/{tabela}?loja=eq.{loja}&nota=in.({','.join(notas[k:k + 200])})",
                          headers={**_h(sb.chave), "Prefer": "return=minimal"})
    return len(chaves)


def venda_do_vendedor(x: dict, vendedores: set, nomes: dict):
    """Nota da API → linha de carteira_atacado_vendas (TI, 23/12/2026): VENDA (+) ou DEVOLUÇÃO (−) emitida por um vendedor do Atacado,
    em qualquer loja e para qualquer cliente. Cancelada, remessa e transferência não contam. Nada de cliente."""
    nf = x.get("NF") or x.get("nf") or x
    tipo = ma.tipo_nota(nf)
    if tipo not in ("venda", "devolucao"):
        return None
    cm = nf.get("Comercial") or {}
    vend = str(cm.get("idvendedor") or "").strip()
    num = str(nf.get("idnotafiscal") or "").strip()
    dia = ma._dia(nf.get("dtaemissao"))
    if vend not in vendedores or not num or not dia:
        return None
    valor = abs(round(numero(nf.get("valortotalnota")) or numero(cm.get("valortotalnota")) or 0, 2))
    loja = str(x.get("_loja") or (nf.get("Emissor") or {}).get("idestab") or "")
    return {"loja": loja, "loja_nome": (nomes or {}).get(loja) or loja, "nota": num, "vendedor_cod": vend, "dia": dia.isoformat(),
            "tipo": tipo, "valor": valor if tipo == "venda" else -valor, "atualizado_em": datetime.now(timezone.utc).isoformat()}


def vendas_dos_vendedores(cli, tok, sb: Supa, vendedores: set, nomes: dict, hoje: date):
    """"💰 Faturamento no mês": relê o MÊS inteiro de todas as lojas em toda rodada e troca as notas do mês. O que
    não veio mais (cancelada, virou outra coisa) sai."""
    t0, ini = time.time(), hoje.replace(day=1)
    brutas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje, lojas_=list(nomes), dias_por_parte=3, trabalhadores=8)
    linhas = {}
    for x in brutas:
        ln = venda_do_vendedor(x, vendedores, nomes)
        if ln:
            linhas[(ln["loja"], ln["nota"])] = ln
    antes = {(a["loja"], a["nota"]) for a in sb.get("carteira_atacado_vendas", f"select=loja,nota&dia=gte.{ini.isoformat()}")}
    sb.upsert("carteira_atacado_vendas", list(linhas.values()), "loja,nota")
    saiu = tirar_canceladas(sb, "carteira_atacado_vendas", antes - set(linhas))
    v = sum(x["valor"] for x in linhas.values() if x["tipo"] == "venda")
    d = -sum(x["valor"] for x in linhas.values() if x["tipo"] == "devolucao")
    print(f"💰 Faturamento dos vendedores do Atacado ({ini:%m/%Y}): {len(linhas)} notas · vendas R$ {v:,.2f} − devoluções R$ {d:,.2f}"
          f" · {saiu} nota(s) que saíram (cancelada depois) · {time.time() - t0:.0f}s", flush=True)


def virar_mes(sb: Supa, hoje: date) -> int:
    """TI, 29/12/2026: na virada do mês TODOS os status voltam para "Pendente de contato", menos o Agendou (fica com a data até o vendedor
    dar o retorno). Fica como está quem teve o status mudado neste mês (pelo vendedor, no histórico de status ou de retorno)."""
    ini = hoje.replace(day=1).isoformat()
    cand = {r["cod_cliente"]: r.get("status") for r in sb.get("carteira_atacado", "select=cod_cliente,status&na_carteira=is.true&status=not.in.(pendente,agendou)")
            if r.get("status")}
    if not cand:
        return 0
    neste = {h["cod_cliente"] for h in sb.get("carteira_atacado_hist", f"select=cod_cliente&tipo=in.(status,retorno)&em=gte.{ini}T00:00:00-04:00")}
    voltar = sorted(set(cand) - neste)
    for k in range(0, len(voltar), 200):
        sb.mudar("carteira_atacado", f"status=not.in.(pendente,agendou)&cod_cliente=in.({','.join(map(str, voltar[k:k + 200]))})",
                 {"status": "pendente", "agendado_para": None, "motivo_perda": None})
    nome = {"orcamento": "Orçamento enviado", "sem_interesse": "Cliente não tem interesse agora", "sem_contato": "Não consegui contato",
            "comprou": "Positivado", "perdido": "Venda perdida", "aguardando_wa": "Aguardando retorno do WhatsApp", "retornar": "Retornar depois"}
    sb.inserir("carteira_atacado_hist", [{"cod_cliente": c, "por_nome": "🤖 Sistema", "tipo": "status", "status": "pendente",
                                        "texto": f"📅 Virou o mês: o status {nome.get(cand[c], cand[c])} volta para Pendente de contato"} for c in voltar])
    if voltar:
        print(f"📅 Virou o mês: {len(voltar)} cliente(s) voltaram para Pendente de contato (o Agendou fica)", flush=True)
    return len(voltar)


def compras(cli, tok, sb: Supa, carteira: set, nomes: dict, hoje: date, minutos: float) -> bool:
    """Últimos dias em toda rodada + 1 mês para trás por rodada (até 12 meses). Devolve True quando os 12 meses já foram lidos."""
    est = sb.estado("compras") or {}
    pneus, lido_agora = cadastro_pneus(cli, tok, sb, hoje)
    # 1 vez só, relê os 3 meses das colunas do faturamento do cliente para gravar o vendedor de cada nota
    if not est.get("vendedor3"):
        m0 = hoje.replace(day=1)
        ini3 = (m0 - timedelta(days=1)).replace(day=1)
        ini3 = (ini3 - timedelta(days=1)).replace(day=1)
        ler_compras(cli, tok, sb, carteira, nomes, ini3, hoje, pneus)
        est.update(vendedor3=hoje.isoformat(), ate=hoje.isoformat(), desde=min(est.get("desde") or ini3.isoformat(), ini3.isoformat()))
        sb.guardar("compras", est)
    recente = date.fromisoformat(est["ate"]) - timedelta(days=2) if est.get("ate") else hoje - timedelta(days=3)
    ler_compras(cli, tok, sb, carteira, nomes, max(recente, hoje - timedelta(days=10)), hoje, pneus)
    alvo = date(hoje.year - 1, hoje.month, 1)
    desde = date.fromisoformat(est["desde"]) if est.get("desde") else hoje - timedelta(days=3)
    t0 = time.time()
    while desde > alvo and time.time() - t0 < minutos * 60:
        ini = max(alvo, (desde - timedelta(days=1)).replace(day=1))
        ler_compras(cli, tok, sb, carteira, nomes, ini, desde - timedelta(days=1), pneus)
        desde = ini
        sb.guardar("compras", {"ate": hoje.isoformat(), "desde": desde.isoformat(), "vendedor3": est.get("vendedor3")})
    sb.guardar("compras", {"ate": hoje.isoformat(), "desde": desde.isoformat(), "vendedor3": est.get("vendedor3")})
    if lido_agora:
        arrumar_compras(sb, pneus)
    print(f"🛒 Histórico de compras lido desde {desde:%d/%m/%Y}" + (" (12 meses ✅)" if desde <= alvo else " (continua na próxima rodada)"))
    return desde <= alvo


def orc_tira_do_mes(sb: Supa, hoje: date) -> int:
    """TI, 24/12/2026: orçamento feito neste mês PELO VENDEDOR DA CARTEIRA para um cliente que ainda não entrou na lista do mês
    (estava planejado para um dia futuro): o status vira "Orçamento enviado" (se estava Pendente de contato) e o cliente sai das tarefas
    futuras do mês (fora_mes = 1º dia do mês). Na virada do mês ele volta para a fila (fora_mes de outro mês não conta). Grupo: vale o grupo.
    TI, 29/12/2026: o status NUNCA muda sozinho (antes virava "Orçamento enviado"); fica só a linha no histórico."""
    if sb.dry:
        return 0
    mes0 = hoje.replace(day=1).isoformat()
    orcs = sb.get("carteira_atacado_orcamentos", f"select=numero,cod_cliente,vendedor_cod,dia&dia=gte.{mes0}&valor=gt.0&order=dia,numero")
    cods = sorted({o["cod_cliente"] for o in orcs if o.get("cod_cliente")})
    cli = {}
    for k in range(0, len(cods), 200):
        for c in sb.get("carteira_atacado", "select=cod_cliente,vendedor_cod,grupo_cod,status,dist_dia,fora_mes,na_carteira"
                                          f"&cod_cliente=in.({','.join(map(str, cods[k:k + 200]))})"):
            cli[c["cod_cliente"]] = c
    gcods = sorted({c["grupo_cod"] for c in cli.values() if c.get("grupo_cod")} - set(cli))
    if gcods:
        for c in sb.get("carteira_atacado", "select=cod_cliente,vendedor_cod,grupo_cod,status,dist_dia,fora_mes,na_carteira"
                                          f"&cod_cliente=in.({','.join(map(str, gcods))})"):
            cli[c["cod_cliente"]] = c
    feitos, hist = {}, []
    for o in orcs:
        c = cli.get(o["cod_cliente"])
        if not c or not c.get("na_carteira") or str(o.get("vendedor_cod") or "") != str(c.get("vendedor_cod") or ""):
            continue
        alvo = cli.get(c.get("grupo_cod")) or c
        a = alvo["cod_cliente"]
        if a in feitos or (alvo.get("dist_dia") or "") >= mes0 or (alvo.get("fora_mes") or "") >= mes0:
            continue
        feitos[a] = False   # TI, 29/12/2026: o status nunca muda sozinho; o orçamento fica no histórico
        hist.append({"cod_cliente": a, "por_nome": "🤖 Sistema (Movere)", "tipo": "distribuicao", "status": None,
                     "texto": f"🧾 O vendedor fez o orçamento nº {o['numero']}: saiu das tarefas de {hoje:%m/%Y} (volta na virada do mês)"})
    cods_ = sorted(feitos)
    for k in range(0, len(cods_), 200):
        sb.mudar("carteira_atacado", f"cod_cliente=in.({','.join(map(str, cods_[k:k + 200]))})", {"fora_mes": mes0})
    sb.inserir("carteira_atacado_hist", hist)
    if feitos:
        print(f"🧾 Orçamento do vendedor no mês: {len(feitos)} cliente(s) saíram das tarefas futuras de {hoje:%m/%Y}", flush=True)
    return len(feitos)


def produto_hoje(sb: Supa, linhas: dict, hoje: date) -> int:
    """TI, 23/12/2026: orçamento zerado (sem produto) não aparece na tela. Se depois o vendedor põe o produto (ex.: criado dia 22 e o
    produto entrou dia 23), ele aparece no dia em que o produto entrou: a linha que estava gravada com valor 0 e agora tem valor ganha
    dia = hoje e a hora de agora; nas rodadas seguintes essa data fica (a API continua mandando o dia da criação)."""
    com_valor = [n for n, ln in linhas.items() if (ln.get("valor") or 0) > 0 and ln.get("dia") and ln["dia"] < hoje.isoformat()]
    antes = {}
    for k in range(0, len(com_valor), 200):
        for r in sb.get("carteira_atacado_orcamentos", f"select=numero,valor,dia,criado_em&numero=in.({','.join(com_valor[k:k + 200])})"):
            antes[r["numero"]] = r
    agora, novos = datetime.now(PVH).replace(microsecond=0).isoformat(), 0
    for n, r in antes.items():
        ln = linhas[n]
        if (r.get("valor") or 0) <= 0:
            ln["dia"], ln["criado_em"] = hoje.isoformat(), agora
            novos += 1
        elif r.get("dia") and r["dia"] > ln["dia"]:   # já tinha ganho o produto num dia depois da criação: fica
            ln["dia"], ln["criado_em"] = r["dia"], r.get("criado_em") or ln.get("criado_em")
    if novos:
        print(f"🧾 {novos} orçamento(s) que estavam sem produto ganharam produto hoje: aparecem com a data de hoje", flush=True)
    return novos


def orcamentos(cli, tok, sb: Supa, carteira: set, lojas: list, nomes: dict, hoje: date):
    """Cotações abertas dos clientes da carteira. 1x por dia, 90 dias (e fecha o que sumiu); senão, 2 dias + O.S. novas."""
    import conversao_cotacoes as cc
    est = sb.estado("orcamentos") or {}
    completo = est.get("dia") != hoje.isoformat() or bool(os.environ.get("ORC_COMPLETO"))   # entrada do workflow: relê os 90 dias agora
    ini = hoje - timedelta(days=90 if completo else 2)
    t0 = time.time()
    abertas = cc.buscar(cli, tok, lojas, [(5, ini, hoje)])
    linhas = {}
    for o in abertas:
        ln = orcamento_de(o, carteira, nomes)
        if ln:
            linhas[ln["numero"]] = ln
    por_marca(sb, list(linhas.values()))
    produto_hoje(sb, linhas, hoje)
    sb.upsert("carteira_atacado_orcamentos", list(linhas.values()), "numero")
    fechadas = set()
    if completo:   # o que estava aberto nesse período e sumiu da lista virou O.S. (ou foi apagado)
        antes = sb.get("carteira_atacado_orcamentos", f"select=numero&situacao=eq.aberto&dia=gte.{ini.isoformat()}")
        fechadas = {a["numero"] for a in antes} - set(linhas)
    # O.S. COM NOTA dos últimos 7 dias (TI, 22/12/2026): o orçamento que virou venda no Movere (quadro "Orçamentos 4 dias")
    com_nota = cc.buscar(cli, tok, lojas, [(2, hoje - timedelta(days=6), hoje)])
    if not completo:
        for o in com_nota + cc.buscar(cli, tok, lojas, [(1, ini, hoje)]):
            if o.get("idcotacao"):
                fechadas.add(str(o["idcotacao"]).strip())
    try:   # cotação avulsa: completo = a que sumiu dos 90 dias; nas outras rodadas = a que virou O.S.
        gravar_avulsas(sb, abertas, nomes, hoje, ini if completo else None, set() if completo else fechadas)
    except Exception as e:
        print(f"⚠️ Cotações avulsas: {type(e).__name__}; continuo")
    fechadas = sorted(fechadas)
    for k in range(0, len(fechadas), 200):
        sb.mudar("carteira_atacado_orcamentos", f"situacao=eq.aberto&numero=in.({','.join(fechadas[k:k + 200])})",
                 {"situacao": "fechado", "atualizado_em": datetime.now(timezone.utc).isoformat()})
    try:
        vendas_dos_orcamentos(sb, com_nota)
    except Exception as e:
        print(f"⚠️ Orçamento que virou venda: {type(e).__name__}; continuo")
    if completo:
        sb.guardar("orcamentos", {"dia": hoje.isoformat()})
    print(f"🧾 Orçamentos {'(90 dias)' if completo else '(2 dias)'}: {len(abertas)} cotações abertas lidas · {len(linhas)} de clientes"
          f" da carteira · {len(fechadas)} conferidas como fechadas · {time.time() - t0:.0f}s", flush=True)


def venda_do_orcamento(o: dict):
    """O.S. com nota (ConsultaOrcamentos status 2) → (nº da cotação, nº da O.S., quando: ISO com o fuso de Porto Velho ou None).
    A hora vem da emissão da nota; sem hora na nota, a da criação da O.S.; sem hora nenhuma, só o dia (00:00)."""
    cot = str(o.get("idcotacao") or "").strip()
    if not cot or "VENDA" not in str(o.get("descricaoentradaesaida") or "VENDA").upper():
        return None
    os_ = str(o.get("idorcamento") or "").strip() or None
    quando = None
    for campo in ("dataemissaonf", "datacricaoos"):
        m = re.match(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::\d{2})?)?", str(o.get(campo) or ""))
        if m and (m.group(2) and m.group(2) != "00:00" or not quando):
            quando = f"{m.group(1)}T{m.group(2) or '00:00'}:00-04:00"
            if m.group(2) and m.group(2) != "00:00":
                break
    return cot, os_, quando


def medidas_vendidas(o: dict) -> set:
    """Medidas dos pneus que o cliente LEVOU na O.S. (quantidade > 0)."""
    return {m for m in (medida(p.get("descricao")) for p in (o.get("produtos") or [])
                        if (numero(p.get("quantidade")) or 0) > 0) if m}


def mesma_venda(sb: Supa, vendas: dict, medidas: dict) -> int:
    """TI, 22/12/2026: outro orçamento do MESMO cliente, feito até o dia da venda, com a medida que foi vendida = a mesma
    venda: ganha venda_os/venda_em e venda_de = nº do orçamento que virou a venda (na conta vale um só). Medida diferente fica aberto."""
    nums = sorted(n for n in vendas if medidas.get(n))
    base = []
    for k in range(0, len(nums), 200):
        base += sb.get("carteira_atacado_orcamentos", f"select=numero,cod_cliente,dia&numero=in.({','.join(nums[k:k + 200])})")
    feitos, agora = 0, datetime.now(timezone.utc).isoformat()
    for b in base:
        cot, os_, quando = vendas[b["numero"]]
        dia_venda = (quando or "")[:10] or b.get("dia")
        irmaos = sb.get("carteira_atacado_orcamentos", f"select=numero,dia,itens&cod_cliente=eq.{b['cod_cliente']}&venda_os=is.null"
                                                     f"&numero=neq.{cot}" + (f"&dia=lte.{dia_venda}&dia=gte.{date.fromisoformat(dia_venda) - timedelta(days=30)}" if dia_venda else ""))
        for i in irmaos:
            meds = {medida(x.get("d")) for x in (i.get("itens") or [])} - {""}
            if meds & medidas[cot]:
                sb.mudar("carteira_atacado_orcamentos", f"numero=eq.{i['numero']}&venda_os=is.null",
                         {"venda_os": os_ or "-", "venda_em": quando, "venda_de": cot, "situacao": "fechado", "atualizado_em": agora})
                feitos += 1
    if feitos:
        print(f"✅ Mesma venda (mesma medida em outro orçamento do cliente): {feitos} orçamento(s)", flush=True)
    return feitos


def vendas_dos_orcamentos(sb: Supa, com_nota: list) -> int:
    """Liga o orçamento da carteira à venda. Na 1ª vez que um orçamento vira venda: grava a O.S. e a hora, fecha o orçamento
    e põe a linha no histórico do cliente (ou do grupo dele). O status não muda."""
    vendas, medidas = {}, {}
    for o in com_nota:
        v = venda_do_orcamento(o)
        if v:
            vendas[v[0]] = v
            medidas[v[0]] = medidas_vendidas(o)
    if not vendas:
        return 0
    nums = sorted(vendas)
    novos = []
    for k in range(0, len(nums), 200):
        novos += sb.get("carteira_atacado_orcamentos", f"select=numero,cod_cliente&venda_os=is.null&numero=in.({','.join(nums[k:k + 200])})")
    if not novos:
        try:
            mesma_venda(sb, vendas, medidas)
        except Exception as e:
            print(f"⚠️ Mesma venda: {type(e).__name__}; continuo")
        return 0
    cods = sorted({n["cod_cliente"] for n in novos})
    clientes = {}
    for k in range(0, len(cods), 200):
        for c in sb.get("carteira_atacado", f"select=cod_cliente,grupo_cod,status,vendedor_cod&cod_cliente=in.({','.join(map(str, cods[k:k + 200]))})"):
            clientes[c["cod_cliente"]] = c
    agora, hist, comprou = datetime.now(timezone.utc).isoformat(), [], set()
    for n in novos:
        cot, os_, quando = vendas[n["numero"]]
        sb.mudar("carteira_atacado_orcamentos", f"numero=eq.{cot}",
                 {"venda_os": os_ or "-", "venda_em": quando, "situacao": "fechado", "atualizado_em": agora})
        c = clientes.get(n["cod_cliente"])
        if not c:
            continue
        alvo = c.get("grupo_cod") or c["cod_cliente"]
        hora = ""
        if quando:
            d, h = quando[8:10] + "/" + quando[5:7] + "/" + quando[0:4], quando[11:16]
            hora = f" {d}" + (f" às {h}" if h != "00:00" else "")
        # TI, 29/12/2026: o status NUNCA muda sozinho (antes virava Positivado); a venda fica só no histórico
        hist.append({"cod_cliente": alvo, "por_nome": "🤖 Sistema (Movere)", "tipo": "venda", "status": None,
                     "texto": f"🛒 O orçamento nº {cot} virou venda" + (f" (O.S. {os_})" if os_ else "") + f" · Venda confirmada: Sistema Movere{hora}"})
        comprou.add(alvo)
    sb.inserir("carteira_atacado_hist", hist)
    print(f"✅ Orçamentos que viraram venda: {len(novos)} · {len(comprou)} cliente(s) com a venda no histórico (o status não muda)", flush=True)
    try:
        mesma_venda(sb, vendas, medidas)
    except Exception as e:
        print(f"⚠️ Mesma venda: {type(e).__name__}; continuo")
    return len(novos)


def _num_cont(v):
    """Cont. da 718 (meses sem compra): número inteiro ≥ 0, senão None."""
    try:
        n = int(float(str(v).strip().replace(",", ".")))
        return n if n >= 0 else None
    except (TypeError, ValueError):
        return None


def _ler_718(caminho: str) -> dict:
    """Lê o Excel da rotina 718: {cód. do cliente: Cont.}. As colunas vêm espalhadas (células mescladas): acha pelo título."""
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True)
    conts = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        cab = next((i for i, r in enumerate(rows[:40]) if any(str(x or "").strip().lower() == "cont." for x in r)), None)
        if cab is None:
            continue
        tit = [str(x or "").strip().lower() for x in rows[cab]]
        ic = next(j for j, t in enumerate(tit) if t.startswith("cód") or t.startswith("cod"))
        it = tit.index("cont.")
        for r in rows[cab + 1:]:
            cod = r[ic] if ic < len(r) else None
            if isinstance(cod, (int, float)) or (isinstance(cod, str) and cod.strip().isdigit()):
                if it < len(r) and _num_cont(r[it]) is not None:
                    conts[int(cod)] = _num_cont(r[it])
    return conts




def _codigos_718(caminho: str):
    """Todos os códigos de cliente do Excel da 718 (com ou sem Cont.). None = não achei a tabela (Excel errado)."""
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True)
    cods, achou = set(), False
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        cab = next((i for i, r in enumerate(rows[:40]) if any(str(x or "").strip().lower() == "cont." for x in r)), None)
        if cab is None:
            continue
        achou = True
        tit = [str(x or "").strip().lower() for x in rows[cab]]
        ic = next(j for j, t in enumerate(tit) if t.startswith("cód") or t.startswith("cod"))
        for r in rows[cab + 1:]:
            cod = r[ic] if ic < len(r) else None
            if isinstance(cod, (int, float)) or (isinstance(cod, str) and cod.strip().isdigit()):
                cods.add(int(cod))
    return cods if achou else None


async def _rotina718(vendedores: list, membros: bool = False) -> dict:
    """Gera a rotina 718 (Carteira de Clientes) em Excel para cada vendedor do Atacado (~3 s cada) e junta o Cont. de cada cliente.
    membros=True: devolve {vendedor: códigos dos clientes da carteira dele}; vendedor cuja 718 falhou fica de fora."""
    from playwright.async_api import async_playwright
    import sync_televendas as st
    conts, falhas = {}, []
    caminho = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "rotina718.xlsx")
    async with async_playwright() as p:
        b = await p.chromium.launch()
        try:
            ctx = await b.new_context(accept_downloads=True)
            pg = await ctx.new_page()
            await st.login(pg)
            for cod in vendedores:
                try:
                    await pg.goto(f"{st.MOVERE_BASE}/foxpneus/Rotinas/007/Rotina718.aspx", wait_until="domcontentloaded", timeout=90000)
                    campo = pg.locator("input[placeholder*='buscando']").first
                    await campo.click()
                    await campo.type(str(cod), delay=80)
                    op = pg.locator(f"text=/^\\s*{cod}\\s*:/").first
                    await op.wait_for(timeout=20000)
                    await op.click()
                    await pg.wait_for_timeout(800)
                    sel = pg.locator("#ctl00_ctl00_Corpo_Corpo_cFormato")
                    ops = await sel.locator("option").all_inner_texts()
                    await sel.select_option(label=next(o for o in ops if "Excel" in o))
                    async with pg.expect_download(timeout=180000) as d:
                        await pg.locator("#ctl00_ctl00_Corpo_Corpo_Ferramentas_b0").click()
                    await (await d.value).save_as(caminho)
                    if membros:
                        cods = _codigos_718(caminho)
                        if cods is None:
                            raise RuntimeError("Excel sem a tabela da carteira")
                        conts[str(cod)] = cods
                        continue
                    lidos = _ler_718(caminho)
                    if not lidos:
                        raise RuntimeError("Excel sem a coluna Cont.")
                    conts.update(lidos)
                except Exception as e:
                    falhas.append(f"{cod} ({type(e).__name__})")
                finally:
                    if os.path.exists(caminho):
                        os.remove(caminho)
        finally:
            await b.close()
    if falhas:
        print(f"   ⚠️ rotina 718 falhou para {len(falhas)} vendedor(es): {', '.join(falhas)}")
    _rotina718.falhas = falhas
    return conts


def conts_718(vendedores: list) -> dict:
    import asyncio
    import subprocess
    subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return asyncio.run(_rotina718(vendedores))


def membros_718(vendedores: list) -> dict:
    """{vendedor: códigos dos clientes na 718 dele}. Vendedor cuja 718 falhou não aparece (= não mexe nos clientes dele)."""
    import asyncio
    import subprocess
    subprocess.run([sys.executable, "-m", "playwright", "install", "--with-deps", "chromium"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return asyncio.run(_rotina718(vendedores, membros=True))


def mes_base(hoje: date, cont: int) -> date:
    """1º dia do mês da última compra pela 718: mês de hoje menos o Cont. (Cont. 0 = comprou neste mês)."""
    m = hoje.year * 12 + hoje.month - 1 - cont
    return date(m // 12, m % 12 + 1, 1)


def gravar_base_cont(sb: Supa, conts: dict, hoje: date) -> int:
    """Base dos meses sem compra (TI, 18/12/2026): grava UMA vez por cliente o mês da última compra pela 718 (`cont_base_mes`).
    Depois o recálculo soma +1 por mês sozinho até o cliente comprar (aí a compra da API vale). Quem já tem base não muda."""
    if not conts:
        return 0
    sem = sb.get("carteira_atacado", "select=cod_cliente&na_carteira=is.true&cont_base_mes=is.null")
    por_mes = {}
    for c in sem:
        k = conts.get(c["cod_cliente"])
        if k is not None:
            por_mes.setdefault(mes_base(hoje, k).isoformat(), []).append(c["cod_cliente"])
    for mes, cods in por_mes.items():
        for i in range(0, len(cods), 300):
            sb.mudar("carteira_atacado", "cont_base_mes=is.null&cod_cliente=in.(" + ",".join(map(str, cods[i:i + 300])) + ")", {"cont_base_mes": mes})
    n = sum(len(v) for v in por_mes.values())
    if n:
        print(f"📆 Base dos meses sem compra pela rotina 718: {n} clientes gravados (1 vez só; depois soma +1 por mês)"
              f" · Cont. 12+: {sum(1 for v in conts.values() if v >= 12)} · 24+: {sum(1 for v in conts.values() if v >= 24)}")
    return n


def cont_718(sb: Supa, vendedores: dict, hoje: date):
    """1x por dia: Cont. pela rotina 718 → base dos meses sem compra (`gravar_base_cont`, só de quem ainda não tem)."""
    est = sb.estado("cont718") or {}
    if est.get("dia") == hoje.isoformat():
        return
    if not (os.environ.get("MOVERE_USER") and os.environ.get("MOVERE_PASS")):
        print("⚠️ Cont. pela rotina 718: sem os segredos MOVERE_USER / MOVERE_PASS")
        return
    t0 = time.time()
    try:
        conts = conts_718(sorted(vendedores))
        n = gravar_base_cont(sb, conts, hoje)
        if conts and not getattr(_rotina718, "falhas", None) and not sb.dry:      # vendedor que falhou: tenta de novo na próxima rodada
            sb.guardar("cont718", {"dia": hoje.isoformat()})
        print(f"📆 Rotina 718: Cont. de {len(conts)} clientes lido · {n} bases novas · {time.time() - t0:.0f}s", flush=True)
    except Exception as e:
        print(f"⚠️ Cont. pela rotina 718: {type(e).__name__} {str(e)[:120]}; tento de novo na próxima rodada")


def recalcular(sb: Supa, hoje: date):
    if sb.dry:
        return
    r = sb.cli.post(f"{SUPABASE_URL}/rest/v1/rpc/carteira_atacado_recalcular", json={"p_hoje": hoje.isoformat()},
                    headers=_h(sb.chave))
    if r.status_code >= 300:
        raise RuntimeError(f"recalcular: {r.status_code} {r.text[:200]}")
    print(f"🔁 Última compra, Cont. e orçamento não fechado recalculados ({r.json()} clientes com compra)")


def etapa2(cli, tok, sb: Supa, vendedores: dict, nomes: dict, hoje: date, minutos: float):
    """Orçamentos + base do Cont. (718) + compras + recálculo."""
    carteira = {c["cod_cliente"] for c in sb.get("carteira_atacado", "select=cod_cliente&na_carteira=is.true")}
    lojas = list(nomes)
    print(f"🏬 {len(lojas)} lojas · {len(carteira)} clientes na carteira")
    try:   # orçamentos PRIMEIRO (segundos), para aparecerem logo na tela
        orcamentos(cli, tok, sb, carteira, lojas, nomes, hoje)
        if DISTRIBUIR:
            orc_tira_do_mes(sb, hoje)
    except Exception as e:
        print(f"⚠️ Orçamentos: {type(e).__name__}; continuo na próxima rodada")
    cont_718(sb, vendedores, hoje)
    try:
        compras(cli, tok, sb, carteira, nomes, hoje, minutos)
    except Exception as e:
        print(f"⚠️ Compras: {type(e).__name__}; continuo na próxima rodada")
    recalcular(sb, hoje)
    try:
        conferir_retiradas(sb)
    except Exception as e:
        print(f"⚠️ Tirar da carteira: {type(e).__name__}; confiro na próxima rodada")


DISTRIBUIR = False   # TI, 31/12/2026: sem distribuição por status no Atacado; o TI está criando outro método


def pode_distribuir(sb: Supa) -> bool:
    """Só depois da 1ª leitura completa do cadastro E das compras e do Cont. da 718 (sem eles todos pareceriam S/C)."""
    if not DISTRIBUIR:
        return False
    if not sb.estado("varredura").get("completa"):
        print("📅 Distribuição: espera a 1ª leitura completa do cadastro")
        return False
    if not sb.estado("agenda").get("ligada"):
        print("📅 Distribuição: começa quando a agenda for ligada")
        return False
    if not sb.estado("cont718").get("dia") or not sb.estado("compras").get("vendedor3"):
        print("📅 Distribuição: espera as compras dos 3 meses e o Cont. da rotina 718")
        return False
    return True


def main():
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    dry = bool(os.environ.get("DRY_RUN"))
    minutos = float(os.environ.get("MINUTOS") or 20)
    so_cadastro = bool(os.environ.get("SO_CADASTRO"))   # continuação da conferência da noite (ou da 1ª leitura): só o cadastro
    if not chave or not ma.configurada():
        print("❌ Faltam os segredos SUPABASE_SERVICE_KEY / MOVERE_API_*")
        return 1
    agora_pvh, falta = datetime.now(PVH), False

    def continuar():
        if not dry:
            with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
                f.write("continuar=1\n")
    with httpx.Client(timeout=120) as cli:
        sb = Supa(cli, chave, dry)
        try:
            vend = sb.get("carteira_atacado_vendedores", "select=cod,nome,apelido&ativo=is.true")
        except httpx.HTTPStatusError as e:
            print(f"❌ Não li os vendedores do Atacado ({e.response.status_code}): rodou o SQL 110?")
            return 1
        if os.environ.get("GITHUB_EVENT_NAME") == "schedule":   # cron de reserva: a agenda do Supabase já rodou há pouco?
            fim = sb.estado("rodada").get("fim")
            if not fim or not sb.estado("agenda").get("ligada"):
                print("⏭️ Reserva: a agenda ainda não foi ligada, nada a fazer")
                return 0
            if datetime.now(timezone.utc) - datetime.fromisoformat(fim) < timedelta(minutes=40):
                print("⏭️ Reserva: a rodada da agenda terminou há menos de 40 min, nada a fazer")
                return 0
        if os.environ.get("AGENDA"):      # rodada pedida pela agenda do Supabase: a distribuição está valendo
            sb.guardar("agenda", {"ligada": True})
        vendedores = {v["cod"]: (v.get("apelido") or v["nome"]) for v in vend}
        print(f"👔 {len(vendedores)} vendedores do Atacado: {', '.join(sorted(vendedores.values()))}" + (" (teste, nada gravado)" if dry else ""))
        # Conferência da noite: o cadastro inteiro + a 718, em partes, depois da conferência do Truck
        noite = bool(sb.estado("varredura").get("completa")) and hora_da_conferencia(agora_pvh, sb.estado("conferencia"))
        if so_cadastro or noite:
            t0 = time.time()
            if noite and not so_cadastro:
                esperar_truck(sb, agora_pvh)
                sb.guardar("conferencia", {"dia": agora_pvh.date().isoformat()})
                recomecar_volta(sb)
            print("🌙 Conferência dos clientes (cadastro + 718)" + (": continuação" if so_cadastro else ""))
            varrer(cli, ma.login(cli), sb, vendedores, max(5, minutos - (time.time() - t0) / 60))
            if not varrer.terminou:
                continuar()
            print("🌙 " + ("Conferência dos clientes terminada ✅" if varrer.terminou else "Continua na próxima parte"))
            return 0
        try:   # a virada do mês vem ANTES da distribuição (no dia 1º os status já voltaram para Pendente)
            if DISTRIBUIR:   # sem status do cliente não há o que voltar para Pendente
                virar_mes(sb, agora_pvh.date())
        except Exception as e:
            print(f"⚠️ Virar o mês: {type(e).__name__}; continuo na próxima rodada")
        if pode_distribuir(sb):
            distribuir(sb, vendedores, agora_pvh)
        tok = ma.login(cli)
        nomes = nomes_lojas(cli, tok)
        lojas_dos_vendedores(cli, tok, sb, vendedores, nomes)
        t0 = time.time()
        if sb.estado("varredura").get("completa"):
            etapa2(cli, tok, sb, vendedores, nomes, agora_pvh.date(), minutos / 3)
            try:
                desafios_do_dia(sb, vendedores, agora_pvh)
            except Exception as e:
                print(f"⚠️ Desafios do Dia: {type(e).__name__}; tento na próxima rodada")
        try:
            vendas_dos_vendedores(cli, tok, sb, set(vendedores), nomes, agora_pvh.date())
        except Exception as e:
            print(f"⚠️ Faturamento do vendedor: {type(e).__name__}; continuo na próxima rodada")
        if not sb.estado("varredura").get("completa"):
            falta = varrer(cli, tok, sb, vendedores, max(5, minutos - (time.time() - t0) / 60))
        else:
            print("📚 Cadastro de clientes: só na conferência da noite, depois da do Truck")
        if not falta and sb.estado("distribuicao").get("dia") != agora_pvh.date().isoformat() and pode_distribuir(sb):
            distribuir(sb, vendedores, agora_pvh)
        sb.guardar("rodada", {"fim": datetime.now(timezone.utc).isoformat()})
    if falta:
        continuar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
