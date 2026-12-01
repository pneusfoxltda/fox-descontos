"""Diagnóstico (só leitura): o Televendas teve venda em 02/11 e 20/11 (feriados que o painel pula)? Só totais por operadora."""
from datetime import date
import httpx, movere_api as ma
import televendas_api as tv
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    for d in (date(2026, 11, 2), date(2026, 11, 20)):
        notas, os_ = tv.buscar(cli, tok, d, d)
        os_op = tv.operador_das_os(os_, {o["codigo"] for o in tv.OPERADORES})
        dados = tv.montar(notas, os_op, [d])
        print(f"{d:%d/%m}: notas {len(notas)} · " + " · ".join(
            f"{o['nome']} R$ {sum(v['valor'] for (dd, c), v in dados.items() if c == o['codigo']):,.2f}" for o in tv.OPERADORES))
