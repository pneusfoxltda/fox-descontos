"""
diag_api_varejo.py · Diagnóstico: dá para trocar a rotina 553 (lenta) pela API do Movere nos Resultados?
=======================================================================================================
Só LÊ, não grava nada. O registro do GitHub é PÚBLICO: aqui só aparecem tempos, contagens, nomes de CAMPOS e
os nomes das tabelas de preço (ex.: "2 ATACADO"). Nunca nome/telefone de cliente nem valores.
Mede:
  1) quanto tempo a API leva para trazer as notas de ontem e de hoje de todas as lojas;
  2) quais campos a nota (NF, Comercial, Produtos) e a O.S. (ConsultaOrcamentos) trazem, procurando
     VENDEDOR e TABELA DE PREÇO (o que separa Varejo de Atacado);
  3) a lista de endereços da API (documentação pública do Swagger), procurando outro que traga isso.
"""
import os, re, time
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma

PROCURAR = re.compile(r"vend|tabel|tabprec|preco|preço|price|operad|funcion|colab|represent|famil|grupo|segment|canal|fatur|comiss|meta|cliente|lead|cotac|orcament|usuario|ia\b", re.I)
TZ = timezone(timedelta(hours=-4))


def chaves(obj, prefixo="", out=None, nivel=0):
    """Todos os nomes de campos (com o caminho), sem valores."""
    out = out if out is not None else {}
    if isinstance(obj, dict) and nivel < 4:
        for k, v in obj.items():
            caminho = f"{prefixo}.{k}" if prefixo else k
            tipo = type(v).__name__
            out.setdefault(caminho, set()).add(tipo)
            if isinstance(v, dict):
                chaves(v, caminho, out, nivel + 1)
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                chaves(v[0], caminho + "[]", out, nivel + 1)
    return out


def mostrar_campos(titulo, exemplos):
    todas = {}
    for e in exemplos[:50]:
        for k, t in chaves(e).items():
            todas.setdefault(k, set()).update(t)
    print(f"\n📋 {titulo}: {len(todas)} campos")
    for k in sorted(todas):
        marca = "  ⭐" if PROCURAR.search(k.split(".")[-1]) else ""
        print(f"   {k} ({'/'.join(sorted(todas[k]))}){marca}")
    return todas


def valores_seguros(exemplos, campo_regex):
    """Valores distintos só de campos de TABELA DE PREÇO / FAMÍLIA (não são dados de cliente)."""
    vals = {}
    def andar(o, caminho=""):
        if isinstance(o, dict):
            for k, v in o.items():
                c = f"{caminho}.{k}" if caminho else k
                if isinstance(v, (dict, list)):
                    andar(v, c)
                elif re.search(campo_regex, k, re.I) and v not in (None, ""):
                    vals.setdefault(c, {}).setdefault(str(v)[:40], 0)
                    vals[c][str(v)[:40]] += 1
        elif isinstance(o, list):
            for x in o[:200]:
                andar(x, caminho + "[]")
    for e in exemplos:
        andar(e)
    return vals


