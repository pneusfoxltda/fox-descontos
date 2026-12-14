-- 64 · Validação: aviso de OPERADOR TROCADO DEPOIS (TI Fox Pneus, 13/12/2026).
-- O robô da 348 colocou a operadora numa venda (situação 'lancado') e, depois, alguém trocou (ou tirou) o operador dessa O.S. no Movere.
-- Isso NÃO é para acontecer: o robô confere a O.S. em toda rodada e a venda aparece em VERMELHO na tela da Validação ATÉ O ADMIN DAR "OK"
-- (o TI corrige à mão na 348; o robô nunca mexe). Se voltar para a operadora certa, a tela mostra "voltou", mas continua até o OK.
-- Uma troca NOVA (outro operador) depois do OK aparece de novo. Só números e nomes das operadoras. Pode rodar mais de uma vez.

alter table public.validacao_televendas add column if not exists trocado_cod       text;          -- operador que colocaram no lugar ('' = tiraram)
alter table public.validacao_televendas add column if not exists trocado_nome      text;
alter table public.validacao_televendas add column if not exists trocado_em        timestamptz;   -- quando o robô viu a troca
alter table public.validacao_televendas add column if not exists trocado_voltou_em timestamptz;   -- quando o robô viu que voltou à operadora certa
alter table public.validacao_televendas add column if not exists trocado_ok_em     timestamptz;   -- quando o admin deu OK (sai da tela)
alter table public.validacao_televendas add column if not exists trocado_ok_por    text;

-- Robô: p_linhas = [{loja_cod, os, atual_cod, atual_nome}] das vendas 'lancado' que ele conferiu.
drop function if exists public.validacao_trocado(jsonb);
create or replace function public.validacao_trocado(p_linhas jsonb)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  -- voltou a ser a operadora que o robô colocou: marca "voltou" (continua na tela até o OK)
  update public.validacao_televendas v set trocado_voltou_em = coalesce(v.trocado_voltou_em, now())
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(loja_cod text, os text, atual_cod text, atual_nome text)
  where v.loja_cod = x.loja_cod and v.os = x.os and v.situacao = 'lancado'
    and coalesce(x.atual_cod, '') = v.operador_cod and v.trocado_em is not null;

  -- outro operador (ou nenhum): troca nova → aparece (de novo, se for outro que não o já visto)
  update public.validacao_televendas v
     set trocado_cod = coalesce(x.atual_cod, ''), trocado_nome = x.atual_nome, trocado_em = now(),
         trocado_voltou_em = null, trocado_ok_em = null, trocado_ok_por = null
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(loja_cod text, os text, atual_cod text, atual_nome text)
  where v.loja_cod = x.loja_cod and v.os = x.os and v.situacao = 'lancado'
    and coalesce(x.atual_cod, '') <> v.operador_cod
    and (v.trocado_em is null or coalesce(v.trocado_cod, '') <> coalesce(x.atual_cod, '') or v.trocado_voltou_em is not null);
  get diagnostics n = row_count;
  return n;                                                     -- trocas novas nesta rodada
end $$;
revoke execute on function public.validacao_trocado(jsonb) from public, anon, authenticated;

-- Tela: o admin dá OK (já conferiu / já corrigiu na 348) → sai do quadro vermelho.
create or replace function public.validacao_trocado_ok(p_loja_cod text, p_os text)
returns void
language plpgsql security definer
set search_path = public
as $$
begin
  if not public.eh_admin() then raise exception 'só o admin'; end if;
  update public.validacao_televendas
     set trocado_ok_em = now(),
         trocado_ok_por = (select coalesce(nullif(apelido, ''), nome) from public.perfis where id = auth.uid())
   where loja_cod = p_loja_cod and os = p_os and trocado_em is not null;
end $$;
revoke execute on function public.validacao_trocado_ok(text, text) from public, anon;
grant execute on function public.validacao_trocado_ok(text, text) to authenticated;

notify pgrst, 'reload schema';

select count(*) filter (where situacao = 'lancado') as lancadas_pelo_robo,
       count(*) filter (where trocado_em is not null and trocado_ok_em is null) as trocadas_esperando_ok
from public.validacao_televendas;
