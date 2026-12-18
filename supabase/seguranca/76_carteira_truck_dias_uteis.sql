-- 76 · Carteira Ativa Truck: dias úteis do mês nas metas (TI, 18/12/2026).
-- O dia que NÃO conta (feriado, folga) fica em carteira_truck_metas com vendedor_cod = 'feriado_DD' e meta 0 (como no Varejo).
-- Todo vendedor do Truck precisa LER essas linhas para ver o "% desejado do dia"; mudar continua só com a Bel e o admin.
-- Rodar depois do 75. Pode rodar duas vezes.
drop policy if exists "carteira_truck_metas: le" on public.carteira_truck_metas;
create policy "carteira_truck_metas: le" on public.carteira_truck_metas for select to authenticated
  using ((select public.ve_carteira_truck_tudo())
         or vendedor_cod = (select public.meu_cod_truck())
         or vendedor_cod ~ '^feriado_\d{2}$');
notify pgrst, 'reload schema';
select 'ok' as carteira_truck_dias_uteis,
       (select count(*) from public.carteira_truck_metas where vendedor_cod ~ '^feriado_\d{2}$') as dias_que_nao_contam;
