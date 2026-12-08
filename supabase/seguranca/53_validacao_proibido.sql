-- 53 · Validação do televendas: "🚫 Proibido incluir" (TI Fox Pneus, 08/12/2026)
-- Só pode receber operador a venda que CONTA no Varejo do Jonathan (8 lojas do Varejo, tipo de preço Varejo, fora a equipe do Atacado).
-- Recapagem PVH, Recapagem VLH, Fox GM, Atacado… aparecem no fim da lista como "Proibido incluir", com o motivo, e o robô da 348 NUNCA
-- mexe nelas (ele só lê "pendente" e "erro"). Pode rodar mais de uma vez. Precisa do passo 52.

alter table public.validacao_televendas add column if not exists motivo_proibido text;

create or replace function public.validacao_gravar(p_linhas jsonb, p_resolvidas jsonb default '[]'::jsonb)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  insert into public.validacao_televendas as v (loja_cod, os, loja, nota, dia, valor, operador_cod, operador_nome, cotacao, cotacao_dia,
                                                cotacao_os, validacao, ref_os, ref_nota, ref_dia, ref_loja, situacao, motivo_proibido)
  select x.loja_cod, x.os, x.loja, x.nota, x.dia, coalesce(x.valor, 0), x.operador_cod, x.operador_nome, x.cotacao, x.cotacao_dia, x.cotacao_os,
         coalesce(x.validacao, 'telefone'), x.ref_os, x.ref_nota, x.ref_dia, x.ref_loja,
         case when x.situacao = 'proibido' then 'proibido' else 'pendente' end, x.motivo_proibido
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(
    loja_cod text, os text, loja text, nota text, dia date, valor numeric, operador_cod text, operador_nome text,
    cotacao text, cotacao_dia date, cotacao_os text, validacao text, ref_os text, ref_nota text, ref_dia date, ref_loja text,
    situacao text, motivo_proibido text)
  where x.loja_cod is not null and x.os is not null and x.dia is not null and x.operador_cod is not null
  on conflict (loja_cod, os) do update set
    loja = excluded.loja, nota = excluded.nota, dia = excluded.dia, valor = excluded.valor,
    operador_cod = case when v.situacao in ('lancado', 'resolvido') then v.operador_cod else excluded.operador_cod end,
    operador_nome = case when v.situacao in ('lancado', 'resolvido') then v.operador_nome else excluded.operador_nome end,
    cotacao = excluded.cotacao, cotacao_dia = excluded.cotacao_dia, cotacao_os = excluded.cotacao_os,
    validacao = excluded.validacao, ref_os = excluded.ref_os, ref_nota = excluded.ref_nota, ref_dia = excluded.ref_dia, ref_loja = excluded.ref_loja,
    motivo_proibido = excluded.motivo_proibido,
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

-- Segurança a mais: o robô da 348 só marca "lancado"/"erro" em venda que NÃO é proibida
create or replace function public.validacao_marcar(p_loja_cod text, p_os text, p_situacao text, p_erro text default null)
returns void
language sql security definer
set search_path = public
as $$
  update public.validacao_televendas
     set situacao = p_situacao, erro = p_erro, tentativas = tentativas + 1, atualizado_em = now()
   where loja_cod = p_loja_cod and os = p_os and situacao <> 'proibido';
$$;
revoke execute on function public.validacao_marcar(text, text, text, text) from public, anon, authenticated;

notify pgrst, 'reload schema';

select situacao, count(*) from public.validacao_televendas group by situacao order by 1;
