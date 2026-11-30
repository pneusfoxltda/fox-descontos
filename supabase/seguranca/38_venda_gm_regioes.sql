-- 38 · Venda GM por região (TI, 30/11/2026): as regiões das planilhas "Vendas Guajará Região …" do BI, calculadas pela API.
-- gm_vendedores ganha a coluna "regiao" e os períodos 'regiao' (mês) e 'regiao_hoje' (cod = "região|código").
-- Pode rodar duas vezes.
-- ─────────────────────────────────────────────────────────────────────────────────────────────
alter table public.gm_vendedores add column if not exists regiao text not null default '';
alter table public.gm_vendedores drop constraint if exists gm_vendedores_periodo_check;
alter table public.gm_vendedores add constraint gm_vendedores_periodo_check
  check (periodo in ('mes', 'dia', 'regiao', 'regiao_hoje'));
notify pgrst, 'reload schema';

-- Conferência: deve mostrar "regiao" e o "check" novo
select column_name as coluna from information_schema.columns where table_name = 'gm_vendedores' and column_name = 'regiao'
union all
select pg_get_constraintdef(oid) from pg_constraint where conname = 'gm_vendedores_periodo_check';
