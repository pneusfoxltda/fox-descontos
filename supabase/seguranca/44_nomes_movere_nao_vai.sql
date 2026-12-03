-- 44 · "É quem?" no /admin: opção "🚫 Não vai para os vendedores" (TI, 03/12/2026)
-- Nome do Movere que faz cotação na loja mas não é vendedor nem gerente dela (atacado, televendas, outro setor):
-- o admin marca "não vai" e o nome sai do aviso amarelo (Ligações e /admin). As cotações dele já não entram (robô, regra de 03/12).
-- Se depois o admin escolher uma pessoa no "É quem?", as próximas cotações vão para ela. Pode rodar duas vezes.

alter table public.ligacoes_nomes_movere add column if not exists ignorar boolean not null default false;

drop policy if exists "nomes_movere: admin muda" on public.ligacoes_nomes_movere;
create policy "nomes_movere: admin muda" on public.ligacoes_nomes_movere for update to authenticated
  using (public.eh_admin()) with check (public.eh_admin());
grant update (ignorar) on public.ligacoes_nomes_movere to authenticated;

notify pgrst, 'reload schema';

select count(*) as nomes, count(*) filter (where ignorar) as marcados_nao_vai from public.ligacoes_nomes_movere;
