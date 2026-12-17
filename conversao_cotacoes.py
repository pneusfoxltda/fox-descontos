"""
conversao_cotacoes.py · Análise de mercado → Conversão por cotação criada / O.S. / venda / medidas (TI, 14/12/2026; SQL 68)
=========================================================================================================================
O Jonathan usa o BI "Itens Cotações Pneus Kaio": conta os PRODUTOS de cada cotação (uma cotação com 3 opções de pneu vira 3) e o
"aproveitamento" passa de 100%. Regra do TI: cada COTAÇÃO conta 1 (é um cliente), independente de quantas medidas/opções tiver;
na tabela por medida, a cotação conta 1 vez em cada medida que tem. Cotação que virou O.S. (aberta ou com nota) = venda.

Fonte: API do Movere `ConsultaOrcamentos` (conferido em 14/12/2026, diag partes 75 e 76):
  · status 5 = cotação ainda aberta (pendente); dtcriacaocotacao = dia em que foi criada; produtos com descrição e código.
  · status 2 (O.S. com nota) e 1 (O.S. aberta) com idcotacao = a cotação virou O.S.; a cotação SAI do status 5.
    Traz comercial.tipopreco (1/11 = VAREJO), o operador do televendas e os produtos da O.S.
Entram: as 8 lojas do Varejo, cotações da loja OU do televendas (TI: "independente se foi a loja ou o televendas"), sem a equipe
do Atacado, e a O.S. só com tipo de preço VAREJO (1/11) (a cotação aberta não traz o tipo de preço). Só cotações com pneu de
carro (famílias 30, 32, 33, 34, 36). O grupo de cada pneu (1-MULTIMARCAS CAR, 1-PNEUS IMPORTADOS CAR…) vem do cadastro
/api/Itens, lido 1x por dia e guardado em .cache. Segmento = a palavra depois da medida (LISO, MISTO A/T, MUD, CARGA…).

Modo `hoje` (de hora em hora): cotações e O.S. de ontem e hoje. Modo `completo` (6h40 e 23h, ou MODO=completo): os últimos
JANELA dias inteiros e apaga o que sumiu. Registro público: só contagens (nada de cliente). DRY_RUN=1 mostra sem gravar.
"""
import json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
from varejo_filtros import LOJAS_VAREJO

SUPABASE_URL = "https://dxwkiaxpygibzmwzvcuz.supabase.co"
JANELA = int(os.environ.get("JANELA") or 62)
FAMILIAS_CARRO = {"30", "32", "33", "34", "36"}
TIPOS_VAREJO = {"1", "11"}
CACHE = ".cache/conversao_itens2.json"   # 2 = com a marca (TI, 16/12/2026: filtro por marca e código)
DRY = os.environ.get("DRY_RUN") == "1"
PVH = timezone(timedelta(hours=-4))

RX_MED = re.compile(r"(\d{3})\s*/\s*(\d{2})\s*Z?R\s*(\d{2}(?:[.,]5)?)", re.I)
RX_MED2 = re.compile(r"(\d{2,3}[xX]\d{1,2}[.,]\d{2})\s*Z?R\s*(\d{2})", re.I)   # 31X10.50R15
SEG_INICIO = {"LISO", "MISTO", "MUD", "CARGA", "H/T", "A/T", "M/T", "T/A", "R/T", "HT", "AT", "MT"}


def medida_segmento(desc: str):
    """'195/65R15 LISO BC100 …' → ('195/65R15', 'LISO'); 'MISTO A/T+ X-TREK' → 'MISTO A/T'; sem medida → (None, None)."""
    d = str(desc or "").upper()
    m = RX_MED.search(d)
    if m:
        med = f"{m.group(1)}/{m.group(2)}R{m.group(3).replace(',', '.')}"
    else:
        m = RX_MED2.search(d)
        if not m:
            return None, None
        med = f"{m.group(1).replace(',', '.')}R{m.group(2)}"
    toks = d[m.end():].split()
    if toks and re.fullmatch(r"C|LT|XL", toks[0]):
        toks = toks[1:]
    if not toks or toks[0] not in SEG_INICIO:
        return med, "OUTRO"
    seg = toks[0]
    if seg == "MISTO" and len(toks) > 1 and re.fullmatch(r"[A-Z]/[A-Z]\+?", toks[1]):
        seg += " " + toks[1].rstrip("+")
    return med, {"HT": "H/T", "AT": "A/T", "MT": "M/T"}.get(seg, seg)


def grupos_carro(cli, tok) -> dict:
    """{código do grupo: nome do grupo} das famílias de pneu de carro (EstruturasDeItens)."""
    out = {}
    for li in ma._lista(ma._get(cli, tok, "/api/EstruturasDeItens", {})) or []:
        for f in li.get("familiasDeItens") or []:
            if str(f.get("codigoFamilia")) in FAMILIAS_CARRO:
                for g in f.get("gruposDeItens") or []:
                    out[str(g["codigoGrupo"])] = str(g.get("nomeGrupo") or "").strip()
    return out


