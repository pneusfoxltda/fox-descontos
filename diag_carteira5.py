"""Diag (só leitura): procura o 'Potencial' do cliente (rotina 43, Classificação de Potencial P/M/G/AT) na documentação
da API do Movere e nos campos do /api/Clientes. Só imprime nomes de rotas e de campos; nada de cliente."""
import re, httpx, movere_api as ma
ALVO = re.compile(r"potenc|classifica|porte|curva|categoria|segmento|perfil", re.I)
with httpx.Client(timeout=120, follow_redirects=True) as cli:
    for doc in ("movere-api", "movere-inteligente"):
        try:
            j = cli.get(f"https://api.moveresoftware.com/swagger/docs/{doc}").json()
        except Exception as e:
            print(f"📘 {doc}: não abriu ({type(e).__name__})"); continue
        paths = j.get("paths") or {}
        print(f"📘 {doc}: {len(paths)} rotas")
        for p in paths:
            if ALVO.search(p) or re.search(r"client", p, re.I):
                print("   rota:", p, list(paths[p]))
        defs = j.get("definitions") or (j.get("components") or {}).get("schemas") or {}
        for nome, d in defs.items():
            props = list((d.get("properties") or {}).keys())
            achou = [x for x in props if ALVO.search(x)]
            if achou or (re.search(r"client", nome, re.I) and props):
                print(f"   modelo {nome}: {', '.join(achou) if achou else '(nada parecido)'}" + (f" · {len(props)} campos" ))
            if re.search(r"^client", nome, re.I):
                print(f"      campos de {nome}: {', '.join(props)}")
    tok = ma.login(cli)
    l = ma._lista(ma._get(cli, tok, "/api/Clientes", {"pagina": 1, "somenteModificados": "false"}))
    chaves = set()
    def anda(o, pre=""):
        if isinstance(o, dict):
            for k, v in o.items():
                chaves.add(pre + k); anda(v, pre + k + ".")
        elif isinstance(o, list):
            for v in o[:3]: anda(v, pre + "[].")
    for c in l: anda(c)
    print("🧾 /api/Clientes campos:", ", ".join(sorted(chaves)))
    for k in sorted(chaves):
        if ALVO.search(k):
            vals = {}
            for c in l:
                v = c
                for part in k.split("."):
                    v = v.get(part) if isinstance(v, dict) else None
                vals[str(v)] = vals.get(str(v), 0) + 1
            print(f"   {k}: {sorted(vals.items(), key=lambda x: -x[1])[:10]}")
