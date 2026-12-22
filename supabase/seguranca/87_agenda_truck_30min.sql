-- ════════════════════════════════════════════════════════════════════════
-- 87 · Carteira Truck de 30 em 30 minutos pela agenda do Supabase (TI, 22/12/2026)
-- Rodar DEPOIS do 86. Horário de Porto Velho:
--   seg–sex: 6h40 (a 1ª, monta a lista do dia), 7h10, 7h40 … 19h10
--   sábado:  6h40, 7h10 … 13h10 · domingo não roda
-- O Truck não depende do cron-job.org, então estes horários avisam o robô de VERDADE já (sempre_valendo),
-- mesmo com a agenda em modo 'teste'. Cada rodada dura ~20 min (entrada minutos = 20).
-- Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

alter table public.agenda_robos add column if not exists sempre_valendo boolean not null default false;

-- Os horários do Truck (nome truck_HHMM)
do $$
declare
  t time := '06:40';
  nomes text[] := '{}';
  n text;
begin
  while t <= '19:10'::time loop
    n := 'truck_' || to_char(t, 'HH24MI');
    nomes := nomes || n;
    insert into public.agenda_robos (nome, workflow, dias, hora, entradas, quando, sempre_valendo)
    values (n, 'carteira-truck.yml',
            case when t <= '13:10'::time then array[1,2,3,4,5,6] else array[1,2,3,4,5] end,
            t, '{"minutos": "20"}'::jsonb,
            case when t = '06:40'::time then 'Carteira Truck (lista do dia + cotações e vendas)' else 'Carteira Truck (cotações e vendas)' end,
            true)
    on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora,
      entradas = excluded.entradas, quando = excluded.quando, sempre_valendo = true;
    t := t + interval '30 minutes';
  end loop;
  delete from public.agenda_robos where nome like 'truck\_%' and not (nome = any(nomes));
end $$;

-- O aviso: o Truck (sempre_valendo) vai para o robô de verdade em qualquer modo
create or replace function public.agenda_disparar(p_nome text)
returns bigint language plpgsql security definer set search_path = public, extensions as $$
declare
  a public.agenda_robos;
  v_modo text;
  tok text;
  wf text;
  corpo jsonb;
  rid bigint;
  agora timestamp := now() at time zone 'America/Porto_Velho';
begin
  select * into a from public.agenda_robos where nome = p_nome;
  if not found then return null; end if;
  select valor into v_modo from public.agenda_config where chave = 'modo';
  v_modo := case when a.sempre_valendo then 'valendo' else coalesce(v_modo, 'teste') end;
  wf := case when v_modo = 'valendo' then a.workflow else 'agenda-teste.yml' end;
  corpo := jsonb_build_object('ref', 'main', 'inputs',
             case when v_modo = 'valendo' then a.entradas else jsonb_build_object('horario', a.nome) end);
  begin
    select decrypted_secret into tok from vault.decrypted_secrets where name = 'github_agenda' limit 1;
  exception when others then tok := null;
  end;
  if coalesce(btrim(tok), '') = '' then
    insert into public.agenda_avisos (nome, workflow, modo, dia, hora, erro, conferido_em)
    values (a.nome, wf, v_modo, agora::date, a.hora, 'Falta a chave do GitHub no cofre (Vault) com o nome github_agenda', now());
    return null;
  end if;
  rid := net.http_post(
    url := 'https://api.github.com/repos/pneusfoxltda/fox-descontos/actions/workflows/' || wf || '/dispatches',
    body := corpo,
    headers := jsonb_build_object('Authorization', 'Bearer ' || btrim(tok), 'Accept', 'application/vnd.github+json',
                                  'X-GitHub-Api-Version', '2022-11-28', 'User-Agent', 'fox-agenda', 'Content-Type', 'application/json'),
    timeout_milliseconds := 15000);
  insert into public.agenda_avisos (nome, workflow, modo, dia, hora, request_id)
  values (a.nome, wf, v_modo, agora::date, a.hora, rid);
  return rid;