def grupo_marca(v):
    """Valor do cadastro → (grupo, marca). Aceita o formato antigo (só o grupo)."""
    if isinstance(v, dict):
        return str(v.get("g") or ""), str(v.get("b") or "").strip().upper()
    return str(v or ""), ""


def cadastro(cli, tok) -> dict:
    """{código do item: {g: grupo, b: marca}} dos itens das famílias de pneu de carro. /api/Itens (~500 páginas) lido 1x por dia."""
    hoje = datetime.now(PVH).date().isoformat()
    guardado = {}
    try:
        c = json.load(open(CACHE))
        guardado = c.get("itens") or {}
        if c.get("dia") == hoje and guardado:
            print(f"🛞 Cadastro dos pneus de carro: {len(guardado)} itens (guardados hoje)")
            return guardado
    except Exception:
        pass

    def pagina(p):
        for _ in range(3):
            try:
                return ma._lista(ma._get(cli, tok, "/api/Itens", {"pagina": p, "somenteModificados": "false"}))
            except Exception:
                time.sleep(10)
        raise RuntimeError(f"página {p}")
    t0, out, p = time.time(), {}, 1
    try:
        with ThreadPoolExecutor(8) as ex:
            while p < 3000:
                lotes = list(ex.map(pagina, range(p, p + 8)))
                for l in lotes:
                    for x in l:
                        if str(x.get("codigoFamiliaDeItens")) in FAMILIAS_CARRO and x.get("codigoItem") is not None:
                            out[str(x["codigoItem"])] = {"g": str(x.get("codigoGrupoDeItens") or ""),
                                                         "b": str(x.get("marca") or "").strip().upper()[:40]}
                if any(not l for l in lotes):
                    break
                p += 8
    except Exception as e:
        print(f"⚠️ Não li o cadastro na API ({type(e).__name__}): {'uso o guardado' if guardado else 'sem cadastro'}")
        return guardado
    if len(out) < 0.9 * len(guardado):
        print(f"⚠️ Cadastro lido veio pequeno ({len(out)} × {len(guardado)} guardados): uso o guardado")
        return guardado
    print(f"🛞 Cadastro dos pneus de carro: {len(out)} itens lidos em {(time.time() - t0) / 60:.0f} min")
    try:
        os.makedirs(".cache", exist_ok=True)
        json.dump({"dia": hoje, "itens": out}, open(CACHE, "w"))
    except Exception:
        pass
    return out


def pedacos(ini: date, fim: date, n=7):
    d = ini
    while d <= fim:
        yield d, min(fim, d + timedelta(days=n - 1))
        d += timedelta(days=n)


def buscar(cli, tok, lojas, status_ini_fim: list) -> list:
    """Todas as páginas de ConsultaOrcamentos para (loja, status, ini, fim), 6 pedidos ao mesmo tempo. Erro = exceção."""
    def um(args):
        loja, st, a, b = args
        out = []
        for p in range(1, 500):
            l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": a.isoformat(),
                                                                         "emissaoFinal": b.isoformat(), "status": st, "pagina": p}))
            out += [dict(x.get("orcamento") or x, _loja=str(loja), _status=st) for x in l]
            if len(l) < ma.POR_PAGINA:
                break
        return out
    tarefas = [(lj, st, a, b) for lj in lojas for st, ini, fim in status_ini_fim for a, b in pedacos(ini, fim)]
    with ThreadPoolExecutor(6) as ex:
        return [x for r in ex.map(um, tarefas) for x in r]


def itens_de(produtos, cad: dict, zerados: bool = False) -> list:
    """Só os pneus de carro: [{m, s, g, b, c, q}] (medida, segmento, grupo, marca, código do item, quantidade; o mesmo código somado).
    O código e a marca servem ao filtro da tela (TI, 16/12/2026); a contagem continua 1 por cotação (e 1 por medida)."""
    juntos, marca = {}, {}
    for p in produtos or []:
        cod = str(p.get("codigo") or "")
        qtd = float(p.get("quantidade") or 0)
<<<<<<< HEAD
        if qtd <= 0:      # item tirado da O.S./cotação fica na lista com quantidade 0 (TI, 16/12/2026: O.S. 105836, FUZION 0 → MIRAGE 2)
=======
        # item tirado da O.S./cotação fica na lista com quantidade 0 (TI, 16/12/2026: O.S. 105836, FUZION 0 → MIRAGE 2): não conta.
        # zerados=True devolve SÓ esses (o que o cliente cotou e não levou), com quantidade 0.
        if (qtd > 0) == zerados:
