-- 117 · Carteira Atacado 2.0: Super Meta e Mega Meta (TI, 31/12/2026)
-- Duas colunas novas nas metas do Atacado (✏️ Editar metas) e os valores de dezembro das 6 vendedoras.
-- SÓ a Carteira Atacado: nada do Truck muda. Pode rodar 2 vezes: não troca valor que o gestor já preencheu.

alter table public.carteira_atacado_metas add column if not exists super_meta numeric check (super_meta >= 0);
alter table public.carteira_atacado_metas add column if not exists mega_meta  numeric check (mega_meta >= 0);

update public.carteira_atacado_metas m
   set super_meta = v.s, mega_meta = v.g
  from (values ('318707',  920000, 1058000, 1216700),
               ('322540',  570000,  655500,  753825),
               ('309110', 1000000, 1150000, 1322500),
               ('303101', 1000000, 1150000, 1322500),
               ('291608', 1040000, 1196000, 1375400),
               ('324865',  470000,  540500,  621575)) as v(cod, meta, s, g)
 where m.mes = '2026-12' and m.vendedor_cod = v.cod and m.meta = v.meta
   and m.super_meta is null and m.mega_meta is null;

notify pgrst, 'reload schema';

-- Conferência: 6 vendedoras + o total (5.000.000 · 5.750.000 · 6.612.500)
select coalesce(v.apelido, 'TOTAL') as vendedora, sum(m.meta) as meta, sum(m.super_meta) as super_meta, sum(m.mega_meta) as mega_meta
  from public.carteira_atacado_metas m join public.carteira_atacado_vendedores v on v.cod = m.vendedor_cod
 where m.mes = '2026-12' group by grouping sets ((v.apelido), ()) order by grouping(v.apelido), 1;
