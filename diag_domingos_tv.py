"""Diag 92 (só leitura): vendas do televendas em dias SEM expediente (domingos e feriados de dez/2026) que o robô não lê hoje.
Só totais por operadora (nada de cliente)."""
import os, httpx
from datetime import date
import movere_api as ma, televendas_api as ta
from televendas_config import OPERADORES
DIAS = [date.fromisoformat(d) for d in (os.environ.get("DIAS") or "2026-12-06,2026-12-13,2026-12-20").split(",")]
print("Feriados nacionais de dez/2026 que o robô pula:", [d.strftime("%d/%m") for d in sorted(ta.FERIADOS) if d.year == 2026 and d.month == 12] if ta.FERIADOS else "lista vazia")
with httpx.Client(timeout=180) as cli:
    tok = ma.login(cli)
    total = 0.0
    for DIA in DIAS:
        notas, os_ = ta.buscar(cli, tok, DIA, DIA)
        vendas = [x for x in notas if ma.tipo_nota(x.get("NF") or x) == "venda" and ma._dia((x.get("NF") or x).get("dtaemissao")) == DIA]
        lojas = sorted({str(x.get("_loja")) for x in vendas})
        os_op = ta.operador_das_os(os_, {o["codigo"] for o in OPERADORES})
        dados = ta.montar(notas, os_op, [DIA])
        tot = sum(v["valor"] for v in dados.values())
        total += tot
        print(f"\n📅 {DIA:%d/%m/%Y} ({['seg','ter','qua','qui','sex','sáb','dom'][DIA.weekday()]}): vendas nas lojas {len(vendas)} (lojas {', '.join(lojas) or 'nenhuma'}) · do televendas R$ {tot:,.2f}")
        for op in OPERADORES:
            r = dados.get((DIA.isoformat(), op["codigo"]))
            if r and r["valor"]:
                print(f"   {op['nome']:16} R$ {r['valor']:>10,.2f} · clientes {len({k[0] for k in r['itens']})}")
    print(f"\n💰 Total do televendas nesses dias (hoje fora do painel): R$ {total:,.2f}")
