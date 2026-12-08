-- HireFlow AI — Supabase PostgreSQL Schema & Row Level Security (RLS)
-- Run this script in the Supabase SQL Editor for your project.

create extension if not exists "pgcrypto";

-- 1. User Profiles (1-to-1 with auth.users)
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default '',
  email text not null default '',
  company text not null default '',
  role_title text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

drop policy if exists "Users can view their own profile" on public.profiles;
create policy "Users can view their own profile"
  on public.profiles for select
  using (auth.uid() = id);

drop policy if exists "Users can insert their own profile" on public.profiles;
create policy "Users can insert their own profile"
  on public.profiles for insert
  with check (auth.uid() = id);

drop policy if exists "Users can update their own profile" on public.profiles;
create policy "Users can update their own profile"
  on public.profiles for update
  using (auth.uid() = id)
  with check (auth.uid() = id);

-- Automatically create a profile row when a new user signs up
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer set search_path = public
as $$
begin
  insert into public.profiles (id, full_name, email)
  values (
    new.id,
    coalesce(new.raw_user_meta_data->>'full_name', new.raw_user_meta_data->>'name', ''),
    coalesce(new.email, '')
  )
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- 2. Job Descriptions & JD Analysis Results
create table if not exists public.job_analyses (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  job_title text not null default '',
  raw_jd text not null,
  analysis_json jsonb not null,
  created_at timestamptz not null default now()
);

create index if not exists idx_job_analyses_user_created
  on public.job_analyses (user_id, created_at desc);

alter table public.job_analyses enable row level security;

drop policy if exists "Users can view their own job analyses" on public.job_analyses;
create policy "Users can view their own job analyses"
  on public.job_analyses for select
  using (auth.uid() = user_id);

drop policy if exists "Users can insert their own job analyses" on public.job_analyses;
create policy "Users can insert their own job analyses"
  on public.job_analyses for insert
  with check (auth.uid() = user_id);

drop policy if exists "Users can delete their own job analyses" on public.job_analyses;
create policy "Users can delete their own job analyses"
  on public.job_analyses for delete
  using (auth.uid() = user_id);

-- 3. Unified AI Analysis History (all 6 agents + LangGraph pipeline)
create table if not exists public.analysis_history (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  agent_type text not null,
  title text not null default '',
  input_summary text not null default '',
  result_json jsonb not null,
  created_at timestamptz not null default now()
);

create index if not exists idx_analysis_history_user_created
  on public.analysis_history (user_id, created_at desc);

alter table public.analysis_history enable row level security;

drop policy if exists "Users can view their own analysis history" on public.analysis_history;
create policy "Users can view their own analysis history"
  on public.analysis_history for select
  using (auth.uid() = user_id);

drop policy if exists "Users can insert their own analysis history" on public.analysis_history;
create policy "Users can insert their own analysis history"
  on public.analysis_history for insert
  with check (auth.uid() = user_id);

drop policy if exists "Users can delete their own analysis history" on public.analysis_history;
create policy "Users can delete their own analysis history"
  on public.analysis_history for delete
  using (auth.uid() = user_id);
