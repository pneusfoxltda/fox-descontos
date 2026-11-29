-- ═════════════════════════════════════════════════════════════════════════
-- 36 · Conferência API do Movere × BI (Analytics), até ontem (TI, 29/11/2026)
-- Uma linha por sistema (televendas | varejo | atacado) × mês × grupo (operadora, loja ou vendedor):
-- valor pela API, valor no BI, diferença e os MOTIVOS (cliente, nota, O.S., dia, valor, o que aconteceu).
-- Grava só o robô (chave de serviço). Lê quem tem login ATIVO (tem nome de cliente: nada aberto).
-- Pode rodar duas vezes.
-- ═════════════════════════════════════════════════════════════════════════
create table if not exists public.conferencia_bi (
  sistema       text        not null check (sistema in ('televendas', 'varejo', 'atacado')),
  mes           date        not null,                 -- 1º dia do mês
  grupo         text        not null,                 -- operadora, loja ou vendedor
  ate           date        not null,                 -- conferido até este dia (ontem)
  api           numeric     not null default 0,
  bi            numeric     not null default 0,
  diferenca     numeric     not null default 0,       -- api − bi
  motivos       jsonb       not null default '[]'::jsonb,
  atualizado_em timestamptz not null default now(),
  primary key (sistema, mes, grupo)
);

alter table public.conferencia_bi enable row level security;
drop policy if exists "conferencia_bi: login ativo lê" on public.conferencia_bi;
create policy "conferencia_bi: login ativo lê" on public.conferencia_bi for select to authenticated using (public.perfil_ativo());
revoke all on public.conferencia_bi from anon;
grant select on public.conferencia_bi to authenticated;

notify pgrst, 'reload schema';

-- Conferência: deve mostrar "sim"
select 'conferencia_bi trancada' as tabela, case when relrowsecurity then 'sim' else 'NÃO' end as ok
  from pg_class where oid = 'public.conferencia_bi'::regclass;
