-- 60 · Validação do televendas: 💬 validação via sistema Kommo (TI Fox Pneus, 11/12/2026)
-- O cliente entrou no Kommo (Funil Principal) e comprou na loja em até 60 dias depois: a venda vai para a operadora responsável pelo
-- cartão (quem atendeu). Novas colunas: lead_id (nº do cartão no Kommo, para o link "ver o atendimento") e lead_dia (quando entrou).
-- validacao ganha o valor 'kommo'. As regras de antes continuam (já com operador fica, proibido incluir). Precisa dos passos 52 e 53.
-- Pode rodar mais de uma vez.

alter table public.validacao_televendas add column if not exists lead_id bigint;
alter table public.validacao_televendas add column if not exists lead_dia date;

create or replace function public.validacao_gravar(p_linhas jsonb, p_resolvidas jsonb default '[]'::jsonb)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  insert into public.validacao_televendas as v (loja_cod, os, loja, nota, dia, valor, operador_cod, operador_nome, cotacao, cotacao_dia,
                                                cotacao_os, validacao, ref_os, ref_nota, ref_dia, ref_loja, situacao, motivo_proibido,
                                                lead_id, lead_dia)
  select x.loja_cod, x.os, x.loja, x.nota, x.dia, coalesce(x.valor, 0), x.operador_cod, x.operador_nome, x.cotacao, x.cotacao_dia, x.cotacao_os,
         coalesce(x.validacao, 'telefone'), x.ref_os, x.ref_nota, x.ref_dia, x.ref_loja,
         case when x.situacao = 'proibido' then 'proibido' else 'pendente' end, x.motivo_proibido, x.lead_id, x.lead_dia
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(
    loja_cod text, os text, loja text, nota text, dia date, valor numeric, operador_cod text, operador_nome text,
    cotacao text, cotacao_dia date, cotacao_os text, validacao text, ref_os text, ref_nota text, ref_dia date, ref_loja text,
    situacao text, motivo_proibido text, lead_id bigint, lead_dia date)
  where x.loja_cod is not null and x.os is not null and x.dia is not null and x.operador_cod is not null
  on conflict (loja_cod, os) do update set
    loja = excluded.loja, nota = excluded.nota, dia = excluded.dia, valor = excluded.valor,
    operador_cod = case when v.situacao in ('lancado', 'resolvido') then v.operador_cod else excluded.operador_cod end,
    operador_nome = case when v.situacao in ('lancado', 'resolvido') then v.operador_nome else excluded.operador_nome end,
    cotacao = excluded.cotacao, cotacao_dia = excluded.cotacao_dia, cotacao_os = excluded.cotacao_os,
    validacao = excluded.validacao, ref_os = excluded.ref_os, ref_nota = excluded.ref_nota, ref_dia = excluded.ref_dia, ref_loja = excluded.ref_loja,
    motivo_proibido = excluded.motivo_proibido, lead_id = excluded.lead_id, lead_dia = excluded.lead_dia,
    situacao = case when excluded.situacao = 'proibido' and v.situacao <> 'lancado' then 'proibido'
                    when v.situacao in ('resolvido', 'proibido') then 'pendente'
                    else v.situacao end,
    atualizado_em = now();
  get diagnostics n = row_count;
  update public.validacao_televendas v set situacao = 'resolvido', atualizado_em = now()
  from jsonb_to_recordset(coalesce(p_resolvidas, '[]'::jsonb)) as r(loja_cod text, os text)
  where v.loja_cod = r.loja_cod and v.os = r.os and v.situacao in ('pendente', 'erro', 'proibido');
  delete from public.validacao_televendas where dia < current_date - 60;    -- guarda 60 dias
  return n;
end $$;
revoke execute on function public.validacao_gravar(jsonb, jsonb) from public, anon, authenticated;

notify pgrst, 'reload schema';

select validacao, situacao, count(*) from public.validacao_televendas group by 1, 2 order by 1, 2;