>>>>>>> origin/main
            continue
        v = cad.get(cod)
        if v is None:
            continue
        g, b = grupo_marca(v)
        m, s = medida_segmento(p.get("descricao"))
        if not m:
            continue
        k = (m, s, g, cod)
        juntos[k] = juntos.get(k, 0) + qtd
        marca[k] = b
    return [{"m": m, "s": s, "g": g, "b": marca[(m, s, g, c)], "c": c, "q": round(q, 2)} for (m, s, g, c), q in sorted(juntos.items())]


def montar(abertas: list, oss: list, cad: dict, ini: date, cont: dict, eh_atacado) -> dict:
    """{nº da cotação: linha da tabela}. A O.S. (status 2 antes do 1) vence a cotação aberta."""
    out = {}
    agora = datetime.now(timezone.utc).isoformat()
    for o in abertas:
        cot, loja = str(o.get("idcotacao") or ""), o["_loja"]
        dia = ma._dia(o.get("dtcriacaocotacao"))
        if not cot or loja not in LOJAS_VAREJO or not dia or dia < ini:
            continue
        com = o.get("comercial") or {}
        if eh_atacado(com.get("nomevendedor"), com.get("idvendedor")):
            cont["fora_atacado"] += 1
            continue
        its = itens_de(o.get("produtos"), cad)
        if not its:
            cont["sem_pneu"] += 1
            continue
        out[cot] = {"cotacao": cot, "loja_cod": loja, "loja": LOJAS_VAREJO[loja], "dia": dia.isoformat(),
                    "vendedor": str(com.get("nomevendedor") or "").strip()[:80] or None, "operador": None,
                    "valor_cotacao": round(float(o.get("valortotalorcamento") or 0), 2),
                    "pneus": int(round(sum(i["q"] for i in its))), "itens": its, "situacao": "pendente", "os": None,
                    "dia_venda": None, "valor_venda": None, "tipo_preco": None, "atualizado_em": agora}
    for o in sorted(oss, key=lambda x: -x["_status"]):     # status 2 (nota) primeiro
        cot, loja = str(o.get("idcotacao") or ""), o["_loja"]
        dia = ma._dia(o.get("dtcriacaocotacao"))
        if not cot or loja not in LOJAS_VAREJO or not dia or dia < ini:
            continue
        if cot in out and out[cot]["situacao"] not in ("pendente", "sem_pneu"):
            continue
        if "VENDA" not in str(o.get("descricaoentradaesaida") or "VENDA").upper():
            continue
        com = o.get("comercial") or {}
        if str(com.get("tipopreco") or "") not in TIPOS_VAREJO:
            cont["fora_tipo_preco"] += 1
            out.pop(cot, None)
            continue
        if eh_atacado(com.get("nomevendedor"), com.get("idvendedor")):
            cont["fora_atacado"] += 1
            out.pop(cot, None)
            continue
        its = itens_de(o.get("produtos"), cad)
        if not its:
            # Virou O.S. mas o cliente NÃO levou pneu (os pneus da cotação ficaram com quantidade 0, TI 17/12/2026):
            # a cotação conta como criada e NÃO fechada, nas medidas que ele cotou.
            zer = itens_de(o.get("produtos"), cad, zerados=True)
            if zer:
                cont["os_sem_pneu"] = cont.get("os_sem_pneu", 0) + 1
                out[cot] = {"cotacao": cot, "loja_cod": loja, "loja": LOJAS_VAREJO[loja], "dia": dia.isoformat(),
                            "vendedor": str(com.get("nomevendedor") or "").strip()[:80] or None,
                            "operador": str(com.get("nomeoperador") or "").strip()[:80] or None,
                            "valor_cotacao": round(float(o.get("valortotalorcamento") or 0), 2), "pneus": 0, "itens": zer, "situacao": "sem_pneu",
                            "os": str(o.get("idorcamento") or "") or None, "dia_venda": None, "valor_venda": None,
                            "tipo_preco": str(com.get("tipopreco") or ""), "atualizado_em": agora}
            else:
                cont["sem_pneu"] += 1
                out.pop(cot, None)
            continue
        valor = round(float(o.get("valortotalorcamento") or 0), 2)
        nota = o["_status"] == 2
        out[cot] = {"cotacao": cot, "loja_cod": loja, "loja": LOJAS_VAREJO[loja], "dia": dia.isoformat(),
                    "vendedor": str(com.get("nomevendedor") or "").strip()[:80] or None,
                    "operador": str(com.get("nomeoperador") or "").strip()[:80] or None,
                    "valor_cotacao": valor, "pneus": int(round(sum(i["q"] for i in its))), "itens": its,
                    "situacao": "venda" if nota else "os", "os": str(o.get("idorcamento") or "") or None,
                    "dia_venda": ((ma._dia(o.get("dataemissaonf")) if nota else None) or ma._dia(o.get("datacricaoos")) or dia).isoformat(),
                    "valor_venda": round(float(com.get("valortotalnota") or 0), 2) or valor,
                    "tipo_preco": str(com.get("tipopreco") or ""), "atualizado_em": agora}
    return out


