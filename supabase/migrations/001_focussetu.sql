begin;
create table if not exists public.focussetu_profiles (
  player_id text primary key check (player_id ~ '^[a-f0-9]{24}$'),
  owner_digest text not null unique check (owner_digest ~ '^[a-f0-9]{64}$'),
  nickname text not null check (char_length(nickname) between 1 and 24),
  minutes integer not null check (minutes between 0 and 525600),
  goals integer not null check (goals between 0 and 30)
);
create index if not exists focussetu_rank_idx on public.focussetu_profiles(minutes desc,goals desc,player_id);
create table if not exists public.focussetu_posts (
  post_id text primary key check (post_id ~ '^[a-f0-9]{32}$'),
  player_id text not null check (player_id ~ '^[a-f0-9]{24}$'),
  owner_digest text not null check (owner_digest ~ '^[a-f0-9]{64}$'),
  nickname text not null check (char_length(nickname) between 1 and 24),
  minutes integer not null check (minutes between 0 and 525600),
  goals integer not null check (goals between 0 and 30),
  status text not null check (char_length(status)<=160),
  created_at timestamptz not null default now()
);
create index if not exists focussetu_feed_idx on public.focussetu_posts(created_at desc,post_id);
create index if not exists focussetu_owner_posts_idx on public.focussetu_posts(owner_digest,created_at);
create table if not exists public.focussetu_mutations (
  owner_digest text primary key check (owner_digest ~ '^[a-f0-9]{64}$'),
  last_at timestamptz not null
);
create index if not exists focussetu_mutations_at_idx on public.focussetu_mutations(last_at);
create table if not exists public.focussetu_ai_quota (
  day date not null,
  client_digest text not null check (client_digest='global' or client_digest ~ '^[a-f0-9]{32}$'),
  attempts integer not null check (attempts between 0 and 30),
  last_at timestamptz not null,
  primary key(day,client_digest)
);
alter table public.focussetu_profiles enable row level security;
alter table public.focussetu_posts enable row level security;
alter table public.focussetu_mutations enable row level security;
alter table public.focussetu_ai_quota enable row level security;
revoke all on public.focussetu_profiles,public.focussetu_posts,public.focussetu_mutations,public.focussetu_ai_quota from public,anon,authenticated;
grant select,insert,update,delete on public.focussetu_profiles,public.focussetu_posts,public.focussetu_mutations,public.focussetu_ai_quota to service_role;
create or replace function public.focussetu_snapshot()
returns jsonb language sql stable security invoker set search_path='' as $$
select jsonb_build_object(
 'players',coalesce((select jsonb_agg(jsonb_build_object('playerId',p.player_id,'nickname',p.nickname,'minutes',p.minutes,'goals',p.goals,'xp',p.goals*50,'level',1+p.goals/4) order by p.minutes desc,p.goals desc,p.player_id) from (select * from public.focussetu_profiles order by minutes desc,goals desc,player_id limit 50)p),'[]'::jsonb),
 'posts',coalesce((select jsonb_agg(jsonb_build_object('postId',p.post_id,'playerId',p.player_id,'nickname',p.nickname,'minutes',p.minutes,'goals',p.goals,'xp',p.goals*50,'level',1+p.goals/4,'status',p.status,'timestamp',floor(extract(epoch from p.created_at))::bigint) order by p.created_at desc,p.post_id) from (select * from public.focussetu_posts where created_at>=now()-interval '30 days' order by created_at desc,post_id limit 20)p),'[]'::jsonb)
);
$$;
create or replace function public.focussetu_mutate(
 p_action text,p_owner text,p_player text,p_nickname text,p_minutes integer,p_goals integer,p_status text,p_post text
) returns jsonb language plpgsql security invoker set search_path='' as $$
declare t timestamptz:=clock_timestamp(); affected integer;
begin
 if p_owner is null or p_owner !~ '^[a-f0-9]{64}$' or p_player is null or p_player !~ '^[a-f0-9]{24}$' then return jsonb_build_object('error','Invalid player.'); end if;
 perform pg_advisory_xact_lock(hashtextextended('focussetu-owner:'||p_owner,0));
 if p_action in ('publish','post') then
  if exists(select 1 from public.focussetu_mutations where owner_digest=p_owner and last_at>t-interval '5 seconds') then return jsonb_build_object('error','Please wait five seconds between updates.'); end if;
  delete from public.focussetu_mutations where last_at<t-interval '1 day';
  delete from public.focussetu_posts where created_at<t-interval '30 days';
  if p_action='publish' then
   insert into public.focussetu_profiles(player_id,owner_digest,nickname,minutes,goals) values(p_player,p_owner,p_nickname,p_minutes,p_goals)
   on conflict(player_id) do update set nickname=excluded.nickname,minutes=excluded.minutes,goals=excluded.goals
   where focussetu_profiles.owner_digest=excluded.owner_digest;
   get diagnostics affected=row_count;
   if affected=0 then return jsonb_build_object('error','Player credential does not match.'); end if;
  else
   if (select count(*) from public.focussetu_posts where owner_digest=p_owner)>=50 then return jsonb_build_object('error','You can keep up to 50 posts. Delete an older post first.'); end if;
   insert into public.focussetu_posts(post_id,player_id,owner_digest,nickname,minutes,goals,status) values(p_post,p_player,p_owner,p_nickname,p_minutes,p_goals,p_status);
  end if;
  insert into public.focussetu_mutations(owner_digest,last_at) values(p_owner,t)
  on conflict(owner_digest) do update set last_at=excluded.last_at;
 elsif p_action='remove' then
  delete from public.focussetu_profiles where owner_digest=p_owner and player_id=p_player;
  delete from public.focussetu_posts where owner_digest=p_owner and player_id=p_player;
  delete from public.focussetu_mutations where owner_digest=p_owner;
 elsif p_action='removePost' then
  delete from public.focussetu_posts where post_id=p_post and owner_digest=p_owner and player_id=p_player;
  get diagnostics affected=row_count;
  if affected=0 then return jsonb_build_object('error','Post not found or not owned by this browser.'); end if;
 else return jsonb_build_object('error','Unknown community action.'); end if;
 return public.focussetu_snapshot() || jsonb_build_object('playerId',p_player);
