-- 41 · Situação da atualização nas telas de Resultados (TI, 02/12/2026)
-- Uma linha por sistema (televendas, varejo, atacado): se o robô está atualizando agora, se terminou certo ou com erro,
-- e a hora da última atualização certa. As telas mostram "Atualizando agora", "Atualizado às 15h52" ou "Atualização das
-- 17h45 com erro". Só horários (nada de venda, cliente ou valor): qualquer um pode ler (o painel do Televendas é aberto).
-- Só o robô grava (chave de serviço). Pode rodar mais de uma vez.

create table if not exists public.robo_status (
  sistema       text primary key,
  situacao      text,                 -- 'rodando' | 'ok' | 'erro'
  inicio        timestamptz,          -- começo da rodada atual (ou da última)
  fim           timestamptz,          -- fim da última rodada
  ultimo_ok     timestamptz,          -- fim da última rodada que deu certo
  mensagem      text,
  atualizado_em timestamptz default now()
);

alter table public.robo_status enable row level security;
revoke all on public.robo_status from anon, authenticated;
grant select on public.robo_status to anon, authenticated;

drop policy if exists robo_status_ler on public.robo_status;
create policy robo_status_ler on public.robo_status for select to anon, authenticated using (true);

-- Conferência: deve aparecer "sim" nas 2 linhas
select 'tabela robo_status' as item,
       case when to_regclass('public.robo_status') is not null then 'sim' else 'NÃO' end as ok
union all
select 'regra de leitura',
       case when exists (select 1 from pg_policies where tablename = 'robo_status' and policyname = 'robo_status_ler') then 'sim' else 'NÃO' end;
