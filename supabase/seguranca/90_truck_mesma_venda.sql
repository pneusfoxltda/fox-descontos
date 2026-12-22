-- ════════════════════════════════════════════════════════════════════════
-- 90 · Carteira Truck: vários orçamentos do mesmo cliente com a MESMA medida = 1 venda só (TI, 22/12/2026)
-- O orçamento que virou a venda fica com venda_os (SQL 89). Os outros orçamentos do mesmo cliente, feitos até o dia da venda,
-- que têm a medida que foi vendida também mostram "Venda ganha", mas com venda_de = nº do orçamento que virou a venda
-- (na conta vale só um). Orçamento com outra medida continua aberto. Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

alter table public.carteira_truck_orcamentos add column if not exists venda_de text;

notify pgrst, 'reload schema';

select 'ok' as truck_mesma_venda_90,
       (select count(*) from information_schema.columns
         where table_schema = 'public' and table_name = 'carteira_truck_orcamentos' and column_name = 'venda_de') as coluna_nova;
