-- 46 · Função "Gerente do atacado" (TI, 03/12/2026: acesso do Kleber)
-- Quem tem 'gerente_atacado' em perfis.funcoes (escolhido no /admin) muda as metas e os dias úteis do Resultado Atacado,
-- como o admin e o gerente de todas as lojas. NÃO muda as metas do Varejo e NÃO vê as Ligações das lojas.
-- Ver o Atacado, a Venda GM e os Resultados já vale para qualquer login ativo. Pode rodar duas vezes.

create or replace function public.edita_metas_atacado()
returns boolean
language sql stable security definer
set search_path = public
as $$
  select public.ve_todas_ligacoes()
      or exists (select 1 from public.perfis where id = auth.uid() and ativo and 'gerente_atacado' = any(funcoes));
$$;
revoke execute on function public.edita_metas_atacado() from public, anon;
grant  execute on function public.edita_metas_atacado() to authenticated;

drop policy if exists "atacado_metas: grava" on public.atacado_metas;
create policy "atacado_metas: grava" on public.atacado_metas for insert to authenticated with check (public.edita_metas_atacado());
drop policy if exists "atacado_metas: muda" on public.atacado_metas;
create policy "atacado_metas: muda" on public.atacado_metas for update to authenticated using (public.edita_metas_atacado()) with check (public.edita_metas_atacado());
drop policy if exists "atacado_metas: apaga" on public.atacado_metas;
create policy "atacado_metas: apaga" on public.atacado_metas for delete to authenticated using (public.edita_metas_atacado());

notify pgrst, 'reload schema';

select nome, email, ativo from public.perfis where 'gerente_atacado' = any(funcoes);