def main():
    if not ma.configurada():
        print("❌ Faltam os segredos MOVERE_API_*"); return 1
    hoje = datetime.now(TZ).date()
    ontem = hoje - timedelta(days=1)
    if ontem.weekday() == 6:
        ontem -= timedelta(days=1)
    with httpx.Client(timeout=120) as cli:
        # 3) Endereços da API (documentação pública)
        for doc in ("movere-api", "movere-inteligente"):
            try:
                j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
                caminhos = sorted((j.get("paths") or {}).keys())
                print(f"\n🗺️ Swagger {doc}: {len(caminhos)} endereços")
                for c in caminhos:
                    metodos = ",".join(m.upper() for m in (j["paths"][c] or {}).keys())
                    print(f"   {metodos:10} {c}{'  ⭐' if PROCURAR.search(c) else ''}")
                # Detalhe dos endereços que falam de vendedor / faturamento / tabela: parâmetros e campos da resposta
                defs = j.get("definitions") or (j.get("components") or {}).get("schemas") or {}
                def campos_def(ref, nivel=0):
                    nome = str(ref).split("/")[-1]
                    d = defs.get(nome) or {}
                    out = []
                    for k, v in (d.get("properties") or {}).items():
                        out.append(k)
                        r2 = v.get("$ref") or (v.get("items") or {}).get("$ref")
                        if r2 and nivel < 2:
                            out += [f"{k}.{x}" for x in campos_def(r2, nivel + 1)]
                    return out
                for c in caminhos:
                    if not PROCURAR.search(c):
                        continue
                    for metodo, op in (j["paths"][c] or {}).items():
                        params = [f"{x.get('name')}{'*' if x.get('required') else ''}" for x in (op.get("parameters") or [])]
                        resp = ((op.get("responses") or {}).get("200") or {}).get("schema") or {}
                        ref = resp.get("$ref") or (resp.get("items") or {}).get("$ref")
                        cps = campos_def(ref) if ref else []
                        print(f"\n   🔎 {metodo.upper()} {c}\n      parâmetros: {', '.join(params) or '(nenhum)'}")
                        if op.get("summary"):
                            print(f"      resumo: {str(op['summary'])[:150]}")
                        if cps:
                            print(f"      campos da resposta ({len(cps)}): {', '.join(cps[:80])}")
            except Exception as e:
                print(f"⚠️ Swagger {doc}: {type(e).__name__}")

        t0 = time.monotonic()
        tok = ma.login(cli)
        print(f"\n🔑 Login na API: {time.monotonic() - t0:.1f}s")
        t0 = time.monotonic()
        lojas = ma.lojas(cli, tok)
        print(f"🏪 Lojas: {len(lojas)} ({time.monotonic() - t0:.1f}s)")

        # 1) Tempo das notas de ontem e de hoje (todas as lojas), guardando a nota inteira para ver os campos
        brutas = []
        for nome, d1, d2 in (("ontem", ontem, ontem), ("hoje", hoje, hoje)):
            t0, n, pags = time.monotonic(), 0, 0
            for loja in lojas:
                for p in range(1, 400):
                    l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas",
                                          {"codigoLoja": loja, "emissaoInicial": d1.isoformat(), "emissaoFinal": d2.isoformat(), "pagina": p}))
                    pags += 1
                    n += len(l)
                    if nome == "ontem":
                        brutas += l
                    if len(l) < ma.POR_PAGINA:
                        break
            vendas = sum(1 for x in brutas if ma.tipo_nota(x.get("NF") or x) == "venda") if nome == "ontem" else None
            print(f"⏱️ Notas de {nome} ({d1:%d/%m}): {n} notas em {pags} página(s), {time.monotonic() - t0:.1f}s"
                  + (f" · vendas: {vendas}" if vendas is not None else ""))

        # 2) Campos da nota e da O.S.
        mostrar_campos("Campos da NOTA (NotasFiscaisEmitidas)", brutas)
        t0 = time.monotonic()
        os_ = []
        for loja in lojas:
            l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos",
                                  {"codigoLoja": loja, "emissaoInicial": ontem.isoformat(), "emissaoFinal": ontem.isoformat(),
                                   "status": 2, "pagina": 1}))
            os_ += l
        print(f"\n⏱️ O.S. de ontem (1ª página de cada loja): {len(os_)} em {time.monotonic() - t0:.1f}s")
        mostrar_campos("Campos da O.S. (ConsultaOrcamentos)", os_)

        # Cotações/orçamentos em QUALQUER situação (sem filtro de status) e por status, para ver operador/vendedor/tabela
        t0 = time.monotonic()
        todos, por_status = [], {}
        for loja in lojas:
            for p in range(1, 6):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos",
                                      {"codigoLoja": loja, "emissaoInicial": ontem.isoformat(), "emissaoFinal": ontem.isoformat(), "pagina": p}))
                todos += l
                if len(l) < ma.POR_PAGINA:
                    break
        for x in todos:
            o = x.get("orcamento") or x
            k = f"{o.get('status', o.get('situacao', '?'))}"
            por_status[k] = por_status.get(k, 0) + 1
        print(f"\n⏱️ Cotações/orçamentos de ontem (todas as situações, até 5 páginas por loja): {len(todos)} em {time.monotonic() - t0:.1f}s · por status: {por_status}")
        mostrar_campos("Campos das COTAÇÕES/ORÇAMENTOS (ConsultaOrcamentos sem status)", todos)
        os_ = os_ + todos

        # Tabelas de preço / famílias que aparecerem (nomes de tabela, não são dados de cliente)
        for titulo, ex in (("NOTA", brutas), ("O.S.", os_)):
            v = valores_seguros(ex, r"tabel|tabprec|famil|segment|canal")
            for campo, cont in v.items():
                print(f"\n🏷️ {titulo} · {campo}: {len(cont)} valores diferentes")
                for k, q in sorted(cont.items(), key=lambda x: -x[1])[:25]:
                    print(f"   {q:5} × {k}")
            # Vendedor: só quantos valores diferentes e se vem preenchido (sem mostrar nomes)
            vv = valores_seguros(ex, r"vend|operad|funcion|colab|represent|usuario|criad|digitad")
            for campo, cont in vv.items():
                print(f"👤 {titulo} · {campo}: preenchido em {sum(cont.values())} · {len(cont)} pessoas/códigos diferentes")
            cc = valores_seguros(ex, r"^(cod|id).*client|client.*(cod|id)$")
            for campo, cont in cc.items():
                print(f"🧾 {titulo} · {campo}: código do cliente preenchido em {sum(cont.values())} ({len(cont)} clientes diferentes)")
    print("\n✅ Fim do diagnóstico (nada foi gravado).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
