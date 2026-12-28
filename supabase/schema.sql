-- ====================================================================
-- Supabase Schema: Electrical Forensics Platform (Multi-Tenant B2B SaaS)
-- ====================================================================

-- 1. Tenants (White-Label Organizations / Client Accounts)
create table if not exists tenants (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  branding jsonb default '{"logo":"","primaryColor":"#06b6d4","secondaryColor":"#0f172a"}',
  settings jsonb default '{}',
  created_at timestamptz default now()
);

-- 2. Users (Members with tenant-scoped role-based access control)
create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  email text unique not null,
  full_name text,
  role text default 'operator', -- operator, forensic_expert, admin, viewer
  created_at timestamptz default now()
);

-- 3. Investigations (Forensic Cases and Analysis Sessions)
create table if not exists investigations (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  user_id uuid references users(id) on delete set null,
  name text not null,
  station_name text,
  fault_type text,
  severity text default 'NORMAL',
  description text,
  status text default 'completed', -- draft, running, completed, failed
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

-- 4. COMTRADE Files (IEEE C37.111 Oscillogram Records)
create table if not exists comtrade_files (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  investigation_id uuid references investigations(id) on delete cascade not null,
  file_name text not null,
  file_type text not null, -- 'CFG' or 'DAT'
  file_size bigint,
  storage_path text,
  sampling_rate_hz double precision,
  frequency_hz double precision,
  uploaded_at timestamptz default now()
);

-- 5. Symmetrical & Harmonic Analysis Results
create table if not exists analysis_results (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  investigation_id uuid references investigations(id) on delete cascade not null,
  rms_va double precision,
  rms_vb double precision,
  rms_vc double precision,
  thd_va double precision,
  thd_vb double precision,
  thd_vc double precision,
  v0_magnitude double precision,
  v1_magnitude double precision,
  v2_magnitude double precision,
  voltage_unbalance_rate double precision,
  fault_classification text,
  confidence double precision,
  created_at timestamptz default now()
);

-- 6. SCADA Logs (Complementary Time-Series Telemetry)
create table if not exists scada_logs (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  investigation_id uuid references investigations(id) on delete cascade not null,
  timestamp timestamptz not null,
  signal_name text not null,
  value double precision,
  uploaded_at timestamptz default now()
);

-- 7. DGA Results (Dissolved Gas Analysis for Power Transformers)
create table if not exists dga_results (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  investigation_id uuid references investigations(id) on delete cascade not null,
  sample_date date,
  h2 double precision,
  ch4 double precision,
  c2h4 double precision,
  c2h2 double precision,
  c2h6 double precision,
  co double precision,
  co2 double precision,
  o2 double precision,
  total_combustible_gas double precision,
  uploaded_at timestamptz default now()
);

-- 8. Reports (Generated Forensic Technical Reports in PDF / JSON)
create table if not exists reports (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references tenants(id) on delete cascade not null,
  investigation_id uuid references investigations(id) on delete cascade not null,
  report_type text default 'pdf', -- pdf, json, csv
  storage_path text,
  generated_at timestamptz default now()
);

-- ====================================================================
-- Enable Row Level Security (RLS) & Multi-Tenant Isolation
-- ====================================================================
alter table tenants enable row level security;
alter table users enable row level security;
alter table investigations enable row level security;
alter table comtrade_files enable row level security;
alter table analysis_results enable row level security;
alter table scada_logs enable row level security;
alter table dga_results enable row level security;
alter table reports enable row level security;

-- Helper: tenant of the currently authenticated user
create or replace function current_tenant_id() returns uuid
language sql stable security definer set search_path = public as $$
  select tenant_id from users where id = auth.uid();
$$;

-- Policies: Users can only access data belonging to their own tenant
create policy "Tenants isolation policy" on tenants
  for select using (id = current_tenant_id());

create policy "Users tenant isolation" on users
  for select using (tenant_id = current_tenant_id());

create policy "Users update self" on users
  for update using (id = auth.uid())
  with check (
    id = auth.uid()
    and tenant_id = current_tenant_id()
    and role = (select u.role from users u where u.id = auth.uid())
  );

create or replace function prevent_user_tenant_role_escalation()
returns trigger
language plpgsql
security definer
set search_path = public as $$
begin
  if auth.uid() is not null and (
    NEW.tenant_id is distinct from OLD.tenant_id
    or NEW.role is distinct from OLD.role
  ) then
    raise exception 'Cannot modify tenant_id or role';
  end if;
  return NEW;
end;
$$;

create trigger prevent_user_tenant_role_escalation
  before update on users
  for each row
  execute function prevent_user_tenant_role_escalation();

create policy "Investigations tenant isolation" on investigations
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());

create policy "COMTRADE files tenant isolation" on comtrade_files
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());

create policy "Analysis results tenant isolation" on analysis_results
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());

create policy "SCADA logs tenant isolation" on scada_logs
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());

create policy "DGA results tenant isolation" on dga_results
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());

create policy "Reports tenant isolation" on reports
  for all using (tenant_id = current_tenant_id())
  with check (tenant_id = current_tenant_id());