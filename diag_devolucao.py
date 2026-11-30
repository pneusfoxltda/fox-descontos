"""Diagnóstico (só leitura): devoluções do Atacado que o BI tem e a API (NotasFiscaisEmitidas) não.
Casos do TI (30/11/2026): cliente 326147 nota 7480 em 27/11 e cliente 263197 nota 10040 em 23/11, loja JI-PARANA.
Hipótese: cliente empresa emite a própria nota de devolução (nota de entrada de terceiros), que não é "emitida" pela Fox.
Imprime só códigos, números, valores e campos (nunca nome nem telefone de cliente)."""
import json
from datetime import date
import httpx
import movere_api as ma

CLIS = {"326147", "263197"}
NOTAS = {"7480", "10040"}

with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    # 1) Swagger: rotas que falam de entrada / devolução / compra
    for doc in ("movere-api", "movere-inteligente"):
        try:
            r = cli.get(f"{ma.BASE}/swagger/docs/{doc}", timeout=60)
            j = r.json()
            ps = sorted(j.get("paths", {}).keys())
            print(f"\n== Swagger {doc}: {len(ps)} rotas")
            for p in ps:
                if any(k in p.lower() for k in ("entrada", "devol", "compra", "nota", "fiscal", "nf", "movimen", "estoque")):
                    met = list(j["paths"][p].keys())
                    pars = [q.get("name") for m in j["paths"][p].values() if isinstance(m, dict) for q in m.get("parameters", [])]
                    print(f"   {p}  {met}  params={pars}")
        except Exception as e:
            print(f"Swagger {doc}: {type(e).__name__} {e}")

    # 2) As notas da API no período, em todas as lojas: procura os 2 clientes e as 2 notas
    lojas = ma.lojas(cli, tok)
    print("\nLojas:", lojas)
    ns = ma.buscar_paralelo(cli, tok, "/api/NotasFiscaisEmitidas", date(2026, 11, 1), date(2026, 11, 30))
    print(f"Notas emitidas em nov: {len(ns)}")
    tipos = {}
    for x in ns:
        nf = x.get("NF") or x
        d = str(nf.get("descricaoentradaesaida") or "")
        tipos[d] = tipos.get(d, 0) + 1
    print("Descrições de entrada/saída:", json.dumps(tipos, ensure_ascii=False, indent=1))
    for x in ns:
        nf = x.get("NF") or x
        cl = nf.get("Cliente") or {}
        cm = nf.get("Comercial") or {}
        num = {str(nf.get(k)) for k in nf if "nota" in k.lower() or k.lower() in ("numero", "numeronf", "nf")}
        if str(cl.get("idclifor") or "").strip() in CLIS or (num & NOTAS):
            print(f"  loja {x.get('_loja')} · cli {cl.get('idclifor')} · idnotafiscal {nf.get('idnotafiscal')} · emissão {nf.get('dtaemissao')}"
                  f" · {nf.get('descricaoentradaesaida')} · R$ {nf.get('valortotalnota')} · vend {cm.get('nomevendedor')} ({cm.get('idvendedor')})"
                  f" · O.S. {cm.get('idorcamento')} · tipo {cm.get('tipopreco')} · cancelada {ma.cancelada(nf)}")
    # Devoluções que vieram: quantas com vendedor
    dev = [x.get("NF") or x for x in ns if ma.tipo_nota(x.get("NF") or x) == "devolucao"]
    print(f"\nDevoluções na API em nov: {len(dev)} · com vendedor: {sum(1 for n in dev if (n.get('Comercial') or {}).get('nomevendedor'))}")
    if dev:
        print("Campos de uma devolução:", sorted(dev[0].keys()))
        print("Comercial:", json.dumps({k: v for k, v in (dev[0].get('Comercial') or {}).items()}, ensure_ascii=False)[:600])

    # 3) Rotas de entrada (tentativa, só GET): as que o Swagger listar
    for rota in ("/api/NotasFiscaisEntrada", "/api/NotasFiscaisDeEntrada", "/api/NotasFiscaisRecebidas", "/api/NotasEntrada",
                 "/api/DevolucoesDeVenda", "/api/NotasFiscaisDevolucao"):
        try:
            r = cli.get(f"{ma.BASE}{rota}", headers={"Authorization": f"Bearer {tok}"},
                        params={"codigoLoja": "4", "emissaoInicial": "2026-11-20", "emissaoFinal": "2026-11-28", "pagina": 1}, timeout=120)
            print(f"{rota}: HTTP {r.status_code} · {r.text[:200]!r}")
        except Exception as e:
            print(f"{rota}: {type(e).__name__}")
