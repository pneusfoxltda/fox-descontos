-- 37 · Venda GM (Guajará-Mirim) na página do Atacado (TI, 29/11/2026)
-- Vendas da loja de Guajará-Mirim por vendedor: o mês (periodo 'mes') e cada dia (periodo 'dia'), com os pneus.
-- Sem meta. Grava só o robô (chave de serviço); lê quem tem login ATIVO. Pode rodar duas vezes.
-- ─────────────────────────────────────────────────────────────────────────────────────────────
create table if not exists public.gm_vendedores (
  mes           date    not null,              -- 1º dia do mês
  periodo       text    not null check (periodo in ('mes', 'dia')),
  dia           date    not null,              -- 'mes': até que dia · 'dia': o dia
  cod           text    not null,              -- código do vendedor no Movere
  nome          text    not null,
  venda         numeric not null default 0,    -- vendas − devoluções
  vendas        int     not null default 0,    -- quantas vendas (notas)
  pneus         numeric not null default 0,
  pneus_vendas  int     not null default 0,
  atualizado_em timestamptz not null default now(),
  primary key (mes, periodo, dia, cod)
);

alter table public.gm_vendedores enable row level security;
drop policy if exists "gm_vendedores: login ativo lê" on public.gm_vendedores;
create policy "gm_vendedores: login ativo lê" on public.gm_vendedores for select to authenticated using (public.perfil_ativo());
revoke all on public.gm_vendedores from anon;
grant select on public.gm_vendedores to authenticated;

notify pgrst, 'reload schema';

-- Conferência: deve mostrar "sim"
select 'gm_vendedores trancada' as tabela, case when relrowsecurity then 'sim' else 'NÃO' end as ok
  from pg_class where oid = 'public.gm_vendedores'::regclass;
