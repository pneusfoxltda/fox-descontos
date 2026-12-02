-- 42 · Ligações NÃO ATENDIDAS das lojas entram nas Ligações (TI, 02/12/2026). Pode rodar duas vezes.
--   · Telefone das lojas (Brasil Digital): toda ligação recebida "Não atendida" ou "Retida na URA" vira um cliente na
--     lista da loja do tronco (o robô ligacoes_voip.py, de hora em hora). origem = 'ligacao'.
--   · ligacao_tipo ('nao_atendida' | 'ura') e ligacao_hora ('14:04') aparecem embaixo do nome no lugar da medida.
--   · Cotação e Cotou mostram "S/C"; o vendedor pode escrever o nº do orçamento (informar_orcamento, fica no histórico).
--   · As cotações do TELEVENDAS saem da lista (fora_controle, nada é apagado; o trabalho continua no Dashboard),
--     menos as AGENDADAS por alguém da loja. Agendado pelo robô do Kommo também sai. Cópia em ligacoes_fora_42.

-- 1) Origem nova
alter table public.ligacoes add column if not exists origem text not null default 'televendas';
alter table public.ligacoes drop constraint if exists ligacoes_origem_check;
alter table public.ligacoes add constraint ligacoes_origem_check check (origem in ('televendas', 'loja', 'ligacao'));

alter table public.ligacoes add column if not exists ligacao_tipo text;
alter table public.ligacoes add column if not exists ligacao_hora text;
alter table public.ligacoes add column if not exists orcamento_informado text;
alter table public.ligacoes add column if not exists fora_controle boolean not null default false;

-- 2) O vendedor escreve o nº do orçamento (quem pode: o responsável, o gerente da loja e o admin, como no nome)
create or replace function public.informar_orcamento(p_id bigint, p_numero text)
returns void
language plpgsql security definer
set search_path = public
as $$
declare
  v_loja  text;
  v_resp  uuid;
  v_antes text;
  v_quem  text;
  v_num   text := nullif(left(regexp_replace(trim(coalesce(p_numero, '')), '\s+', '', 'g'), 30), '');
begin
  select loja, responsavel_id, orcamento_informado into v_loja, v_resp, v_antes from public.ligacoes where id = p_id;
  if v_loja is null then
    raise exception 'Ligação não encontrada';
  end if;
  if not (public.gerencia_loja(v_loja) or coalesce(v_resp = auth.uid(), false)) then
    raise exception 'Este cliente não está com você';
  end if;
  select coalesce(nullif(trim(apelido), ''), nullif(trim(nome), ''), email) into v_quem
    from public.perfis where id = auth.uid() and ativo;
  if v_quem is null then
    raise exception 'Usuário sem perfil ativo';
  end if;
  if v_num is not distinct from v_antes then
    return;
  end if;
  update public.ligacoes set orcamento_informado = v_num where id = p_id;
  insert into public.ligacoes_historico (ligacao_id, quem, status, obs)
  values (p_id, v_quem, 'nome_cliente', left('Orçamento: ' || coalesce(v_antes, 'S/C') || ' → ' || coalesce(v_num, 'S/C'), 300));
end;
$$;
revoke execute on function public.informar_orcamento(bigint, text) from public, anon;
grant  execute on function public.informar_orcamento(bigint, text) to authenticated;

-- 3) Cotações do televendas saem da lista (menos as agendadas pela equipe da loja)
create table if not exists public.ligacoes_fora_42 (ligacao_id bigint primary key, em timestamptz not null default now());
alter table public.ligacoes_fora_42 enable row level security;     -- sem regra: só o SQL Editor lê

with sai as (
  update public.ligacoes
     set fora_controle = true
   where coalesce(origem, 'televendas') = 'televendas'
     and not fora_controle
     and not (status = 'agendou' and coalesce(status_por, '') not like 'Robô%')
  returning id)
insert into public.ligacoes_fora_42 (ligacao_id)
select id from sai
on conflict do nothing;

notify pgrst, 'reload schema';

-- Conferência: "ok" nas 3 primeiras linhas; depois quantas do televendas ficaram na lista (só agendadas pela loja)
select 'origem ligacao' as item,
       case when pg_get_constraintdef(oid) like '%ligacao%' then 'ok' else 'FALTA' end as situacao
  from pg_constraint where conname = 'ligacoes_origem_check'
union all
select 'colunas ligacao_tipo / ligacao_hora / orcamento_informado',
       case when (select count(*) from information_schema.columns where table_schema = 'public' and table_name = 'ligacoes'
                   and column_name in ('ligacao_tipo', 'ligacao_hora', 'orcamento_informado')) = 3 then 'ok' else 'FALTA' end
union all
select 'função informar_orcamento',
       case when exists (select 1 from pg_proc where proname = 'informar_orcamento') then 'ok' else 'FALTA' end
union all
select 'televendas ainda na lista (agendados pela loja)',
       (select count(*)::text from public.ligacoes where coalesce(origem, 'televendas') = 'televendas' and not fora_controle)
union all
select 'televendas tirados da lista (cópia em ligacoes_fora_42)',
       (select count(*)::text from public.ligacoes_fora_42);
