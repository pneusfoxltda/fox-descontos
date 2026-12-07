-- 48 · Resultado Varejo: "Vendido ontem" e "Pneus ontem" (TI, 05/12/2026)
-- O robô passa a gravar também o período 'ontem' (o dia útil anterior: segunda → sábado) nas tabelas do Varejo.
-- Só aumenta a lista de períodos aceitos. Pode rodar mais de uma vez.

alter table public.varejo_lojas drop constraint if exists varejo_lojas_periodo_check;
alter table public.varejo_lojas add constraint varejo_lojas_periodo_check check (periodo in ('mes', 'hoje', 'ontem'));

alter table public.varejo_vendedores drop constraint if exists varejo_vendedores_periodo_check;
alter table public.varejo_vendedores add constraint varejo_vendedores_periodo_check check (periodo in ('mes', 'hoje', 'ontem'));

notify pgrst, 'reload schema';
