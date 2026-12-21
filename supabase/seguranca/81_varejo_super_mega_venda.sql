-- 81 · Varejo: Super e Mega do FATURAMENTO por loja, opcionais (TI, 21/12/2026)
-- Vazio = como antes: Super = Meta + 10% e Mega = Meta + 20%. Pode rodar mais de uma vez.
alter table public.varejo_metas add column if not exists super_venda numeric(14,2);
alter table public.varejo_metas add column if not exists mega_venda  numeric(14,2);
select 'ok: colunas super_venda e mega_venda' as resultado;