end $$;
revoke execute on function public.agenda_disparar(text) from public, anon, authenticated;

-- Liga os horários novos no relógio (e tira os do Truck que saíram da lista)
do $$
declare r record;
begin
  for r in select * from public.agenda_robos where nome like 'truck\_%' loop
    perform cron.schedule('agenda_' || r.nome, public.agenda_cron(r.dias, r.hora), format('select public.agenda_disparar(%L)', r.nome));
  end loop;
  for r in select jobname from cron.job
            where jobname like 'agenda\_truck\_%'
              and substr(jobname, 8) not in (select nome from public.agenda_robos) loop
    perform cron.unschedule(r.jobname);
  end loop;
end $$;

-- 🩺 Monitor: cada horário diz se já vale de verdade (o Truck sim; os outros conforme o modo)
create or replace function public.monitor_agenda()
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare
  agora timestamp := now() at time zone 'America/Porto_Velho';
  hoje date := (now() at time zone 'America/Porto_Velho')::date;
  tem_chave boolean := false;
  desde timestamp;
  v_modo text;
begin
  if not public.eh_admin() then raise exception 'só o admin'; end if;
  select valor::timestamp into desde from public.agenda_config where chave = 'desde';
  select valor into v_modo from public.agenda_config where chave = 'modo';
  begin
    select exists (select 1 from vault.secrets where name = 'github_agenda') into tem_chave;
  exception when others then tem_chave := null;
  end;
  return jsonb_build_object(
    'modo', v_modo,
    'chave', tem_chave,
    'agora', to_char(agora, 'HH24:MI'),
    'hoje', coalesce((
      select jsonb_agg(jsonb_build_object(
               'nome', a.nome, 'workflow', a.workflow, 'hora', to_char(a.hora, 'HH24:MI'), 'quando', a.quando,
               'valendo', a.sempre_valendo or v_modo = 'valendo',
               'situacao', case
                 when v.id is null and desde is not null and hoje + a.hora < desde then 'antes'
                 when v.id is null and a.hora + interval '5 minutes' < agora::time then 'faltou'
                 when v.id is null then 'futuro'
                 when v.status between 200 and 299 then 'ok'
                 when v.erro is not null or v.status is not null then 'erro'
                 else 'enviado' end,
               'erro', v.erro, 'status', v.status, 'modo', v.modo,
               'em', to_char(v.em at time zone 'America/Porto_Velho', 'HH24:MI:SS'))
             order by a.hora, a.nome)
      from public.agenda_robos a
      left join lateral (select * from public.agenda_avisos x where x.nome = a.nome and x.dia = hoje order by x.id desc limit 1) v on true
      where extract(dow from hoje)::int = any(a.dias)), '[]'::jsonb),
    'erros', coalesce((
      select jsonb_agg(jsonb_build_object('dia', to_char(x.dia, 'DD/MM'), 'hora', to_char(x.hora, 'HH24:MI'), 'nome', x.nome,
                                          'status', x.status, 'erro', x.erro) order by x.id desc)
      from (select * from public.agenda_avisos where dia > hoje - 7 and dia < hoje
              and (erro is not null or (status is not null and status not between 200 and 299)) order by id desc limit 30) x), '[]'::jsonb));
end $$;
revoke execute on function public.monitor_agenda() from public, anon;
grant execute on function public.monitor_agenda() to authenticated;

notify pgrst, 'reload schema';

select 'ok' as agenda_truck_87,
       (select count(*) from public.agenda_robos where nome like 'truck\_%') as horarios_truck,
       (select count(*) from cron.job where jobname like 'agenda\_truck\_%') as truck_no_relogio,
       (select string_agg(to_char(hora, 'HH24:MI'), ' ' order by hora) from public.agenda_robos where nome like 'truck\_%') as horas;
