-- 40 · Ligações: "fora do controle" (decisão do TI, 01/12/2026)
-- As cotações do televendas de 30/11 que um vendedor JÁ TRABALHOU (ficaram depois do SQL 39) saem da LISTA das Ligações,
-- mas o trabalho feito continua contando no Dashboard (o histórico fica). Nada é apagado.
-- A página e os avisos escondem as linhas com fora_controle = true. Pode rodar duas vezes.

alter table public.ligacoes add column if not exists fora_controle boolean not null default false;

update public.ligacoes
   set fora_controle = true
 where data_cotacao = date '2026-11-30'
   and coalesce(origem, 'televendas') = 'televendas'
   and not fora_controle;

-- Resultado: quantas ficaram fora do controle, por loja
select loja, count(*) as fora_do_controle
  from public.ligacoes
 where fora_controle
 group by loja
 order by loja;
