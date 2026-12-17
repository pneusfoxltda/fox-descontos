"""Diagnóstico SÓ LEITURA (parte 85): o cadastro de clientes da API tem o que a Carteira Ativa Truck precisa?
(vendedor responsável, potencial, celular, limite, cidade). Registro público: só nomes de campos, contagens,
códigos e nomes de VENDEDORES (funcionários). Nunca nome, telefone ou documento de cliente."""
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import httpx
import movere_api as ma

INTERESSE = re.compile(r"vend|potenc|limit|celul|fone|telef|cidade|uf$|ativo|situa|bloq|tipo|segment|grupo|ramo|regiao|"
                       r"ultim|compra|credit|saldo|classif|categ|rota|carteir|complement|represent", re.I)
SEGURO = re.compile(r"vend|potenc|cidade|uf$|ativo|situa|bloq|tipo|segment|grupo|ramo|regiao|classif|categ|rota|carteir|represent", re.I)


def achatar(x, pre=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from achatar(v, f"{pre}{k}.")
    elif isinstance(x, list):
        for v in x[:3]:
            yield from achatar(v, f"{pre}[].")
    else:
        yield pre[:-1], x


def main():
    with httpx.Client(timeout=300) as cli:
        sw = cli.get(f"{ma.BASE}/swagger/docs/movere-api").json()
        for c, ops in (sw.get("paths") or {}).items():
            if re.search(r"client", c, re.I):
                for m, op in ops.items():
                    print(f"🔎 {m.upper()} {c} · parâmetros: {', '.join(str(p.get('name')) for p in op.get('parameters') or [])}")
        tok = ma.login(cli)
        j = ma._get(cli, tok, "/api/Clientes", {"pagina": 1, "somenteModificados": "false"})
        if isinstance(j, dict):
            print("📦 resposta (fora a lista):", {k: v for k, v in j.items() if not isinstance(v, list)})
        pg1 = ma._lista(j)
        print(f"📥 página 1: {len(pg1)} clientes")

        def pag(p):
            try:
                return ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": p, "somenteModificados": "false"}))
            except Exception as e:
                print(f"   ⚠️ página {p}: {type(e).__name__}")
                return []
        todos, p = list(pg1), 2
        with ThreadPoolExecutor(8) as ex:
            import time; t0 = time.time()
            while p < 81:
                lote = list(ex.map(pag, range(p, p + 40)))
                for l in lote:
                    todos += l
                p += 40
                print(f'   ⏱️ até a página {p}: {len(todos)} clientes em {time.time()-t0:.0f}s', flush=True)
                if not lote[-1]:
                    break
        print(f"📚 clientes lidos: {len(todos)} (páginas até {p})")
        cheio, valores = Counter(), {}
        for c in todos:
            for k, v in achatar(c):
                if str(v).strip() not in ("", "None", "0", "0.0", "False"):
                    cheio[k] += 1
                if SEGURO.search(k.split(".")[-1]) and not re.search(r"nome|razao|fantas|cpf|cnpj|email|fone|celul|ender|logr", k, re.I):
                    valores.setdefault(k, Counter())[str(v)[:40]] += 1
        print("\n🧾 TODOS os campos (preenchidos em quantos clientes):")
        for k in sorted({k for c in todos[:500] for k, _ in achatar(c)}):
            print(f"   {'⭐' if INTERESSE.search(k) else '  '} {k}: {cheio[k]}")
        print("\n🔢 Valores mais comuns dos campos de interesse (sem dados de cliente):")
        for k, cnt in sorted(valores.items()):
            if len(cnt) > 1:
                print(f"   {k}: {len(cnt)} valores · {cnt.most_common(12)}")
        vends = []
        for pv in range(1, 60):
            lv = ma._lista(ma._get(cli, tok, "/api/Vendedores", {"pagina": pv, "somenteModificados": "false"}))
            vends += lv
            if not lv:
                break
        if vends:
            print("👔 exemplo de campos do vendedor:", {k: (v if not isinstance(v, (dict, list)) else "…") for k, v in vends[0].items() if not re.search(r"cpf|email|fone|celul|ender", k, re.I)})
        print(f"\n👔 /api/Vendedores: {len(vends)} · campos: {sorted({k for v in vends[:50] for k in v})}")
        vk = [k for k in cheio if re.search(r"vend", k, re.I)]
        for k in vk:
            n = Counter(str(dict(achatar(c)).get(k)) for c in todos)
            print(f"\n📋 Clientes por {k} (top 60):")
            ck = next((k for k in (vends[0] if vends else {}) if re.search(r"^codigo(vendedor|funcionario)?$|^id$|codigoVendedor", k, re.I)), None)
            nome = {str(v.get(ck)): v for v in vends}
            for cod, q in n.most_common(150):
                v = nome.get(cod) or {}
                print(f"   {cod:>8} · {q:>6} clientes · { {k: x for k, x in v.items() if not isinstance(x, (dict, list)) and not re.search(r'cpf|email|fone|celul|ender|cep|bairro|numero|nasc', k, re.I)} }")


if __name__ == "__main__":
    main()
