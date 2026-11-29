"""
diag_api_varejo2.py · Parte 2 do diagnóstico: a API do Movere bate com a rotina 553 no Varejo?
==============================================================================================
Só LÊ. Registro PÚBLICO: só códigos/nomes de tabelas de preço, contagens e DIFERENÇAS EM % (nunca valores, clientes,
nomes de vendedores).
  1) Tabelas de preço da API (código e nome) e quantas notas do mês usam cada código (campo Comercial.tipopreco).
  2) Varejo do mês pela API (notas de VENDA − DEVOLUÇÃO, tabelas que não são ATACADO/ATACADO PREMIUM/AMAGGI/GK), por loja,
     comparado com o retrato do mês da 553 gravado no banco (varejo_lojas, periodo 'mes'): diferença em %.
  3) Por vendedor (Comercial.idvendedor): quantos vendedores da 553 batem com a API (diferença < 1%).
  4) Operador: em quantas cotações/O.S. do mês aparece o operador (Comercial.idoperador) e quantos operadores diferentes.
  5) Atacado: tabelas 2 ATACADO + 5 ATACADO PREMIUM, por funcionário da equipe, API × 553 (diferença em %).
  6) Televendas: venda → O.S. → operador (ConsultaOrcamentos), por operador, API × painel (vendas_televendas).
"""
import os, re, time, unicodedata
from datetime import date, datetime, timedelta, timezone

import httpx

import movere_api as ma
import conferir_vendas_movere as cv
from varejo_filtros import LOJAS_VAREJO, TABELAS_FORA_VAREJO, FAMILIAS_VAREJO

TZ = timezone(timedelta(hours=-4))
norm = lambda s: " ".join(unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper().split())


def pct(a, b):
    if not b:
        return "sem 553" if a else "0 e 0"
    return f"{(a - b) / abs(b) * 100:+.2f}%"


