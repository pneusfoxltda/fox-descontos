"""Diagnóstico (só leitura): itens de pneu de caminhão / nome estranho (regra do Varejo) nas vendas do televendas pela API
e o que a conferência com o BI diz dessas notas. Sem nome nem telefone de cliente."""
import os, collections, httpx
from datetime import date
import movere_api as ma, televendas_api as ta, varejo_filtros as vf, resultados_varejo as rv
from televendas_config import OPERADORES
SU = "https://dxwkiaxpygibzmwzvcuz.supabase.co"; k = os.environ["SUPABASE_SERVICE_KEY"]; h = {"apikey": k, "Authorization": f"Bearer {k}"}
with httpx.Client(timeout=180) as cli:
    rows = cli.get(f"{SU}/rest/v1/conferencia_bi", params={"select": "grupo,motivos", "sistema": "eq.televendas", "mes": "eq.2026-11-01"}, headers=h).json()
    mot = collections.defaultdict(list)
    for r in rows:
        for m in r["motivos"]:
            for n in str(m.get("nota") or "").split(", "):
                if n: mot[n].append(f"{m.get('motivo')} (API {m.get('api')} BI {m.get('bi')} dif {m.get('diferenca')})")
    print("MOTIVOS 'não foi para o BI':")
    for n, ms in mot.items():
        if any("não foi para o BI" in x for x in ms): print("   nota", n, ms)
    tok = ma.login(cli)
    cad = rv.cadastro_carro(cli, tok)
    print("cadastro de carro:", len(cad))
    notas, os_ = ta.buscar(cli, tok, date(2026, 11, 1), date(2026, 11, 30))
    os_op = ta.operador_das_os(os_, {o["codigo"] for o in OPERADORES})
    n_fora, v_fora = 0, 0.0
    for x in notas:
        nf = x.get("NF") or x; cm = nf.get("Comercial") or {}
        if not os_op.get(ta.chave_os(x.get("_loja"), cm.get("idorcamento"))) or ma.tipo_nota(nf) != "venda":
            continue
        nota = str(nf.get("idnotafiscal") or nf.get("numeronota") or "")
        prods = nf.get("Produtos") or []
        fora = [p for p in prods if vf.fora_do_varejo(str(p.get("codigo") or "").strip(), p.get("descricao"), cad)]
        if not fora: continue
        vf_ = sum(float(p.get("valortotalitem") or 0) for p in fora)
        n_fora += 1; v_fora += vf_
        print(f"FORA nota {nota} · loja {x.get('_loja')} {vf.LOJAS_VAREJO.get(str(x.get('_loja')), '')} · dia {ma._dia(nf.get('dtaemissao'))} · tipo {cm.get('tipopreco')} · nota R$ {float(nf.get('valortotalnota') or 0):,.2f} · fora R$ {vf_:,.2f} · {len(fora)}/{len(prods)} itens: "
              + " | ".join(f"{p.get('codigo')} {str(p.get('descricao'))[:45]}" for p in fora[:3]) + f" · conferência: {mot.get(nota, ['bate com o BI'])}")
    print("TOTAL notas com item fora:", n_fora, "R$", round(v_fora, 2))
