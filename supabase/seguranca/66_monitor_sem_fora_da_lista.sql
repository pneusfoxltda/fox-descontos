-- 66 · Monitor sem os clientes que já saíram da lista + os 3 clientes do Matheus de volta para ele (TI Fox Pneus, 14/12/2026)
-- 1) O 🩺 Monitor contava em "Clientes sem vendedor responsável" (e em "abertos" da tabela das lojas) também os clientes que já saíram
--    da lista (fora_controle: cotação de quem não é vendedor nem gerente da loja, televendas tirado etc.). Agora não conta.
--    Mesmo jeito do SQL 20: muda só esses trechos da função que está no banco (pode rodar duas vezes).
-- 2) CACOAL: 3 clientes de 02/12 cotados pelo Matheus ficaram sem vendedor responsável (ele estava de folga; voltou em 14/12).
--    Voltam para ele, com o registro no histórico. Só os que estão sem responsável, na lista e em aberto.

do $$
declare def text; novo text;
begin
  select pg_get_functiondef('public.monitor_resumo()'::regprocedure) into def;
  if position('not fora_controle' in def) = 0 then
    novo := replace(def,  'filter (where responsavel_id is null and status in (', 'filter (where responsavel_id is null and not fora_controle and status in (');
    novo := replace(novo, 'g.loja = lj.loja and g.responsavel_id is null', 'g.loja = lj.loja and not g.fora_controle and g.responsavel_id is null');
    novo := replace(novo, 'where g.loja = lj.loja and g.status in (', 'where g.loja = lj.loja and not g.fora_controle and g.status in (');
    if novo = def then raise exception 'não achei os trechos do Monitor para mudar (nada foi alterado)'; end if;
    execute novo;
  end if;
end $$;

-- 2) Os clientes do Matheus (CACOAL) sem responsável voltam para ele
with m as (
  select id, coalesce(nullif(apelido, ''), split_part(nome, ' ', 1)) as nome_curto
    from public.perfis
   where loja = 'CACOAL' and ativo and coalesce(ferias, false) = false
     and (upper(nome) like 'MATHEUS%' or upper(coalesce(nome_movere, '')) like 'MATHEUS%RODRIGUES%')
   limit 2
), um as (select * from m where (select count(*) from m) = 1),
mudou as (
  update public.ligacoes l
     set responsavel_id = um.id, responsavel_nome = um.nome_curto, distribuido_em = now()
    from um
   where l.loja = 'CACOAL' and l.responsavel_id is null and not l.fora_controle
     and upper(coalesce(l.operador, '')) like 'MATHEUS%RODRIGUES%'
     and l.status in ('pendente', 'nao_atende', 'retornar', 'aguardando_wa', 'agendou')
  returning l.id, l.status, um.nome_curto
)
insert into public.ligacoes_historico (ligacao_id, quem, status, obs)
select id, 'Admin (TI)', status, 'Responsável: ' || nome_curto || ' (voltou da folga)' from mudou;

notify pgrst, 'reload schema';

-- Conferência: clientes sem responsável que ainda estão na lista (o Monitor passa a mostrar este número)
select count(*) filter (where not fora_controle) as sem_responsavel_na_lista,
       count(*) filter (where fora_controle)     as sem_responsavel_fora_da_lista
  from public.ligacoes
 where data_cotacao >= current_date - 14 and responsavel_id is null
   and status in ('pendente', 'nao_atende', 'retornar', 'aguardando_wa', 'agendou');
