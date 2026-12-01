-- 苦作舟业务库草案（Supabase / PostgreSQL）
-- 与 PLAN.md §5 Progress、§6 舟师查询进度对齐

-- 用户阅读进度
create table if not exists user_progress (
  user_id     text not null,
  item_id     text not null,
  status      text not null default 'started'
              check (status in ('started', 'completed')),
  read_at     timestamptz,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  primary key (user_id, item_id)
);

-- 已有表补公共元数据。不新增 progress_percent。
alter table user_progress
  add column if not exists created_at timestamptz not null default now();

create index if not exists idx_user_progress_user on user_progress (user_id);

comment on table user_progress is '用户读了哪篇 library item；正文在 Git library/，不在此库';

-- 用户设置（v1 持久化）
create table if not exists user_settings (
  user_id         text primary key,
  words_per_day   int not null default 10 check (words_per_day between 1 and 10),
  review_tone     text not null default 'gentle'
                  check (review_tone in ('gentle', 'snarky')),
  ui_mode         text not null default 'casual'
                  check (ui_mode in ('work', 'casual')),
  notify_time     time,
  updated_at      timestamptz not null default now()
);

comment on column user_settings.words_per_day is '与复习评语 0～10 条设计一致，默认 10';

-- user_settings 仍是草稿，不是讲解偏好。
-- 讲解偏好、测验、知识点和卡点在业务库 MySQL，由 FastAPI 读写。
