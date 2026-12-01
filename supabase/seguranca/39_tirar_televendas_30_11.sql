-- 39 · Ligações: tirar da lista as cotações do TELEVENDAS do dia 30/11/2026 (decisão do TI, 01/12/2026)
-- Desde 01/12 só as cotações das LOJAS entram na lista (PR 141). A rodada das 6h45 de 01/12 já tinha importado o dia 30/11
-- com as do televendas; este SQL tira só essas (origem = televendas, cotação de 30/11).
-- Ficam na lista: as das lojas e as do televendas que um vendedor JÁ TRABALHOU (ligou, anotou, mudou o status).
-- Antes de apagar, guarda uma cópia (com o histórico) em ligacoes_removidas_39 (só o admin pelo SQL Editor).
-- Pode rodar duas vezes: na 2ª não acha mais nada para tirar.

create table if not exists public.ligacoes_removidas_39 (
  id         bigint primary key,
  dados      jsonb not null,
  historico  jsonb,
  removido_em timestamptz not null default now()
);
alter table public.ligacoes_removidas_39 enable row level security;   -- sem regra: só o SQL Editor / chave de serviço

with alvo as (
  select l.* from public.ligacoes l
   where l.data_cotacao = date '2026-11-30'
     and coalesce(l.origem, 'televendas') = 'televendas'
     and not exists (   -- trabalho de uma pessoa (não conta robô, divisão automática, troca de responsável, férias, nome)
       select 1 from public.ligacoes_historico h
        where h.ligacao_id = l.id
          and h.quem not like 'Robô%'
          and h.quem !~* '^divis[aã]o autom'
          and coalesce(h.obs, '') not like 'Responsável: %'
          and coalesce(h.obs, '') not like '% de férias%'
          and h.status <> 'nome_cliente')
)
insert into public.ligacoes_removidas_39 (id, dados, historico)
select a.id, to_jsonb(a), (select jsonb_agg(to_jsonb(h)) from public.ligacoes_historico h where h.ligacao_id = a.id)
  from alvo a
on conflict (id) do nothing;

delete from public.ligacoes l
 using public.ligacoes_removidas_39 r
 where r.id = l.id;

-- Resultado: quantas saíram (por loja) e quantas do televendas de 30/11 ficaram (já trabalhadas)
select 'saiu' as situacao, (r.dados->>'loja') as loja, count(*) as clientes
  from public.ligacoes_removidas_39 r group by 2
union all
select 'ficou (já trabalhada)', l.loja, count(*)
  from public.ligacoes l
 where l.data_cotacao = date '2026-11-30' and coalesce(l.origem, 'televendas') = 'televendas'
 group by 2
order by 1, 2;
