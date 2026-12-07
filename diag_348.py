"""diag_348.py · Só LEITURA (TI, 07/12/2026): a rotina 348 (troca do Op. Pré-Venda depois da venda) aparece na API do Movere?
Notas de PARINTINS de 05/12/2026: 398459 (Kessya colocada agora pela 348) e 398462 (exemplo, Graziele). Mostra só números e
nomes de campos (nada de nome nem telefone de cliente)."""
import re
from datetime import date
import httpx
import movere_api as ma
import televendas_config as tc

NOTAS = {"398459", "398462"}
DIA = date(2026, 12, 5)
OPS = {o["codigo"]: o["nome"] for o in tc.OPERADORES}
CHAVE = re.compile(r"oper|vend|orcament|cotac|tele|pre|nota|numero", re.I)


def mostrar(titulo, d, pref=""):
    for k, v in (d or {}).items():
        if isinstance(v, dict):
            mostrar(titulo, v, pref + k + ".")
        elif CHAVE.search(k) and not isinstance(v, list):
            extra = f"  ← operador do televendas: {OPS[str(v)]}" if str(v) in OPS else ""
            print(f"   {titulo} {pref}{k} = {v}{extra}")


with httpx.Client(timeout=120) as c:
    tok = ma.login(c)
    est = ma._lista(ma._get(c, tok, "/api/Estabelecimentos"))
    loja = next(str(x["codigoEstabelecimento"]) for x in est if "PARINTINS" in " ".join(str(v) for v in x.values() if isinstance(v, str)).upper())
    print("Loja PARINTINS =", loja, "· campos do estabelecimento:", sorted(est[0].keys()))
    oss = {}
    for p in range(1, 50):
        l = ma._lista(ma._get(c, tok, "/api/NotasFiscaisEmitidas", {"codigoLoja": loja, "emissaoInicial": DIA.isoformat(),
                                                                       "emissaoFinal": DIA.isoformat(), "pagina": p}))
        for x in l:
            nf = x.get("NF") or x
            num = str(nf.get("idnotafiscal") or nf.get("numeronota") or "")
            if num in NOTAS or any(str(v) in NOTAS for v in nf.values() if not isinstance(v, (dict, list))):
                print(f"\n🧾 NOTA {num}: campos do bloco NF: {sorted(k for k in nf if not isinstance(nf[k], (dict, list)))}")
                print(f"   blocos: {sorted(k for k in nf if isinstance(nf[k], (dict, list)))}")
                mostrar("NF", {k: v for k, v in nf.items() if k not in ("Cliente", "cliente")})
                for it in (nf.get("Produtos") or nf.get("produtos") or [])[:3]:
                    mostrar("item", it)
                cm = nf.get("Comercial") or nf.get("comercial") or {}
                if cm.get("idorcamento"):
                    oss[str(cm["idorcamento"])] = num
        if len(l) < 100:
            break
    print("\nO.S. das notas:", oss)
    for st in (2, 1):
        for p in range(1, 50):
            l = ma._lista(ma._get(c, tok, "/api/ConsultaOrcamentos", {"codigoLoja": loja, "emissaoInicial": DIA.isoformat(),
                                                                         "emissaoFinal": DIA.isoformat(), "status": st, "pagina": p}))
            for x in l:
                o = x.get("orcamento") or x
                if str(o.get("idorcamento")) in oss:
                    print(f"\n📋 O.S. {o.get('idorcamento')} (status {st}, nota {oss[str(o.get('idorcamento'))]}):")
                    mostrar("OS", {k: v for k, v in o.items() if k not in ("cliente", "Cliente")})
                    for it in (o.get("itens") or o.get("produtos") or [])[:3]:
                        mostrar("item", it)
            if len(l) < 100:
                break
