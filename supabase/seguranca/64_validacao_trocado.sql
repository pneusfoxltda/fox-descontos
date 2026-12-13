-- 64 · Validação: aviso de OPERADOR TROCADO DEPOIS (TI Fox Pneus, 13/12/2026).
-- O robô da 348 colocou a operadora numa venda (situação 'lancado') e, depois, alguém trocou (ou tirou) o operador dessa O.S. no Movere.
-- Isso NÃO é para acontecer: o robô confere a O.S. em toda rodada, guarda quem está agora e avisa o admin (celular + tela da Validação).
-- Se o operador voltar a ser o que o robô colocou, o aviso some sozinho. Só números e nomes das operadoras. Pode rodar mais de uma vez.

alter table public.validacao_televendas add column if not exists trocado_cod  text;          -- operador que está AGORA na O.S. ('' = tiraram)
alter table public.validacao_televendas add column if not exists trocado_nome text;
alter table public.validacao_televendas add column if not exists trocado_em   timestamptz;   -- quando o robô viu a troca pela 1ª vez

-- p_linhas = [{loja_cod, os, atual_cod, atual_nome}] das vendas 'lancado' que o robô conferiu.
-- Devolve só as trocas NOVAS (para avisar uma vez só).
create or replace function public.validacao_trocado(p_linhas jsonb)
returns table (loja_cod text, os text, nota text, loja text, dia date, valor numeric, operador_nome text, trocado_cod text, trocado_nome text)
language plpgsql security definer
set search_path = public
as $$
begin
  -- voltou a ser a operadora que o robô colocou: some o aviso
  update public.validacao_televendas v set trocado_cod = null, trocado_nome = null, trocado_em = null
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(loja_cod text, os text, atual_cod text, atual_nome text)
  where v.loja_cod = x.loja_cod and v.os = x.os and v.situacao = 'lancado'
    and coalesce(x.atual_cod, '') = v.operador_cod and v.trocado_em is not null;

  return query
  with x as (
    select * from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(loja_cod text, os text, atual_cod text, atual_nome text)
  ), mud as (
    update public.validacao_televendas v
       set trocado_cod = coalesce(x.atual_cod, ''), trocado_nome = x.atual_nome,
           trocado_em = case when v.trocado_em is null or coalesce(v.trocado_cod, '') <> coalesce(x.atual_cod, '') then now() else v.trocado_em end
      from x
     where v.loja_cod = x.loja_cod and v.os = x.os and v.situacao = 'lancado'
       and coalesce(x.atual_cod, '') <> v.operador_cod
    returning v.loja_cod, v.os, v.nota, v.loja, v.dia, v.valor, v.operador_nome, v.trocado_cod, v.trocado_nome,
              (v.trocado_em = now()) as nova   -- now() = a hora desta chamada: só as que mudaram agora
  )
  select m.loja_cod, m.os, m.nota, m.loja, m.dia, m.valor, m.operador_nome, m.trocado_cod, m.trocado_nome from mud m where m.nova;
end $$;
revoke execute on function public.validacao_trocado(jsonb) from public, anon, authenticated;

notify pgrst, 'reload schema';

select count(*) filter (where situacao = 'lancado') as lancadas_pelo_robo,
       count(*) filter (where trocado_em is not null) as trocadas_depois
from public.validacao_televendas;
