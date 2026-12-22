-- ════════════════════════════════════════════════════════════════════════
-- 89 · Carteira Truck: o orçamento que virou venda no Movere (TI, 22/12/2026)
-- O robô liga cada orçamento (cotação) à O.S. com nota em que ele virou e grava a O.S. e a hora da venda.
-- Na tela, o quadro "Orçamentos 4 dias" mostra "Venda ganha" SÓ no orçamento que virou a venda, com
-- "Venda confirmada: Sistema Movere HH:MM", e o status do cliente passa a "Comprou" sozinho.
-- Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

alter table public.carteira_truck_orcamentos add column if not exists venda_os text;
alter table public.carteira_truck_orcamentos add column if not exists venda_em timestamptz;

notify pgrst, 'reload schema';

select 'ok' as truck_orcamento_venda_89,
       (select count(*) from information_schema.columns
         where table_schema = 'public' and table_name = 'carteira_truck_orcamentos' and column_name in ('venda_os', 'venda_em')) as colunas_novas;
