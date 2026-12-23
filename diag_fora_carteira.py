"""Diagnóstico 95 (só leitura, nada é gravado): vendas de dezembro dos vendedores do Truck para clientes FORA da carteira.
Compara o "Faturamento no mês" da Carteira de Clientes 2.0 (compras dos clientes da carteira) com as notas emitidas
pelos vendedores do Truck (o que o relatório do Movere costuma somar). Só totais: nada de código, nome nem telefone de cliente (o registro do GitHub é público)."""
import os
from collections import defaultdict
from datetime import date, datetime

import httpx

import movere_api as ma
from carteira_truck import PVH, Supa, nomes_lojas, compra_de

def brl(v):
    return ("R$ {:,.2f}".format(v)).replace(",", "X").replace(".", ",").replace("X", ".")

def main():
    chave = os.environ["SUPABASE_SERVICE_KEY"].strip()
    hoje = datetime.now(PVH).date()
    ini = hoje.replace(day=1)
    with httpx.Client(timeout=180) as cli:
        sb = Supa(cli, chave, True)
        vend = {v["cod"]: (v.get("apelido") or v["nome"]) for v in sb.get("carteira_truck_vendedores", "select=cod,nome,apelido")}
        cart = {c["cod_cliente"]: c.get("vendedor_cod") for c in sb.get("carteira_truck", "select=cod_cliente,vendedor_cod&cod_cliente=gt.0")}
        painel = sum(float(x.get("valor") or 0) for x in sb.get("carteira_truck_compras", f"select=valor&dia=gte.{ini.isoformat()}"))
        print(f"👔 {len(vend)} vendedores do Truck · 👥 {len(cart)} clientes na carteira · período {ini:%d/%m} a {hoje:%d/%m/%Y}")
        tok = ma.login(cli)
        nomes = nomes_lojas(cli, tok)
        brutas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje, lojas_=list(nomes), dias_por_parte=3, trabalhadores=8)
    print(f"🧾 {len(brutas)} notas lidas de {len(nomes)} lojas")
    vistos = set()
    por_vend = defaultdict(lambda: defaultdict(float)); qtd = defaultdict(lambda: defaultdict(int))
    fora_cli = defaultdict(lambda: [0, 0.0, set()])
    cart_outros = defaultdict(float); cart_lojas = defaultdict(float)
    soma_cart = 0.0; nomes_vend_outros = {}
    ALVO = os.environ.get('ALVO', '187187')
    al = defaultdict(float); alq = defaultdict(int); al_lojas = defaultdict(float)
    for x in brutas:
        nf = x.get("NF") or x.get("nf") or x
        chave_n = (str(x.get("_loja") or ""), str(nf.get("idnotafiscal") or ""))
        if chave_n in vistos:
            continue
        vistos.add(chave_n)
        tipo = ma.tipo_nota(nf)
        if tipo not in ("venda", "devolucao"):
            continue
        cm = nf.get("Comercial") or {}
        vcod = str(cm.get("idvendedor") or "").strip()
        valor = float(ma.numero(nf.get("valortotalnota")) if hasattr(ma, "numero") else 0) if False else 0.0
        try:
            valor = float(str(nf.get("valortotalnota") or cm.get("valortotalnota") or 0).replace(",", "."))
        except ValueError:
            valor = 0.0
        cl = nf.get("Cliente") or {}
        ccod = str(cl.get("idclifor") or "").strip()
        ccod = int(ccod) if ccod.isdigit() else None
        loja = nomes.get(chave_n[0], chave_n[0])
        if tipo == "venda" and ccod in cart and cart[ccod] == ALVO:
            k2 = "painel_propria" if vcod == ALVO else ("painel_outro_truck" if vcod in vend else "painel_fora_truck")
            al[k2] += valor; alq[k2] += 1; al[k2 + "|" + loja] += valor
        if tipo == "venda" and vcod == ALVO:
            k3 = "nota_propria" if ccod in cart and cart[ccod] == ALVO else ("nota_outro_truck" if ccod in cart else "nota_fora")
            al[k3] += valor; alq[k3] += 1; al_lojas[loja] += valor
        if tipo == "venda" and ccod in cart:
            soma_cart += valor; cart_lojas[loja] += valor
            if vcod not in vend:
                cart_outros[vcod] += valor
                nomes_vend_outros[vcod] = str(cm.get("nomevendedor") or cm.get("vendedor") or "").strip()[:40]
        if vcod not in vend:
            continue
        if tipo == "devolucao":
            por_vend[vcod]["devol"] += valor; qtd[vcod]["devol"] += 1
            continue
        por_vend[vcod]["total"] += valor; qtd[vcod]["total"] += 1
        if ccod is None or ccod in (0, 1):
            k = "sem_cad"
        elif ccod not in cart:
            k = "fora"
            f = fora_cli[ccod]; f[0] += 1; f[1] += valor; f[2].add(vend[vcod])
        elif cart[ccod] == vcod:
            k = "propria"
        else:
            k = "outro_truck"
        por_vend[vcod][k] += valor; qtd[vcod][k] += 1
    print(f"\n💰 Painel hoje (carteira_truck_compras desde {ini:%d/%m}): {brl(painel)}")
    print(f"💰 Recalculado agora pela API (vendas dos clientes da carteira, qualquer vendedor/loja): {brl(soma_cart)}")
    T = defaultdict(float); Q = defaultdict(int)
    print("\n=== Notas de VENDA emitidas pelos vendedores do Truck (vendedor da nota) ===")
    print("Vendedor | Total | Clientes da própria carteira | Carteira de outro vendedor do Truck | Fora da carteira | Sem cadastro (cód 0/1/vazio) | Devoluções")
    for v in sorted(por_vend, key=lambda v: -por_vend[v]["total"]):
        d, q = por_vend[v], qtd[v]
        for k in d: T[k] += d[k]
        for k in q: Q[k] += q[k]
        print(f"{vend[v]} | {brl(d['total'])} ({q['total']}) | {brl(d['propria'])} ({q['propria']}) | {brl(d['outro_truck'])} ({q['outro_truck']}) | "
              f"{brl(d['fora'])} ({q['fora']}) | {brl(d['sem_cad'])} ({q['sem_cad']}) | {brl(d['devol'])} ({q['devol']})")
    print(f"TOTAL | {brl(T['total'])} ({Q['total']}) | {brl(T['propria'])} ({Q['propria']}) | {brl(T['outro_truck'])} ({Q['outro_truck']}) | "
          f"{brl(T['fora'])} ({Q['fora']}) | {brl(T['sem_cad'])} ({Q['sem_cad']}) | {brl(T['devol'])} ({Q['devol']})")
    print(f"Total menos devoluções: {brl(T['total'] - T['devol'])}")
    print("\n=== Clientes FORA da carteira (só contagens, sem código nem nome) ===")
    faixas = [(0, 1000), (1000, 5000), (5000, 20000), (20000, 10**12)]
    for a, b in faixas:
        sel = [v for (n, v, q) in fora_cli.values() if a <= v < b]
        print(f"compraram entre {brl(a)} e {brl(b) if b < 10**12 else 'mais'}: {len(sel)} clientes · {brl(sum(sel))}")
    print(f"... {len(fora_cli)} clientes fora da carteira no total")
    print("\n=== Clientes DA carteira que compraram com vendedor que NÃO é do Truck (entra no painel, não no relatório por vendedor) ===")
    print(f"Total: {brl(sum(cart_outros.values()))}")
    for v, val in sorted(cart_outros.items(), key=lambda i: -i[1])[:15]:
        print(f"vendedor cód {v} | {brl(val)}")
    if ALVO in vend:
        print(f"\n=== {vend[ALVO]} (cód {ALVO}) · só totais ===")
        print("-- Como o RELATÓRIO 553 soma (notas emitidas por ela) --")
        print(f"Para clientes da carteira dela: {brl(al['nota_propria'])} ({alq['nota_propria']} notas)")
        print(f"Para clientes da carteira de outro vendedor do Truck: {brl(al['nota_outro_truck'])} ({alq['nota_outro_truck']} notas)")
        print(f"Para clientes FORA da carteira: {brl(al['nota_fora'])} ({alq['nota_fora']} notas)")
        print(f"TOTAL (como o 553): {brl(al['nota_propria'] + al['nota_outro_truck'] + al['nota_fora'])}")
        for l, v in sorted(al_lojas.items(), key=lambda i: -i[1]):
            print(f"   loja {l}: {brl(v)}")
        print("-- Como o PAINEL soma (compras dos clientes da carteira dela) --")
        print(f"Vendidas por ela: {brl(al['painel_propria'])} ({alq['painel_propria']} notas)")
        print(f"Vendidas por outro vendedor do Truck: {brl(al['painel_outro_truck'])} ({alq['painel_outro_truck']} notas)")
        print(f"Vendidas por vendedor de fora do Truck: {brl(al['painel_fora_truck'])} ({alq['painel_fora_truck']} notas)")
        for k in sorted(x for x in al if "|" in x):
            print(f"   {k.split('|')[0].replace('painel_', '')} · loja {k.split('|')[1]}: {brl(al[k])}")
        print(f"TOTAL (como o painel): {brl(al['painel_propria'] + al['painel_outro_truck'] + al['painel_fora_truck'])}")
    print("\n=== Vendas dos clientes da carteira por loja ===")
    for l, val in sorted(cart_lojas.items(), key=lambda i: -i[1]):
        print(f"{l} | {brl(val)}")

if __name__ == "__main__":
    main()
