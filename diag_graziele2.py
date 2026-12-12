"""Diagnóstico (só leitura): a linha da Validação da O.S. 105771 (PARINTINS) e as cotações do televendas desse cliente. Sem nome nem telefone."""
import os, httpx
import conferir_vendas_movere as cv
ch = os.environ["SUPABASE_SERVICE_KEY"]
with httpx.Client(timeout=60) as cli:
    r = cli.get(f"{cv.SUPABASE_URL}/rest/v1/validacao_televendas?select=loja_cod,os,nota,dia,valor,operador_cod,operador_nome,cotacao,cotacao_dia,cotacao_os,validacao,ref_os,ref_dia,lead_id,lead_dia,situacao,tentativas,achado_em,atualizado_em,kommo_situacao,kommo_lead&os=eq.105771",
                headers=cv._sb_headers(ch))
    for x in r.json():
        print("LINHA", {k: v for k, v in x.items()})
