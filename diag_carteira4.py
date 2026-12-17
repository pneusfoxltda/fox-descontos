"""Diagnóstico SÓ LEITURA (parte 87): nomes dos campos do orçamento (ConsultaOrcamentos) e da nota, para a Carteira Truck.
Só nomes de campos; valores só de campos de pagamento/parcela/condição/loja/status (nada de cliente)."""
import re
from datetime import date, timedelta
from collections import Counter
import httpx
import movere_api as ma

OK = re.compile(r"pagament|parcel|condic|forma|status|tipo|prazo|vencim", re.I)


def achatar(x, pre=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from achatar(v, f"{pre}{k}.")
    elif isinstance(x, list):
        for v in x[:2]:
            yield from achatar(v, f"{pre}[].")
    else:
        yield pre[:-1], x


def mostra(nome, regs):
    print(f"\n🧾 {nome}: {len(regs)} registros")
    vals = {}
    chaves = Counter()
    for r in regs:
        for k, v in achatar(r):
            chaves[k] += 1
            if OK.search(k.split(".")[-1]) and not re.search(r"nome|fone|cpf|email|ender", k, re.I):
                vals.setdefault(k, Counter())[str(v)[:40]] += 1
    for k in sorted(chaves):
        print(f"   {k}: {chaves[k]}" + (f" · {vals[k].most_common(6)}" if k in vals else ""))


def main():
    with httpx.Client(timeout=300) as cli:
        tok = ma.login(cli)
        lojas = ma.lojas(cli, tok)
        print("lojas:", lojas)
        fim = date.today(); ini = fim - timedelta(days=2)
        for st in (5, 1):
            regs = []
            for lj in lojas[:6]:
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": lj, "emissaoInicial": ini.isoformat(), "emissaoFinal": fim.isoformat(), "status": st, "pagina": 1}))
                regs += [x.get("orcamento") or x for x in l[:10]]
                if len(regs) >= 30:
                    break
            mostra(f"ConsultaOrcamentos status {st}", regs)
        notas = []
        for lj in lojas[:4]:
            notas += ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": lj, "emissaoInicial": ini.isoformat(), "emissaoFinal": fim.isoformat(), "pagina": 1}))[:10]
        mostra("NotasFiscaisEmitidas", notas)


if __name__ == "__main__":
    main()
