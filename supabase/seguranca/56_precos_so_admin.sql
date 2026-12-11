-- 56 · Preços e estoque: por enquanto SÓ O ADMIN lê (TI, 10/12/2026: "por enquanto somente eu, admin, para poder testar").
-- Para liberar depois para todos com login ativo, rodar de novo a regra do SQL 55 (perfil_ativo).
-- Pode rodar mais de uma vez.
drop policy if exists "precos_estoque: ler (login ativo)" on public.precos_estoque;
drop policy if exists "precos_estoque: ler (só admin, em teste)" on public.precos_estoque;
create policy "precos_estoque: ler (só admin, em teste)" on public.precos_estoque
  for select to authenticated using ((select public.eh_admin()));
