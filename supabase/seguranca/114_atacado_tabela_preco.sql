-- ════════════════════════════════════════════════════════════════════
-- 114 · CARTEIRA ATACADO: tabela de preço do cliente, para a coroa 👑 dos ATACADO PREMIUM (TI, 31/12/2026)
-- Só acrescenta 1 coluna na Carteira Atacado; o robô preenche com o cadastro do Movere. Nada do Truck muda.
-- Pode rodar 2 vezes.
-- ════════════════════════════════════════════════════════════════════
alter table public.carteira_atacado add column if not exists tabela_preco text;

notify pgrst, 'reload schema';

select 'ok' as atacado_tabela_preco_114,
       count(*) filter (where na_carteira and cod_cliente > 0) as clientes,
       count(*) filter (where na_carteira and tabela_preco is not null) as com_tabela,
       count(*) filter (where na_carteira and tabela_preco ilike '%PREMIUM%') as premium
  from public.carteira_atacado;
