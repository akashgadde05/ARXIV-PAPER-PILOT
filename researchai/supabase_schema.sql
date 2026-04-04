-- Run this in your Supabase SQL editor

create table if not exists history (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,
  type        text not null,   -- search | gap | problem | draft | citation | tutor
  topic       text not null,
  summary     text not null,
  created_at  timestamptz default now()
);

-- Row Level Security
alter table history enable row level security;

create policy "Users see own history"
  on history for select
  using (auth.uid() = user_id);

create policy "Users insert own history"
  on history for insert
  with check (auth.uid() = user_id);

-- Index for fast user queries
create index history_user_id_idx on history(user_id, created_at desc);
