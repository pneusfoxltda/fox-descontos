"""Diagnóstico SÓ LEITURA: quantas O.S./vendas da Análise de mercado mudam com a correção 'quantidade 0 não conta'.
Mostra só números de cotação/O.S., loja, medida, marca e código (nada de cliente). Não grava nada."""
from datetime import datetime, timedelta, timezone
from collections import Counter
import httpx
import movere_api as ma
import conversao_cotacoes as cc
from resultados_atacado import da_equipe, CODIGO_553


_ORIG = cc.itens_de


def antigo(produtos, cad):
    """itens_de antes da correção (contava quantidade 0)."""
    return _ORIG([dict(p, quantidade=(p.get("quantidade") or 0) or 0.0001) for p in (produtos or [])], cad)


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
        abertas = cc.buscar(cli, tok, lojas, [(5, ini, hoje)])
    cont = {"fora_atacado": 0, "fora_tipo_preco": 0, "sem_pneu": 0}
    novo = cc.montar(abertas, oss, cad, ini, dict(cont), eh_at)
    orig = cc.itens_de
    cc.itens_de = antigo
    velho = cc.montar(abertas, oss, cad, ini, dict(cont), eh_at)
    cc.itens_de = orig
    print(f"📅 cotações de {ini:%d/%m/%Y} a {hoje:%d/%m/%Y}")
    for nome, d in (("ANTES", velho), ("DEPOIS", novo)):
        n = Counter(l["situacao"] for l in d.values())
        print(f"{nome}: {len(d)} cotações · pendentes {n['pendente']} · O.S. {n['os']} · vendas {n['venda']}")
    mud = []
    for cot, v in velho.items():
        nv = novo.get(cot)
        if v["situacao"] == "pendente" and (nv or {}).get("situacao", "pendente") == "pendente":
            if nv and v["itens"] != nv["itens"]:
                mud.append(("cotação aberta", cot, v, nv))
            continue
        if not nv or v["itens"] != nv["itens"]:
            mud.append(("O.S./venda", cot, v, nv))
    tipos = Counter(t for t, *_ in mud)
    print(f"\n🔧 Registros que mudam com a correção: {len(mud)} ({dict(tipos)})")
    sai = sum(1 for _, _, v, nv in mud if not nv)
    print(f"   saem da análise (só tinham pneu com quantidade 0): {sai}")
    marca_err = Counter()
    for _, _, v, nv in mud:
        if nv:
            for i in v["itens"]:
                if i["c"] not in {x["c"] for x in nv["itens"]}:
                    marca_err[(i["m"], i["b"] or "Sem marca")] += 1
    print("   pneus que eram contados errado (medida · marca: vezes):")
    for (m, b), q in marca_err.most_common(25):
        print(f"     · {m} · {b}: {q}")
    print("\n📋 Exemplos (até 15):")
    for t, cot, v, nv in mud[:15]:
        f = lambda d: ", ".join(f"{i['m']} {i['b']} ({i['c']}) x{i['q']:g}" for i in d["itens"]) if d else "(sai: sem pneu)"
        print(f"   {t} · cotação {cot} · O.S. {v.get('os')} · {v['loja']}\n      antes: {f(v)}\n      depois: {f(nv)}")
    x = novo.get("973125")
    print("\n🔎 Cotação 973125 (O.S. 105836, PARINTINS) depois:", x and [(i['m'], i['b'], i['c'], i['q']) for i in x['itens']], x and x["situacao"])


if __name__ == "__main__":
    main()
