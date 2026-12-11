"""Diagnóstico (só leitura, TI 11/12/2026): a API do Movere traz as COTAÇÕES de 09 e 10/12 com telefone e itens?
Imprime SÓ contagens e nomes de campos (nunca nome nem telefone de cliente)."""
import re, httpx
import movere_api as ma
def chaves(x, pre=""):
    out = []
    for k, v in (x or {}).items():
        if isinstance(v, dict): out += chaves(v, pre + k + ".")
        elif isinstance(v, list): out.append(pre + k + f"[{len(v)}]"); out += chaves(v[0], pre + k + "[].") if v and isinstance(v[0], dict) else []
        else: out.append(pre + k + ("" if v in (None, "", 0) else "*"))
    return out
with httpx.Client(timeout=240) as cli:
    tok = ma.login(cli)
    lojas = ma.lojas(cli, tok)
    print("lojas:", lojas)
    loja = lojas[0]
    for status in range(0, 8):
        try:
            l = ma._lista(ma._get(cli, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": "2026-12-09", "emissaoFinal": "2026-12-10", "status": status, "pagina": 1}))
        except Exception as e:
            print("status", status, "erro", type(e).__name__, str(e)[:100]); continue
        print(f"status {status}: {len(l)} registros")
        if l:
            ks = {}
            for x in l:
                for k in chaves(x): ks[k] = ks.get(k, 0) + 1
            print("   campos (* = preenchido em algum):", sorted(ks)[:150])
            tel = sum(1 for x in l if re.search(r"fone|celular|telefone", " ".join(k for k in chaves(x) if k.endswith("*")), re.I))
            print("   com algum campo de telefone preenchido:", tel, "| com idcotacao:", sum(1 for x in l if (x.get("orcamento") or x).get("idcotacao")))