def main():
    hoje = datetime.now(TZ).date()
    chave = os.environ.get("SUPABASE_SERVICE_KEY", "").strip()
    with httpx.Client(timeout=120) as cli:
        # Retrato do mês da 553 no banco
        mes_ini = hoje.replace(day=1)
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_lojas?select=loja,venda,dia,atualizado_em&periodo=eq.mes&mes=eq.{mes_ini.isoformat()}",
                    headers=cv._sb_headers(chave))
        r.raise_for_status()
        l553 = {x["loja"]: x for x in r.json()}
        ate = max((date.fromisoformat(str(x["dia"])[:10]) for x in l553.values() if x.get("dia")), default=hoje - timedelta(days=1))
        print(f"📸 Retrato da 553 no banco: {len(l553)} lojas, mês até {ate:%d/%m}")
        r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/varejo_vendedores?select=loja,cod,venda&periodo=eq.mes&mes=eq.{mes_ini.isoformat()}",
                    headers=cv._sb_headers(chave))
        v553 = r.json() if r.status_code == 200 else []

        tok = ma.login(cli)
        # Documentação "v1" (grupos Aplicativo Vendedor, Gestão de Leads, Integrações Inteligentes…): endereços e parâmetros
        for doc in ("v1",):
            try:
                rj = cli.get(f"{ma.BASE}/swagger/docs/{doc}", headers={"Authorization": f"Bearer {tok}"})
                j = rj.json() if rj.status_code == 200 else {}
                paths = j.get("paths") or {}
                print(f"\n🗺️ Swagger {doc}: {len(paths)} endereços (HTTP {rj.status_code})")
                for c in sorted(paths):
                    for metodo, op in (paths[c] or {}).items():
                        tags = ",".join(op.get("tags") or [])
                        params = ", ".join(f"{x.get('name')}{'*' if x.get('required') else ''}" for x in (op.get("parameters") or []))
                        print(f"   {metodo.upper():6} {c}  [{tags}]  ({params})")
            except Exception as e:
                print(f"⚠️ Swagger {doc}: {type(e).__name__}")
        tabs = ma._lista(ma._get(cli, tok, "/api/TabelasDePrecos"))
        nome_tab = {int(t["codigo"]): str(t["nome"]) for t in tabs if t.get("codigo") is not None}
        print(f"\n🏷️ Tabelas de preço na API: {len(nome_tab)}")
        for c in sorted(nome_tab):
            print(f"   {c:4} · {nome_tab[c]}")
        fora = {c for c, n in nome_tab.items() if norm(n) in {norm(x) for x in TABELAS_FORA_VAREJO}}
        print(f"   fora do Varejo: {sorted(fora)}")

        # Notas do mês das 8 lojas do Varejo
        t0, notas = time.monotonic(), []
        todas_lojas = {str(c): LOJAS_VAREJO.get(str(c), f"loja {c}") for c in ma.lojas(cli, tok)}
        for cod, loja in todas_lojas.items():
            for p in range(1, 400):
                l = ma._lista(ma._get(cli, tok, "/api/NotasFiscaisEmitidas",
                                      {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
                for x in l:
                    nf = x.get("NF") or x
                    cm = nf.get("Comercial") or {}
                    notas.append({"loja": loja, "tipo": ma.tipo_nota(nf), "tab": cm.get("tipopreco"), "vend": cm.get("idvendedor"),
                                  "nomevend": cm.get("nomevendedor"), "os": cm.get("idorcamento"),
                                  "itens": [(p_.get("codigo"), float(p_.get("valortotalitem") or 0)) for p_ in (nf.get("Produtos") or [])],
                                  "cli": (nf.get("Cliente") or {}).get("idclifor"),
                                  "valor": float(nf.get("valortotalnota") or 0), "dia": ma._dia(nf.get("dtaemissao"))})
                if len(l) < ma.POR_PAGINA:
                    break
        print(f"\n⏱️ Notas do mês (01 a {ate:%d/%m}) de {len(todas_lojas)} lojas: {len(notas)} em {time.monotonic() - t0:.0f}s")
        cont = {}
        for n in notas:
            cont[n["tab"]] = cont.get(n["tab"], 0) + 1
        print("🔢 Notas por tipopreco (código → quantas):")
        for c, q in sorted(cont.items(), key=lambda x: -x[1]):
            print(f"   {c} · {nome_tab.get(c, '?')}: {q}")

        def soma(filtro):
            s = {}
            for n in notas:
                if n["tipo"] not in ("venda", "devolucao") or not filtro(n):
                    continue
                s[n["loja"]] = s.get(n["loja"], 0.0) + (n["valor"] if n["tipo"] == "venda" else -n["valor"])
            return s
        varejo = soma(lambda n: n["tab"] not in fora)
        tudo = soma(lambda n: True)
        print("\n⚖️ Varejo do mês: API (sem as tabelas de atacado) × 553 · e API com todas as tabelas × 553")
        for loja in LOJAS_VAREJO.values():
            b = float((l553.get(loja) or {}).get("venda") or 0)
            print(f"   {loja:11} varejo: {pct(varejo.get(loja, 0), b):>9}   ·   todas as tabelas: {pct(tudo.get(loja, 0), b):>9}")

        # Por vendedor
        pv = {}
        for n in notas:
            if n["tipo"] in ("venda", "devolucao") and n["tab"] not in fora and n["vend"] is not None:
                k = (n["loja"], str(n["vend"]))
                pv[k] = pv.get(k, 0.0) + (n["valor"] if n["tipo"] == "venda" else -n["valor"])
        bate = sum(1 for v in v553 if abs(pv.get((v["loja"], str(v["cod"])), 0) - float(v["venda"] or 0)) <= max(1.0, abs(float(v["venda"] or 0)) * 0.01))
        print(f"\n👥 Vendedores da 553 no mês: {len(v553)} · batem com a API (diferença < 1%): {bate}")

        # ATACADO: tabelas 2 ATACADO + 5 ATACADO PREMIUM, só a equipe (EQUIPE_ATACADO), comparado com a 553 (atacado_vendedores)
        try:
            from resultados_atacado import apelido
            atac = {c for c, n in nome_tab.items() if norm(n) in ("ATACADO", "ATACADO PREMIUM")}
            print(f"\n📦 Atacado: tabelas {sorted(atac)} ({', '.join(nome_tab[c] for c in sorted(atac))})")
            pa = {}
            for n in notas:
                if n["tipo"] in ("venda", "devolucao") and n["tab"] in atac:
                    k = apelido(n.get("nomevend") or "") or "fora da equipe"
                    pa[k] = pa.get(k, 0.0) + (n["valor"] if n["tipo"] == "venda" else -n["valor"])
            r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/atacado_vendedores?select=nome,venda,dia&periodo=eq.mes&mes=eq.{mes_ini.isoformat()}",
                        headers=cv._sb_headers(chave))
            a553 = {x["nome"]: float(x["venda"] or 0) for x in (r.json() if r.status_code == 200 else [])}
            dia_a = max((str(x.get("dia")) for x in (r.json() if r.status_code == 200 else [])), default="?")
            print(f"   553 no banco: {len(a553)} da equipe, mês até {dia_a[:10]} (a API vai até {ate:%d/%m})")
            for nome in sorted(set(a553) | {k for k in pa if k != "fora da equipe"}):
                print(f"   {nome:13} API × 553: {pct(pa.get(nome, 0), a553.get(nome, 0))}")
            print(f"   TOTAL equipe   API × 553: {pct(sum(v for k, v in pa.items() if k != 'fora da equipe'), sum(a553.values()))}")
            print(f"   notas de atacado de quem NÃO é da equipe: {'sim' if pa.get('fora da equipe') else 'não'}")
        except Exception as e:
            print(f"⚠️ Atacado: {type(e).__name__}")

        # TELEVENDAS: venda (nota) → O.S. (idorcamento) → operador da O.S. (ConsultaOrcamentos status 2), comparado com o painel
        # Os mesmos códigos do painel (sync_televendas.OPERADORES; aquele arquivo precisa do navegador, por isso a cópia)
        OPERADORES = [{"codigo": "294862", "nome": "Graziele Garcia"}, {"codigo": "299497", "nome": "Kessya Marques"},
                      {"codigo": "286240", "nome": "Sabrina Rocha"}, {"codigo": "298172", "nome": "Ana Clara"}]
        try:
            t0, op_da_os = time.monotonic(), {}
            for cod in todas_lojas:
                for p in range(1, 400):
                    l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos",
                                          {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(),
                                           "status": 2, "pagina": p}))
                    for x in l:
                        o = x.get("orcamento") or x
                        cm = o.get("comercial") or {}
                        if o.get("idorcamento") and cm.get("idoperador"):
                            op_da_os[str(o["idorcamento"])] = str(cm["idoperador"])
                    if len(l) < ma.POR_PAGINA:
                        break
            print(f"\n🎧 Televendas: {len(op_da_os)} O.S. do mês com operador ({time.monotonic() - t0:.0f}s) · "
                  f"{len(set(op_da_os.values()))} operadores diferentes")
            codigos = {o["codigo"]: o["nome"] for o in OPERADORES}
            print(f"   códigos do painel encontrados na API: {sum(1 for c in codigos if c in set(op_da_os.values()))} de {len(codigos)}")
            pop = {}
            for n in notas:
                op = op_da_os.get(str(n.get("os") or ""))
                if op and n["tipo"] in ("venda", "devolucao"):
                    pop[op] = pop.get(op, 0.0) + (n["valor"] if n["tipo"] == "venda" else -n["valor"])
            r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/vendas_televendas?select=operador_codigo,valor_venda&nome_cliente=is.null"
                        f"&data_ref=gte.{mes_ini.isoformat()}&data_ref=lte.{ate.isoformat()}&limit=5000", headers=cv._sb_headers(chave))
            painel = {}
            for x in (r.json() if r.status_code == 200 else []):
                painel[str(x["operador_codigo"])] = painel.get(str(x["operador_codigo"]), 0.0) + float(x.get("valor_venda") or 0)
            for c, nome in codigos.items():
                print(f"   {nome.split()[0]:10} API (venda → O.S. → operador) × painel: {pct(pop.get(c, 0), painel.get(c, 0))}")
            print(f"   TOTAL do setor API × painel: {pct(sum(pop.get(c, 0) for c in codigos), sum(painel.get(c, 0) for c in codigos))}")
        except Exception as e:
            print(f"⚠️ Televendas: {type(e).__name__}: {str(e)[:80]}")

        # FAMÍLIAS (filtro do BI do Varejo): endereços que podem dizer a família de cada produto e o segmento do cliente
        def detalhar(paths, defs, alvo):
            def campos_def(ref, nivel=0):
                d = defs.get(str(ref).split("/")[-1]) or {}
                out = []
                for k, v in (d.get("properties") or {}).items():
                    out.append(k)
                    r2 = v.get("$ref") or (v.get("items") or {}).get("$ref")
                    if r2 and nivel < 2:
                        out += [f"{k}.{x}" for x in campos_def(r2, nivel + 1)]
                return out
            for c, ops in paths.items():
                if c.split("/")[-1] not in alvo:
                    continue
                for metodo, op in ops.items():
                    params = ", ".join(f"{x.get('name')}{'*' if x.get('required') else ''}" for x in (op.get("parameters") or []))
                    resp = ((op.get("responses") or {}).get("200") or {}).get("schema") or {}
                    ref = resp.get("$ref") or (resp.get("items") or {}).get("$ref")
                    print(f"\n   🔎 {metodo.upper()} {c}\n      parâmetros: {params or '(nenhum)'}")
                    if ref:
                        print(f"      campos: {', '.join(campos_def(ref)[:90])}")
        alvo = {"NotasFiscaisEmitidasPorEstruturaDeItens", "Itens", "EstruturasDeItens", "ProdutosConsultaAvancada", "Clientes",
                "Vendedores", "TiposDePrecos"}
        print("\n🧩 Endereços para FAMÍLIA dos itens e SEGMENTO do cliente:")
        for doc in ("movere-api", "movere-inteligente"):
            try:
                j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
                detalhar(j.get("paths") or {}, j.get("definitions") or {}, alvo)
            except Exception as e:
                print(f"⚠️ {doc}: {type(e).__name__}")

        def tentar(rota, params):
            try:
                return ma._lista(ma._get(cli, tok, rota, params))
            except Exception as e:
                print(f"   ⚠️ {rota}: {type(e).__name__} {str(e)[:80]}")
                return []
        est = tentar("/api/EstruturasDeItens", {})
        print(f"\n🌳 EstruturasDeItens: {len(est)} registros · campos: {sorted({k for x in est[:50] for k in x})}")
        nomes_est = sorted({str(v) for x in est for k, v in x.items() if re.search('nome|descr', k, re.I) and v})
        print(f"   nomes ({len(nomes_est)}): {nomes_est[:80]}")
        it1 = tentar("/api/Itens", {"pagina": 1})
        print(f"\n📦 Itens (página 1): {len(it1)} · campos: {sorted({k for x in it1[:50] for k in x})}")
        cl1 = tentar("/api/Clientes", {"pagina": 1})
        print(f"👥 Clientes (página 1): {len(cl1)} · campos: {sorted({k for x in cl1[:50] for k in x})}")
        seg_campos = sorted({k for x in cl1[:50] for k in x if re.search('segment|categ|tipo|grupo|classif', k, re.I)})
        for k in seg_campos:
            vals = {}
            for x in cl1:
                vals[str(x.get(k))[:30]] = vals.get(str(x.get(k))[:30], 0) + 1
            print(f"   {k}: {dict(sorted(vals.items(), key=lambda y: -y[1])[:15])}")

        # Família de cada item (pelo cadastro de itens, se tiver o campo) → Varejo do jeito do BI
        campo_fam = next((k for x in it1[:5] for k in x if re.search("famil|estrutur|grupo", k, re.I)), None)
        campo_cod = next((k for x in it1[:5] for k in x if re.fullmatch("(codigo|codigoItem|id|iditem|codigoitem)", k, re.I)), None)
        print(f"\n🧮 Campo de família no cadastro de itens: {campo_fam} · campo do código: {campo_cod}")
        if campo_fam and campo_cod:
            t0, fam_do_item = time.monotonic(), {}
            for p in range(1, 600):
                l = it1 if p == 1 else tentar("/api/Itens", {"pagina": p})
                for x in l:
                    f = x.get(campo_fam)
                    if isinstance(f, dict):
                        f = f.get("nome") or f.get("descricao") or f.get("codigo")
                    fam_do_item[str(x.get(campo_cod))] = norm(f)
                if len(l) < 50:
                    break
            print(f"   {len(fam_do_item)} itens lidos em {time.monotonic() - t0:.0f}s · famílias: {len(set(fam_do_item.values()))}")
            fams = {norm(f) for f in FAMILIAS_VAREJO}
            achadas = sorted(fams & set(fam_do_item.values()))
            print(f"   das 11 famílias do Varejo, achei no cadastro: {len(achadas)} → {achadas}")
            sv = {}
            for n in notas:
                if n["tipo"] not in ("venda", "devolucao") or n["tab"] in fora:
                    continue
                v = sum(val for cod, val in n["itens"] if fam_do_item.get(str(cod)) in fams)
                sv[n["loja"]] = sv.get(n["loja"], 0.0) + (v if n["tipo"] == "venda" else -v)
            print("   Varejo pelas FAMÍLIAS do BI (itens) × 553:")
            for loja in LOJAS_VAREJO.values():
                b = float((l553.get(loja) or {}).get("venda") or 0)
                print(f"   {loja:11} {pct(sv.get(loja, 0), b):>9}")

        # Operador nas cotações/O.S. do mês
        t0, com_op, ops, total = time.monotonic(), 0, set(), 0
        for cod in LOJAS_VAREJO:
            for p in range(1, 60):
                l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos",
                                      {"codigoLoja": cod, "emissaoInicial": mes_ini.isoformat(), "emissaoFinal": ate.isoformat(), "pagina": p}))
                for x in l:
                    cm = (x.get("orcamento") or x).get("comercial") or {}
                    total += 1
                    if cm.get("idoperador"):
                        com_op += 1
                        ops.add(cm["idoperador"])
                if len(l) < ma.POR_PAGINA:
                    break
        print(f"\n🎧 Cotações/O.S. do mês: {total} · com operador: {com_op} · operadores diferentes: {len(ops)} ({time.monotonic() - t0:.0f}s)")
    print("\n✅ Fim (nada foi gravado).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
