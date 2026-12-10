-- 57 · Preços e estoque: marca e código de fabricação (TI, 10/12/2026: "aparecer dessa forma", a tabela igual à do Movere:
-- Cód · Descrição · Marca · Cód. Fabricação · Qtd · Preço Unit. · %Desc. · Preço Total). Vêm de /api/Itens. Pode rodar mais de uma vez.
alter table public.precos_estoque add column if not exists marca text not null default '';
alter table public.precos_estoque add column if not exists cod_fabricacao text not null default '';
