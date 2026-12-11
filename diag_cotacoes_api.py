"""
diag_cotacoes_api.py · Dá para montar a lista das Ligações (cotações de ontem com nome e telefone do cliente) pela API do Movere?
Só LÊ. O registro do GitHub é público: nunca imprime nome, telefone nem valor, só nomes de campos e quantos vêm preenchidos.
Parte 60 do diag-api-varejo.yml.
"""
import re, sys
from datetime import datetime, timedelta, timezone

import httpx
import movere_api as ma

TZ = timezone(timedelta(hours=-4))
PROCURAR = re.compile(r"cli|pessoa|parceir|contat|or[cç]ament|cota|prevenda|pre-venda|telef|fone|clifor|cadastro", re.I)
FONE = re.compile(r"fone|telef|celular|whats", re.I)
NOME = re.compile(r"nome|razao|fantasia", re.I)
ID_CLI = re.compile(r"(id|cod|codigo)_?(cli|clifor|cliente|pessoa|parceiro)", re.I)


def achatar(x, pre=""):
    """[(caminho, valor)] de todas as folhas."""
    out = []
    if isinstance(x, dict):
        for k, v in x.items():
            out += achatar(v, f"{pre}.{k}" if pre else k)
    elif isinstance(x, list):
        for v in x[:3]:
            out += achatar(v, pre + "[]")
    else:
        out.append((pre, x))
    return out


def preenchido(v):
    return v not in (None, "", 0, "0", False) and str(v).strip() not in ("", "0", "None")


def resumo_campos(lista, titulo):
    """Mostra cada campo e em quantos registros vem preenchido (sem valores). Destaca fone/nome/id de cliente."""
    cont, tot = {}, len(lista)
    for x in lista:
        vistos = set()
        for k, v in achatar(x):
            if k in vistos:
                continue
            vistos.add(k)
            c = cont.setdefault(k, [0, 0])
            c[1] += 1
            if preenchido(v):
                c[0] += 1
    print(f"\n   📋 {titulo}: {tot} registro(s), {len(cont)} campos")
    for k in sorted(cont):
        marca = " 📞" if FONE.search(k) else (" 👤" if NOME.search(k) else (" 🆔" if ID_CLI.search(k) else ""))
        print(f"      {k}: {cont[k][0]}/{tot} preenchidos{marca}")
    return cont


def ids_cliente(lista):
    """Valores dos campos que parecem código do cliente (só para usar nos pedidos, nunca impressos)."""
    ids = {}
    for x in lista:
        for k, v in achatar(x):
            if ID_CLI.search(k.split(".")[-1]) and preenchido(v):
                ids.setdefault(k, []).append(v)
    return ids


def main():
    if not ma.configurada():
        print("❌ Faltam os segredos MOVERE_API_*"); return 1
    hoje = datetime.now(TZ).date()
    ontem = hoje - timedelta(days=1)
    rotas_get = []
    with httpx.Client(timeout=120) as cli:
        # 1) Documentação: todos os endereços que falam de cliente, cotação, orçamento, pré-venda
        for doc in ("movere-api", "movere-inteligente"):
            try:
                j = cli.get(f"{ma.BASE}/swagger/docs/{doc}").json()
            except Exception as e:
                print(f"⚠️ swagger {doc}: {type(e).__name__}"); continue
            paths = j.get("paths") or {}
            print(f"\n🗺️ Swagger {doc}: {len(paths)} endereços. Os que falam de cliente/cotação/orçamento:")
            for c in sorted(paths):
                if not PROCURAR.search(c):
                    continue
                for m, op in (paths[c] or {}).items():
                    ps = [f"{p.get('name')}{'*' if p.get('required') else ''}({p.get('in')})" for p in (op.get("parameters") or [])]
                    print(f"   {m.upper():6} {c}  · {', '.join(ps)}  · {str(op.get('summary') or '')[:120]}")
                    if m.lower() == "get":
                        rotas_get.append((c, op.get("parameters") or []))

        tok = ma.login(cli)
        lojas = ma.lojas(cli, tok)
        print(f"\n🏪 {len(lojas)} lojas na API")

        # 2) ConsultaOrcamentos de ontem, cada status: quantos e quais campos vêm (cotação pura tem cliente?)
        todos = []
        for loja in lojas[:3]:
            for status in (None, 0, 1, 2, 3, 4, 5, 6):
                p = {"codigoLoja": loja, "emissaoInicial": ontem.isoformat(), "emissaoFinal": ontem.isoformat(), "pagina": 1}
                if status is not None:
                    p["status"] = status
                try:
                    l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", p, tentativas=2))
                except Exception as e:
                    print(f"   loja {loja} status {status}: ❌ {type(e).__name__} {str(e)[:80]}"); continue
                print(f"   loja {loja} status {status}: {len(l)} registro(s)")
                if l and status in (None, 0, 3, 4, 5, 6):
                    resumo_campos(l[:100], f"ConsultaOrcamentos loja {loja} status {status}")
                    todos += l[:100]
        ids = ids_cliente(todos)
        print(f"\n🆔 Campos com cara de código do cliente nas cotações: {', '.join(f'{k} ({len(v)})' for k, v in ids.items()) or 'nenhum'}")

        # 3) Endereços de cliente: tentar com um código de cliente achado (só mostra campos e preenchimento)
        um_id = next((v[0] for v in ids.values() if v), None)
        for c, params in rotas_get:
            if not re.search(r"cli|pessoa|parceir|clifor", c, re.I):
                continue
            url = c
            q = {}
            for p in params:
                n = p.get("name") or ""
                if p.get("in") == "path":
                    if um_id is None:
                        url = None; break
                    url = url.replace("{" + n + "}", str(um_id))
                elif p.get("required"):
                    if re.search(r"pagina|page", n, re.I):
                        q[n] = 1
                    elif re.search(r"cod|id", n, re.I) and um_id is not None:
                        q[n] = um_id
                    elif re.search(r"data|inicial|inicio|de$", n, re.I):
                        q[n] = ontem.isoformat()
                    elif re.search(r"final|fim|ate$", n, re.I):
                        q[n] = ontem.isoformat()
                    elif re.search(r"loja|estab", n, re.I):
                        q[n] = lojas[0]
            if not url:
                print(f"\n   {c}: pulei (precisa de código e não achei nenhum)"); continue
            try:
                r = cli.get(f"{ma.BASE}{url}", headers={"Authorization": f"Bearer {tok}", "Accept": "application/json"},
                            params=q, timeout=httpx.Timeout(120.0, connect=30.0))
                print(f"\n   GET {c} (parâmetros: {', '.join(q) or 'nenhum'}): HTTP {r.status_code}")
                if r.status_code == 200:
                    j = r.json()
                    l = ma._lista(j) or ([j] if isinstance(j, dict) else [])
                    resumo_campos(l[:50], c)
            except Exception as e:
                print(f"\n   GET {c}: ❌ {type(e).__name__} {str(e)[:80]}")
    return 0