def _h(chave):
    return {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": "application/json"}


def gravar(cli, chave, linhas: list, apagar_desde: date = None, inicio: str = None):
    for i in range(0, len(linhas), 500):
        r = cli.post(f"{SUPABASE_URL}/rest/v1/conversao_cotacoes?on_conflict=cotacao", json=linhas[i:i + 500],
                     headers={**_h(chave), "Prefer": "resolution=merge-duplicates,return=minimal"})
        r.raise_for_status()
    if apagar_desde and inicio:
        r = cli.delete(f"{SUPABASE_URL}/rest/v1/conversao_cotacoes",
                       params={"dia": f"gte.{apagar_desde.isoformat()}", "atualizado_em": f"lt.{inicio}"},
                       headers={**_h(chave), "Prefer": "return=representation"})
        r.raise_for_status()
        print(f"🧹 Saíram {len(r.json() or [])} cotação(ões) que não estão mais na API (apagadas ou sem pneu de carro)")


def decidir_modo(agora: datetime) -> str:
    m = (os.environ.get("MODO") or "").strip().lower()
    if m in ("hoje", "completo"):
        return m
    # Completo (últimos 62 dias): a rodada das 6h40 e a ÚLTIMA do dia (TI, 14/12/2026: "fechamento", como os outros sistemas):
    # seg–sex a das 18h55 (o robô começa depois das 18h50), sábado a das 12h55. Assim a cotação antiga que virou O.S. no dia
    # já aparece como venda no fim do dia (as rodadas de hora em hora só leem ontem e hoje). A completa leva ~3 min.
    hm = (agora.hour, agora.minute)
    ultima = (agora.isoweekday() <= 5 and hm >= (18, 50)) or (agora.isoweekday() == 6 and hm >= (12, 50))
    return "completo" if agora.hour < 8 or agora.hour >= 21 or ultima else "hoje"


def main():
    from resultados_atacado import da_equipe, CODIGO_553
    cods_atacado = {str(v) for v in CODIGO_553.values()}
    eh_atacado = lambda nome, cod: da_equipe(nome or "") or (cod not in (None, "") and str(cod).strip() in cods_atacado)
    agora = datetime.now(PVH)
    hoje, modo = agora.date(), decidir_modo(agora)
    inicio_rodada = datetime.now(timezone.utc).isoformat()
    ini = hoje - timedelta(days=JANELA) if modo == "completo" else hoje - timedelta(days=1)
    print(f"🔄 Conversão por cotação · modo {modo} · cotações de {ini:%d/%m/%Y} a {hoje:%d/%m/%Y}")
    with httpx.Client(timeout=300) as cli:
        tok = ma.login(cli)
        cad = cadastro(cli, tok)
        if not cad:
            raise SystemExit("sem o cadastro dos pneus de carro: nada gravado")
        lojas = [lj for lj in ma.lojas(cli, tok) if str(lj) in LOJAS_VAREJO]
        abertas = buscar(cli, tok, lojas, [(5, ini, hoje)])
        oss = buscar(cli, tok, lojas, [(2, ini, hoje), (1, ini, hoje)])
        print(f"🛰️ API: {len(abertas)} cotações abertas · {len(oss)} O.S. ({sum(1 for o in oss if o.get('idcotacao'))} vieram de cotação)")
        cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
        linhas = list(montar(abertas, oss, cad, ini, cont, eh_atacado).values())
        n = {s: sum(1 for l in linhas if l["situacao"] == s) for s in ("pendente", "os", "venda", "sem_pneu")}
        print(f"🛞 Cotações com pneu de carro: {len(linhas)} · pendentes {n['pendente']} · viraram O.S. {n['os']} · viraram venda {n['venda']} · O.S. sem pneu {n['sem_pneu']}")
        print(f"   fora: {cont['sem_pneu']} sem pneu de carro · {cont['fora_tipo_preco']} O.S. com tipo de preço fora do Varejo · {cont['fora_atacado']} da equipe do Atacado")
        if DRY:
            print("🧪 Teste: nada gravado")
            return
        chave = os.environ["SUPABASE_SERVICE_KEY"]
        gravar(cli, chave, linhas, ini if modo == "completo" else None, inicio_rodada)
        print(f"✅ Gravado: {len(linhas)} cotações")


if __name__ == "__main__":
    main()
