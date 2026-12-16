"""Diagnóstico SÓ LEITURA: produtos de uma O.S. na ConsultaOrcamentos × produtos da nota (NotasFiscaisEmitidas).
Mostra só código, descrição e quantidade dos produtos (nada de cliente)."""
import os
from datetime import date
import httpx
import movere_api as ma

LOJA = os.environ.get("LOJA", "201")
OS_ = os.environ.get("OS", "105836")
COT = os.environ.get("COT", "973125")
NOTA = os.environ.get("NOTA", "398580")
INI, FIM = date(2026, 12, 1), date(2026, 12, 16)


def prods(lst):
    for p in lst or []:
        print(f"     · {p.get('codigo') or p.get('codigoItem') or p.get('iditem')} | {str(p.get('descricao') or p.get('descricaoItem') or '')[:60]} | qtd {p.get('quantidade')}"
              f" | campos: {', '.join(k for k in sorted(p) if 'custo' not in k.lower())}")


def main():
    with httpx.Client(timeout=240) as cli:
        tok = ma.login(cli)
        for st in (5, 1, 2):
            n = 0
            for p in range(1, 300):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": LOJA, "emissaoInicial": INI.isoformat(),
                                                                           "emissaoFinal": FIM.isoformat(), "status": st, "pagina": p}))
                for x in l:
                    o = x.get("orcamento") or x
                    if str(o.get("idorcamento")) == OS_ or str(o.get("idcotacao")) == COT:
                        n += 1
                        print(f"\n📄 ConsultaOrcamentos status {st}: O.S. {o.get('idorcamento')} · cotação {o.get('idcotacao')} · criação cotação {o.get('dtcriacaocotacao')}"
                              f" · valor {o.get('valortotalorcamento')}")
                        print(f"   campos do orçamento: {', '.join(k for k in sorted(o) if k not in ('cliente',) and 'custo' not in k.lower())}")
                        for k in sorted(o):
                            if isinstance(o[k], list) and k != "cliente":
                                print(f"   lista '{k}' ({len(o[k])}):"); prods(o[k])
                if len(l) < ma.POR_PAGINA:
                    break
            print(f"status {st}: {n} registro(s) com O.S. {OS_} ou cotação {COT}")
        for p in range(1, 300):
            l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": LOJA, "emissaoInicial": "2026-12-14",
                                                                         "emissaoFinal": "2026-12-14", "pagina": p}))
            for x in l:
                nf = x.get("NF") or x
                if NOTA in str(nf.get("numeronota") or nf.get("idnotafiscal") or nf.get("numero") or "") or NOTA in str(x)[:400]:
                    print(f"\n🧾 Nota {NOTA}: comercial {(x.get('Comercial') or {}).get('idorcamento')}")
                    for k in sorted(x):
                        if isinstance(x[k], list):
                            print(f"   lista '{k}' ({len(x[k])}):"); prods(x[k])
            if len(l) < ma.POR_PAGINA:
                break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
