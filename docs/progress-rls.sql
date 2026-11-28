-- 在 Supabase SQL Editor 中执行（在 progress-schema.sql 之后）
-- 让登录用户只能读写自己的 user_progress（service role 仍可管理全表）

alter table user_progress enable row level security;

create policy "user_progress_select_own"
  on user_progress for select
  using (user_id = auth.uid()::text);

create policy "user_progress_insert_own"
  on user_progress for insert
  with check (user_id = auth.uid()::text);

create policy "user_progress_update_own"
  on user_progress for update
  using (user_id = auth.uid()::text)
  with check (user_id = auth.uid()::text);

alter table user_settings enable row level security;

create policy "user_settings_select_own"
  on user_settings for select
  using (user_id = auth.uid()::text);

create policy "user_settings_all_own"
  on user_settings for all
  using (user_id = auth.uid()::text)
  with check (user_id = auth.uid()::text);
