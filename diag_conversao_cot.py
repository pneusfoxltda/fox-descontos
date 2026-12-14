"""Diagnóstico (só leitura, TI 14/12/2026): conversão cotação → O.S. pelo jeito do BI "Itens Cotações Pneus Kaio".
Imprime SÓ contagens, nomes de campos e cadastro de produtos (nunca nome nem telefone de cliente)."""
import json, re, collections
from concurrent.futures import ThreadPoolExecutor
import httpx
import movere_api as ma

DIA = "2026-12-08"

def chaves(x, pre=""):
    out = []
    for k, v in (x or {}).items():
        if isinstance(v, dict): out += chaves(v, pre + k + ".")
        elif isinstance(v, list):
            out.append(pre + k + f"[]")
            if v and isinstance(v[0], dict): out += chaves(v[0], pre + k + "[].")
        else: out.append(pre + k + ("" if v in (None, "", 0) else "*"))
    return out

def todas(cli, tok, loja, status, ini, fim):
    out = []
    for p in range(1, 400):
        l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": ini, "emissaoFinal": fim, "status": status, "pagina": p}))
        out += [x.get("orcamento") or x for x in l]
        if len(l) < ma.POR_PAGINA: break
    return out

with httpx.Client(timeout=300) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    print("lojas:", lojas)
    cot5, os21 = [], []
    for lj in lojas:
        a = todas(cli, tok, lj, 5, DIA, DIA); b = todas(cli, tok, lj, 2, DIA, "2026-12-14") + todas(cli, tok, lj, 1, DIA, "2026-12-14")
        for x in a: x["_loja"] = lj
        for x in b: x["_loja"] = lj
        cot5 += a; os21 += b
        print(f"loja {lj}: status5 {len(a)} · status2/1 {len(b)}")
    ks = collections.Counter(k for x in cot5 for k in chaves(x))
    print("CAMPOS STATUS 5:", sorted(ks.items()))
    ks2 = collections.Counter(k for x in os21 for k in chaves(x))
    print("CAMPOS STATUS 2/1:", sorted(ks2.items()))
    # campos curtos que podem ser tabela/tipo de preço
    for nome in ("tipopreco", "idtabelapreco", "tabelapreco", "idtipopreco"):
        for grupo, lst in (("cot5", cot5), ("os", os21)):
            c = collections.Counter()
            for x in lst:
                for k, v in list(x.items()) + list((x.get("comercial") or {}).items()):
                    if k.lower() == nome: c[str(v)] += 1
            if c: print(f"{grupo} {nome}:", c.most_common(20))
    ids5 = {str(x.get("idcotacao")) for x in cot5 if x.get("idcotacao")}
    ids_os = {str(x.get("idcotacao")) for x in os21 if x.get("idcotacao")}
    print("cotações status 5 com idcotacao:", len(ids5), "| O.S. com idcotacao:", len(ids_os), "| em comum:", len(ids5 & ids_os))
    print("status5 com idorcamento preenchido:", sum(1 for x in cot5 if x.get("idorcamento")))
    # cotação → produtos
    prods = collections.Counter(); qtd_med = collections.Counter(); cods = set()
    for x in cot5:
        ps = x.get("produtos") or []
        prods[len(ps)] += 1
        for p in ps:
            cods.add(str(p.get("codigoitem") or p.get("iditem") or p.get("codigoItem") or ""))
    print("produtos por cotação:", sorted(prods.items())[:20])
    print("exemplo de produto (campos):", sorted(chaves((cot5[0].get("produtos") or [{}])[0])) if cot5 else None)
    ex = [p for x in cot5[:40] for p in (x.get("produtos") or [])][:15]
    print("exemplos de produtos:", [(p.get("codigoitem") or p.get("iditem"), p.get("descricao"), p.get("quantidade")) for p in ex])
    # cadastro dos itens: tenta filtro por código, senão nada
    cods = [c for c in cods if c][:5]
    for c in cods[:3]:
        for prm in ({"codigoItem": c}, {"codigo": c}, {"codigoDoItem": c}):
            try:
                r = ma._get(cli, tok, "/api/Itens", {**prm, "pagina": 1, "somenteModificados": "false"})
                l = ma._lista(r)
                print("Itens", prm, "→", len(l), "registros;", "1º:", json.dumps(l[0], ensure_ascii=False)[:1500] if l else "")
            except Exception as e:
                print("Itens", prm, "erro", str(e)[:120])
    r = ma._get(cli, tok, "/api/Itens", {"pagina": 1, "somenteModificados": "false"})
    l = ma._lista(r)
    print("ITENS campos:", sorted(chaves(l[0])) if l else None)
    try:
        r = ma._get(cli, tok, "/api/EstruturasDeItens", {})
        print("ESTRUTURAS:", json.dumps(r, ensure_ascii=False)[:6000])
    except Exception as e:
        print("Estruturas erro", str(e)[:120])
    for rota in ("/api/FamiliasDeItens", "/api/GruposDeItens", "/api/LinhasDeItens"):
        try:
            print(rota, json.dumps(ma._get(cli, tok, rota, {}), ensure_ascii=False)[:3000])
        except Exception as e:
            print(rota, "erro", str(e)[:100])
