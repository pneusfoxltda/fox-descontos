-- 68 · Análise de mercado · Conversão por cotação criada → O.S./venda, por medida (TI, 14/12/2026)
-- O Jonathan usa hoje o BI "Itens Cotações Pneus Kaio" (conta os PRODUTOS da cotação, não as cotações). Aqui cada COTAÇÃO conta 1
-- (uma cotação com várias medidas conta uma vez no total e uma vez em cada medida que tem). Cotação que virou O.S. (aberta ou com nota)
-- = venda (mesma regra do funil). O robô conversao_cotacoes.py grava pela API do Movere (status 5 = cotação ainda aberta; status 2/1 =
-- virou O.S.). Só número da cotação/O.S., loja, dia, vendedor, valores e os pneus (medida, segmento, grupo, quantidade): nada de cliente.
-- Quem lê: o admin e o gerente de todas as lojas (Jonathan, ve_todas_ligacoes()). Só o robô (chave de serviço) grava. Pode rodar mais de uma vez.

create table if not exists public.conversao_cotacoes (
  cotacao       text        primary key,          -- nº da cotação (não repete entre lojas)
  loja_cod      text        not null,
  loja          text        not null,             -- MATRIZ, C.AUTO PVH…
  dia           date        not null,             -- dia em que a cotação foi criada
  vendedor      text,                             -- quem fez a cotação (loja ou televendas)
  operador      text,                             -- operador do televendas na O.S. (quando virou)
  valor_cotacao numeric     not null default 0,   -- valor total da cotação (ou da O.S., quando virou)
  pneus         integer     not null default 0,   -- quantidade de pneus de carro na cotação
  itens         jsonb       not null default '[]', -- [{m: "195/65R15", s: "LISO", g: "20084", q: 4}]
  situacao      text        not null default 'pendente',  -- pendente · os (O.S. aberta) · venda (nota emitida)
  os            text,                             -- nº da O.S. (quando virou)
  dia_venda     date,
  valor_venda   numeric,
  tipo_preco    text,                             -- tipo de preço da O.S. (1/11 = VAREJO); a cotação aberta não traz
  atualizado_em timestamptz not null default now()
);
create index if not exists conversao_cotacoes_dia_idx on public.conversao_cotacoes (dia);

alter table public.conversao_cotacoes enable row level security;
drop policy if exists "conversao_cotacoes: ler (admin e gerente de todas)" on public.conversao_cotacoes;
create policy "conversao_cotacoes: ler (admin e gerente de todas)" on public.conversao_cotacoes
  for select to authenticated using ((select public.eh_admin()) or (select public.ve_todas_ligacoes()));
revoke all on public.conversao_cotacoes from anon;
grant select on public.conversao_cotacoes to authenticated;

notify pgrst, 'reload schema';

-- Conferência
select case when to_regclass('public.conversao_cotacoes') is not null then 'ok: tabela da conversão por cotação pronta' else 'FALTA' end as conversao;
