-- 63 · Toda venda com operadora do televendas → Kommo como VENDA GANHA (TI Fox Pneus, 13/12/2026)
-- A loja usou a cotação do televendas: a venda já sai com a operadora e não passa pela Validação. Mesmo assim o cliente comprou, então o
-- robô marca o cartão do Kommo como VENDA GANHA (data na 1ª … 6ª Venda e o valor sem centavos no campo Venda). Esta tabela guarda o que
-- já foi para o Kommo (cada venda UMA vez). Só o robô grava (chave de serviço); quem lê é o admin. Pode rodar mais de uma vez.

create table if not exists public.kommo_vendas_tv (
  loja_cod        text        not null,             -- código do estabelecimento no Movere
  os              text        not null,             -- nº da O.S. (repete entre lojas: a chave é loja + O.S.)
  nota            text,
  dia             date,                             -- dia da venda
  valor           numeric(14,2),
  operador_nome   text,                             -- a operadora do televendas que está na O.S.
  kommo_lead      bigint,                           -- cartão do Kommo
  kommo_situacao  text,                             -- ganha · aguardando (cliente sem resposta) · aviso
  kommo_erro      text,
  kommo_em        timestamptz,                      -- quando foi para o Kommo como venda ganha
  kommo_visto_em  timestamptz,
  criado_em       timestamptz not null default now(),
  primary key (loja_cod, os)
);
create index if not exists kommo_vendas_tv_dia on public.kommo_vendas_tv (dia);

alter table public.kommo_vendas_tv enable row level security;
drop policy if exists "kommo_vendas_tv: admin lê" on public.kommo_vendas_tv;
create policy "kommo_vendas_tv: admin lê" on public.kommo_vendas_tv for select to authenticated using (public.eh_admin());

delete from public.kommo_vendas_tv where dia < current_date - 90;    -- guarda 90 dias

notify pgrst, 'reload schema';

select kommo_situacao, count(*) from public.kommo_vendas_tv group by 1 order by 1;
