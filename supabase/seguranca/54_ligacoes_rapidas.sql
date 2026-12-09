-- 54 · Ligações mais rápidas (TI, 09/12/2026: "muito lento as Ligações", a lista e o Dashboard ficavam em "Carregando…")
-- O motivo: a regra de quem vê (RLS) chamava eh_gerente_da_loja(loja) LINHA POR LINHA (cada linha fazia 2 consultas na tabela perfis),
-- e a regra do histórico ainda procurava a ligação de cada linha. Com milhares de linhas, a página esperava o banco por muito tempo.
-- Agora a regra pergunta UMA vez por consulta quem é a pessoa (o "(select …)" faz o banco guardar a resposta) e só compara a loja.
-- Quem vê o quê NÃO muda: admin e gerente de todas veem tudo; gerente da loja vê a loja; vendedor vê os clientes dele.
-- Pode rodar mais de uma vez.

-- Loja que a pessoa gerencia (gerente da loja, ativo); nula para quem não é gerente de loja
create or replace function public.loja_que_gerencio()
returns text
language sql stable security definer
set search_path = public
as $$
  select loja from public.perfis
   where id = auth.uid() and ativo and loja is not null
     and (papel_ligacoes = 'gerente' or dash_ligacoes)
   limit 1;
$$;
revoke execute on function public.loja_que_gerencio() from public, anon;
grant  execute on function public.loja_que_gerencio() to authenticated;

drop policy if exists "ligacoes: ver (seus clientes, gerente ou admin)" on public.ligacoes;
create policy "ligacoes: ver (seus clientes, gerente ou admin)" on public.ligacoes
  for select to authenticated
  using ((select public.ve_todas_ligacoes())
         or responsavel_id = (select auth.uid())
         or loja = (select public.loja_que_gerencio()));

drop policy if exists "ligacoes_historico: ver (gerente ou admin)" on public.ligacoes_historico;
create policy "ligacoes_historico: ver (gerente ou admin)" on public.ligacoes_historico
  for select to authenticated
  using ((select public.ve_todas_ligacoes())
         or ligacao_id in (select l.id from public.ligacoes l where l.loja = (select public.loja_que_gerencio())));

-- Índices para o jeito que a página busca (pelo dia da cotação, do mais novo; e os clientes de cada vendedor)
create index if not exists ligacoes_data_cotacao_idx on public.ligacoes (data_cotacao desc, cotacao);
create index if not exists ligacoes_responsavel_idx on public.ligacoes (responsavel_id);

analyze public.ligacoes;
analyze public.ligacoes_historico;
notify pgrst, 'reload schema';

select 'ligações mais rápidas' as passo, count(*) as clientes from public.ligacoes;