end;
$$;
create or replace function public.focussetu_reserve_ai(p_client text)
returns boolean language plpgsql security invoker set search_path='' as $$
declare t timestamptz; d date; g integer; c integer; last_request timestamptz;
begin
 if p_client is null or p_client !~ '^[a-f0-9]{32}$' then return false; end if;
 perform pg_advisory_xact_lock(hashtextextended('focussetu-ai-quota',0));
 t:=clock_timestamp(); d:=(t at time zone 'UTC')::date;
 delete from public.focussetu_ai_quota where day<d-1;
 select attempts into g from public.focussetu_ai_quota where day=d and client_digest='global';
 select attempts into c from public.focussetu_ai_quota where day=d and client_digest=p_client;
 select max(last_at) into last_request from public.focussetu_ai_quota where day in (d,d-1) and client_digest=p_client;
 if coalesce(g,0)>=30 or coalesce(c,0)>=5 or last_request>t-interval '20 seconds' then return false; end if;
 insert into public.focussetu_ai_quota(day,client_digest,attempts,last_at) values(d,'global',1,t),(d,p_client,1,t)
 on conflict(day,client_digest) do update set attempts=focussetu_ai_quota.attempts+1,last_at=excluded.last_at;
 return true;
end;
$$;
revoke all on function public.focussetu_snapshot(),public.focussetu_mutate(text,text,text,text,integer,integer,text,text),public.focussetu_reserve_ai(text) from public,anon,authenticated;
grant execute on function public.focussetu_snapshot(),public.focussetu_mutate(text,text,text,text,integer,integer,text,text),public.focussetu_reserve_ai(text) to service_role;
commit;