def parte2():
    """Cotações puras (status 5) de ontem nas lojas: quantas têm cliente, telefone no cadastro ou telefone escrito na observação."""
    hoje = datetime.now(TZ).date(); ontem = hoje - timedelta(days=1)
    tel = re.compile(r"(?:\d[\s.()-]?){10,11}")
    with httpx.Client(timeout=120) as cli:
        tok = ma.login(cli)
        nomes = {x["codigoEstabelecimento"]: str(x.get("nomeFantasia") or x.get("descricao") or x.get("nome") or "")[:20]
                 for x in ma._lista(ma._get(cli, tok, "/api/Estabelecimentos"))}
        origens = {}
        for loja in ma.lojas(cli, tok):
            l = []
            for p in range(1, 50):
                q = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": ontem.isoformat(),
                              "emissaoFinal": ontem.isoformat(), "status": 5, "pagina": p}, tentativas=2))
                l += q
                if len(q) < ma.POR_PAGINA: break
            cli_ = fone = obs_tel = obs = 0
            cruz = {}
            for x in l:
                o = x.get("orcamento") or x
                c = o.get("cliente") or {}
                if c.get("idclifor"): cli_ += 1
                if c.get("fonecelular") or c.get("fonecom"): fone += 1
                ob = str(o.get("observacao") or "")
                if ob.strip(): obs += 1
                if tel.search(ob): obs_tel += 1
                og = str(o.get("origem") or "(vazio)")[:25]
                com = o.get("comercial") or {}
                quem = "Fernanda" if "FERNANDA" in str(com.get("nomevendedor") or "").upper() else "outro vendedor"
                k = (og, quem, "op" if com.get("idoperador") else "sem op")
                v = cruz.setdefault(k, [0, 0, 0])
                v[0] += 1; v[1] += 1 if c.get("idclifor") else 0
                v[2] += 1 if len(re.sub(r"\D", "", ob)) >= 8 else 0
                origens[og] = origens.get(og, 0) + 1
            for k, v in sorted(cruz.items()):
                print(f"      origem {k[0]} · vendedor {k[1]} · {k[2]}: {v[0]} cotações · com cliente {v[1]} · observação com 8+ números {v[2]}")
            print(f"   loja {loja} {nomes.get(loja,'')}: {len(l)} cotações · com cliente {cli_} · com telefone no cadastro {fone} · observação preenchida {obs} · telefone escrito na observação {obs_tel}")
        print("   origem das cotações:", ", ".join(f"{k}: {v}" for k, v in sorted(origens.items(), key=lambda z: -z[1])[:12]))


if __name__ == "__main__":
    sys.exit(parte2() if "2" in sys.argv[1:] else main())
