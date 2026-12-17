"""Diagnóstico SÓ LEITURA (parte 84): exemplos reais da API do Movere de cotação com vários pneus
que virou O.S. levando só um, e de O.S. sem pneu. Mostra só cotação, O.S., loja, código, produto e quantidade
(nada de cliente). Não grava nada."""
from datetime import datetime, timedelta
import httpx
import movere_api as ma
import conversao_cotacoes as cc
from resultados_atacado import da_equipe, CODIGO_553


def linhas(o, cad):
    out = []
    for p in o.get("produtos") or []:
        cod = str(p.get("codigo") or "")
        m, _ = cc.medida_segmento(p.get("descricao"))
        if cod in cad and m:
            q = float(p.get("quantidade") or 0)
            out.append((cod, str(p.get("descricao") or "")[:60], q, m))
    return out


def mostrar(titulo, o, cad, res):
    com = o.get("comercial") or {}
    print(f"\n{titulo}\n   Cotação {o.get('idcotacao')} · O.S. {o.get('idorcamento')} · {cc.LOJAS_VAREJO[o['_loja']]} · "
          f"cotada em {ma._dia(o.get('dtcriacaocotacao')):%d/%m/%Y} · {'com nota' if o['_status'] == 2 else 'O.S. aberta'}")
    print("   O QUE A API DEVOLVE (só os pneus de carro):")
    for cod, d, q, m in linhas(o, cad):
        print(f"     {cod:>7} · {d:<60} · quantidade {q:g}  {'✅ levou' if q > 0 else '✖ tirado (qtd 0)'}")
    outros = len(o.get("produtos") or []) - len(linhas(o, cad))
    if outros:
        print(f"     (+ {outros} outro(s) item(ns): serviço, válvula etc.)")
    print("   COMO A ANÁLISE DE MERCADO CONTA:")
    if not res:
        print("     não entra")
        return
    meds = sorted({i["m"] for i in res["itens"]})
    print(f"     situação: {res['situacao']} · medidas: {', '.join(meds)} · "
          + "; ".join(f"{i['m']} {i['b']} ({i['c']}) x{i['q']:g}" for i in res["itens"]))


def main():
    cods = {str(v) for v in CODIGO_553.values()}
    eh_at = lambda n, c: da_equipe(n or "") or (c not in (None, "") and str(c).strip() in cods)
    hoje = datetime.now(cc.PVH).date()
    ini = hoje - timedelta(days=cc.JANELA)
    with httpx.Client(timeout=300) as cli:
        tok = ma.login(cli)
        cad = cc.cadastro(cli, tok)
        lojas = [lj for lj in ma.lojas(cli, tok) if str(lj) in cc.LOJAS_VAREJO]
        oss = cc.buscar(cli, tok, lojas, [(2, ini, hoje), (1, ini, hoje)])
    cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
    res = cc.montar([], oss, cad, ini, cont, eh_at)
    print(f"📅 O.S. vindas de cotação, cotações de {ini:%d/%m/%Y} a {hoje:%d/%m/%Y}")
    varias, sem, alvo = [], [], None
    for o in oss:
        cot = str(o.get("idcotacao") or "")
        r = res.get(cot)
        if not r:
            continue
        ls = linhas(o, cad)
        lev = {m for _, _, q, m in ls if q > 0}
        tir = {m for _, _, q, m in ls if q <= 0} - lev
        if cot == "973125":
            alvo = (o, r)
        if r["situacao"] in ("venda", "os") and len(lev) >= 1 and len(tir) >= 1:
            varias.append((o, r))
        elif r["situacao"] == "sem_pneu":
            sem.append((o, r))
    print(f"   O.S. com medida levada E outra medida tirada (qtd 0): {len(varias)} · O.S. sem pneu: {len(sem)}")
    varias.sort(key=lambda x: -len({m for *_, m in linhas(x[0], cad)}))
    for n, (o, r) in enumerate(varias[:3], 1):
        mostrar(f"🅰️ Exemplo {n}: cotou mais de uma medida, levou uma", o, cad, r)
    for n, (o, r) in enumerate(sem[:2], 1):
        mostrar(f"🅱️ Exemplo {n}: virou O.S. sem levar pneu", o, cad, r)
    if alvo:
        mostrar("🔎 A do FUZION × MIRAGE", *alvo[:1], cad, alvo[1])


if __name__ == "__main__":
    main()
