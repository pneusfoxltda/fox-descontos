-- 80 · App de descontos: permissões uma a uma (TI, 20/12/2026)
-- Antes o nível "Comercial" juntava cadastrar + consultar + liberar. Agora, no 🔐 Acessos, cada uma é marcada sozinha:
--   desc_cadastrar = cadastrar desconto · desc_consultar = consultar (SÓ VER, sem editar) · desc_liberar = liberar, editar e marcar perdida
--   gerente = Dashboard · televendas = pedido do televendas · admin = tudo (como antes)
-- O BANCO passa a obedecer: só quem tem "Liberar" (ou o Comercial antigo) altera um desconto, mesmo tentando por fora da tela.
-- Quem é Comercial hoje passa para as três permissões (exatamente o que já podia). "comercial" continua valendo como as três.
-- Rodar DEPOIS de publicar o PR (o App novo entende as permissões novas). Pode rodar duas vezes.

-- 1) Regras da tabela descontos
drop policy if exists "descontos: ver (quem tem nivel)" on public.descontos;
create policy "descontos: ver (quem tem nivel)" on public.descontos
  for select to authenticated
  using (public.tem_funcao('comercial') or public.tem_funcao('gerente') or public.tem_funcao('televendas')
         or public.tem_funcao('desc_cadastrar') or public.tem_funcao('desc_consultar') or public.tem_funcao('desc_liberar'));

drop policy if exists "descontos: cadastrar (comercial, televendas)" on public.descontos;
create policy "descontos: cadastrar (comercial, televendas)" on public.descontos
  for insert to authenticated
  with check (public.tem_funcao('comercial') or public.tem_funcao('televendas') or public.tem_funcao('desc_cadastrar'));

drop policy if exists "descontos: editar e liberar (comercial)" on public.descontos;
create policy "descontos: editar e liberar (comercial)" on public.descontos
  for update to authenticated
  using (public.tem_funcao('comercial') or public.tem_funcao('desc_liberar'))
  with check (public.tem_funcao('comercial') or public.tem_funcao('desc_liberar'));

-- 2) Quem é Comercial passa para as três permissões novas (o que já podia fazer)
update public.perfis
   set funcoes = array(select distinct x from unnest(array_remove(funcoes, 'comercial')
                       || array['desc_cadastrar', 'desc_consultar', 'desc_liberar']) x order by 1)
 where 'comercial' = any(funcoes);

notify pgrst, 'reload schema';

select 'ok: permissões do App de descontos prontas' as descontos_permissoes,
       count(*) filter (where 'desc_cadastrar' = any(funcoes)) as cadastram,
       count(*) filter (where 'desc_consultar' = any(funcoes)) as consultam,
       count(*) filter (where 'desc_liberar' = any(funcoes)) as liberam
  from public.perfis;
