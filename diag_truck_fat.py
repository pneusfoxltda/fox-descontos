"""Diagnóstico (só leitura, nada gravado): por que o 💰 Faturamento no mês da Carteira 2.0 não bate com o resultado da Bel?
TI, 30/12/2026. Imprime só nomes de vendedores e totais (o registro do GitHub é público: nada de cliente)."""
import os
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import carteira_truck as ct

PVH = timezone(timedelta(hours=-4))
RX_TRUCK = re.compile(r"\b(17[.,]5|19[.,]5|22[.,]5|24[.,]5)\b|\b(9|10|11|12)[.,]?00\s*-?\s*R?\s*20\b|\b1[01]00R20\b")


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def main():
    hoje = datetime.now(PVH).date()
    ini = hoje.replace(day=1)
    with httpx.Client(timeout=180) as cli:
        sb = ct.Supa(cli, os.environ["SUPABASE_SERVICE_KEY"], True)
        vend = {v["cod"]: (v.get("apelido") or v["nome"]) for v in sb.get("carteira_truck_vendedores", "select=cod,nome,apelido,ativo")
                if v.get("ativo") is not False}
        todos_cad = {v["cod"]: (v.get("apelido") or v["nome"], v.get("ativo")) for v in sb.get("carteira_truck_vendedores", "select=cod,nome,apelido,ativo")}
        print(f"👔 {len(vend)} ativos · {len(todos_cad)} cadastrados em carteira_truck_vendedores")
        for c, (n, a) in sorted(todos_cad.items(), key=lambda x: x[1][0]):
            if a is False:
                print(f"   ⚪ inativo: {n} ({c})")
        tok = ma.login(cli)
        nomes = ct.nomes_lojas(cli, tok)
        print(f"🏬 {len(nomes)} lojas ativas na API")
        try:
            cods_linha = ct.itens_cont(cli, tok) or set()
        except Exception as e:
            print(f"⚠️ cadastro das famílias: {type(e).__name__}")
            cods_linha = set()
        print(f"🔢 itens da linha Truck (famílias do Cont.): {len(cods_linha)}")
        brutas = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", ini, hoje, lojas_=list(nomes), dias_por_parte=3, trabalhadores=8)
        print(f"🧾 {len(brutas)} notas lidas de {ini:%d/%m} a {hoje:%d/%m}")

        por_v = defaultdict(lambda: defaultdict(float))
        por_dia = defaultdict(float)
        outros = defaultdict(lambda: defaultdict(float))
        sem_vend = defaultdict(float)
        for x in brutas:
            nf = x.get("NF") or x.get("nf") or x
            cm = nf.get("Comercial") or {}
            cod = str(cm.get("idvendedor") or "").strip()
            nomev = " ".join(str(cm.get("nomevendedor") or "").split()).title()
            val = abs(float(nf.get("valortotalnota") or 0))
            d = str(nf.get("descricaoentradaesaida") or "").upper()
            dia = ma._dia(nf.get("dtaemissao"))
            canc = ma.cancelada(nf)
            tipo = ma.tipo_nota(nf)
            prods = nf.get("Produtos") or []
            tot_it = sum(float(p.get("valortotalitem") or 0) for p in prods)
            linha = sum(float(p.get("valortotalitem") or 0) for p in prods if str(p.get("codigo")) in cods_linha)
            medtruck = sum(float(p.get("valortotalitem") or 0) for p in prods if RX_TRUCK.search(str(p.get("descricao") or "")))
            if cod in vend:
                r = por_v[vend[cod]]
                if canc and "VENDA" in d and "DEVOLU" not in d and "REMESSA" not in d:
                    r["canceladas"] += val; r["n_canc"] += 1
                elif tipo == "venda":
                    r["venda"] += val; r["n"] += 1; r["itens"] += tot_it; r["linha"] += linha
                    if dia:
                        por_dia[dia] += val
                elif tipo == "devolucao":
                    r["devol"] += val
                elif "REMESSA" in d and not canc:
                    r["remessa"] += val
                elif not canc:
                    r["outra"] += val
                    r["outras_desc"] = 0
            elif tipo == "venda" and (linha or medtruck):
                k = f"{nomev or '?'} ({cod or 's/ cód'})"
                o = outros[k]
                o["linha"] += linha; o["medtruck"] += medtruck; o["venda"] += val; o["n"] += 1
            if tipo == "venda" and not cod:
                sem_vend[nomes.get(str(x.get("_loja")), "?")] += val

        print("\n=== Vendedores do Truck (o que o painel soma: venda − devolução) ===")
        T = defaultdict(float)
        for n, r in sorted(por_v.items(), key=lambda x: -x[1]["venda"]):
            liq = r["venda"] - r["devol"]
            for k in ("venda", "devol", "canceladas", "remessa", "outra", "linha", "itens"):
                T[k] += r[k]
            print(f"  {n:12s} vendas {brl(r['venda']):>18s} ({int(r['n'])}) · devol {brl(r['devol']):>14s} · líquido {brl(liq):>18s}"
                  f" · canceladas {brl(r['canceladas'])} ({int(r['n_canc'])}) · remessa {brl(r['remessa'])} · outras {brl(r['outra'])}"
                  f" · só itens linha Truck {brl(r['linha'])}")
        faltou = sorted(set(vend.values()) - set(por_v))
        if faltou:
            print(f"  sem nota no mês: {', '.join(faltou)}")
        print(f"  TOTAL vendas {brl(T['venda'])} − devol {brl(T['devol'])} = {brl(T['venda'] - T['devol'])}")
        print(f"  + canceladas {brl(T['canceladas'])} → {brl(T['venda'] - T['devol'] + T['canceladas'])}")
        print(f"  + remessas {brl(T['remessa'])} · outras saídas {brl(T['outra'])}")
        print(f"  soma dos itens (sem frete/impostos da nota) {brl(T['itens'])} · só itens da linha Truck {brl(T['linha'])}")
        print(f"  vendas sem devolução até ontem ({hoje - timedelta(days=1):%d/%m}): {brl(sum(v for d, v in por_dia.items() if d < hoje))}")
        print(f"  vendas de hoje: {brl(por_dia.get(hoje, 0))}")

        alvo = 3297315.81
        print(f"\n🎯 Resultado da Bel {brl(alvo)} · diferença p/ o líquido: {brl(alvo - (T['venda'] - T['devol']))}")

        print("\n=== Vendedores FORA da lista que venderam itens de caminhão (top 25) ===")
        for k, o in sorted(outros.items(), key=lambda x: -max(x[1]["linha"], x[1]["medtruck"]))[:25]:
            print(f"  {k:40s} itens linha Truck {brl(o['linha']):>16s} · medida de caminhão {brl(o['medtruck']):>16s} · notas {int(o['n'])} (total {brl(o['venda'])})")
        if sem_vend:
            print("\nVendas sem vendedor na nota, por loja: " + " · ".join(f"{k} {brl(v)}" for k, v in sorted(sem_vend.items(), key=lambda x: -x[1])))

        try:
            pn = sb.get("carteira_truck_vendas", f"select=valor&dia=gte.{ini.isoformat()}")
            print(f"\n📊 No banco (o que o painel lê): {len(pn)} notas · {brl(sum(float(x['valor'] or 0) for x in pn))}")
        except Exception as e:
            print(f"⚠️ banco: {type(e).__name__}")


if __name__ == "__main__":
    main()
