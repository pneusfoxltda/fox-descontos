-- ═════════════════════════════════════════════════════════════════════════
-- 84 · Resultado Atacado: Passeio × Truck + metas de dezembro/2026 (TI, 22/12/2026)
-- · Coluna "truck" (venda dos itens de pneu de caminhão, famílias 17/31/35 do cadastro do Movere) em atacado_vendedores e
--   atacado_lojas. Passeio = venda − truck. Vazio = o robô não conseguiu separar naquela rodada.
-- · Metas de dezembro/2026 da planilha "Objetivo Venda Atacado" (Meta; a Super = Meta + 15% e a Mega = Super + 15% são
--   calculadas na página). Objetivo geral R$ 5.000.000. Kleber sem meta. Não sobrescreve meta já mudada pela página.
-- Pode rodar duas vezes.
-- ═════════════════════════════════════════════════════════════════════════
alter table public.atacado_vendedores add column if not exists truck numeric;
alter table public.atacado_lojas      add column if not exists truck numeric;

insert into public.atacado_metas (mes, chave, nome, meta, alterado_por) values
  ('2026-12-01', 'v:322540', 'ALYSSANDRA SALES MARINHO',        570000, 'planilha do TI (SQL 84)'),
  ('2026-12-01', 'v:318707', 'CAMILA RAMOS BRILHANTE',          920000, 'planilha do TI (SQL 84)'),
  ('2026-12-01', 'v:291608', 'NIORRANA CARRIÇO GHISLERI',      1040000, 'planilha do TI (SQL 84)'),
  ('2026-12-01', 'v:303101', 'NAYZA MINELLI PEREIRA OLIVEIRA', 1000000, 'planilha do TI (SQL 84)'),
  ('2026-12-01', 'v:309110', 'CAMILA DA SILVA FEITOZA',        1000000, 'planilha do TI (SQL 84)'),
  ('2026-12-01', 'v:324865', 'RAFAELA FERNANDES DA SILVA',      470000, 'planilha do TI (SQL 84)')
on conflict (mes, chave) do nothing;

notify pgrst, 'reload schema';

-- Conferência: deve mostrar "metas dez/2026: 6 vendedores · 5.000.000" e "coluna truck: sim"
select 'metas dez/2026: ' || count(*) || ' vendedores' as item, to_char(sum(meta), 'FM9G999G999') as valor
  from public.atacado_metas where mes = '2026-12-01' and chave like 'v:%'
union all
select 'coluna truck', case when count(*) = 2 then 'sim' else 'NÃO' end
  from information_schema.columns where table_schema = 'public' and column_name = 'truck'
   and table_name in ('atacado_vendedores', 'atacado_lojas');
