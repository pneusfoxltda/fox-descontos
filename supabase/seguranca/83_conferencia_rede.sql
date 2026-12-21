-- ═════════════════════════════════════════════════════════════════════════
-- 83 · Conferência do Resultado Geral Rede Fox Pneus com o BI (TI, 21/12/2026)
-- O painel da Rede passa a usar a API do Movere (vendas até HOJE) e o BI do Kleber fica só para conferir (até ontem),
-- nota por nota. A conferência vai na mesma tabela das outras (conferencia_bi, SQL 36) com sistema = 'rede'.
-- Quem lê a da Rede: só quem vê a Rede (ve_rede(), SQL 82: admin e supervisores). As outras continuam como antes.
-- Rodar DEPOIS do SQL 82. Pode rodar duas vezes.
-- ═════════════════════════════════════════════════════════════════════════
alter table public.conferencia_bi drop constraint if exists conferencia_bi_sistema_check;
alter table public.conferencia_bi add constraint conferencia_bi_sistema_check
  check (sistema in ('televendas', 'varejo', 'atacado', 'rede'));

drop policy if exists "conferencia_bi: login ativo lê" on public.conferencia_bi;
create policy "conferencia_bi: login ativo lê" on public.conferencia_bi for select to authenticated
  using (public.perfil_ativo() and (sistema <> 'rede' or public.ve_rede()));

notify pgrst, 'reload schema';

-- Conferência: deve mostrar "rede liberada: sim"
select 'rede liberada' as item,
       case when pg_get_constraintdef(oid) like '%rede%' then 'sim' else 'NÃO' end as ok
  from pg_constraint where conname = 'conferencia_bi_sistema_check';
