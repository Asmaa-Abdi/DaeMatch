import { useEffect, useMemo, useState } from 'react';
import { Activity, BarChart3, BriefcaseBusiness, CheckCircle2, ShieldCheck, UsersRound, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { AppShell } from '../components/AppShell';
import { MetricCard } from '../components/MetricCard';
import type { AdminApplication, AdminJob, AdminOverview, AdminUser } from '../types';

type Section = 'overview' | 'users' | 'jobs' | 'applications';
type Period = '7' | '30' | '90' | 'all';

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value));
}

function TrendBars({ values }: { values: { date: string; count: number }[] }) {
  const max = Math.max(...values.map((item) => item.count), 1);
  return (
    <div className="admin-trend" aria-label="Activity trend chart">
      {values.map((item) => (
        <div className="admin-trend-bar" key={item.date} title={`${item.date}: ${item.count}`}>
          <span style={{ height: `${Math.max((item.count / max) * 100, item.count ? 8 : 2)}%` }} />
        </div>
      ))}
    </div>
  );
}

export function AdminDashboardPage() {
  const [section, setSection] = useState<Section>('overview');
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [jobs, setJobs] = useState<AdminJob[]>([]);
  const [applications, setApplications] = useState<AdminApplication[]>([]);
  const [search, setSearch] = useState('');
  const [period, setPeriod] = useState<Period>('30');
  const [roleFilter, setRoleFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadOverview = async (selectedPeriod = period) => {
    setError('');
    try {
      setOverview(await api.adminOverview(selectedPeriod));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the admin dashboard.');
    }
  };

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([
      api.adminOverview(period),
      api.adminUsers({ role: roleFilter, status: section === 'users' ? statusFilter : '' }),
      api.adminJobs(),
      api.adminApplications({ status: section === 'applications' ? statusFilter : '' }),
    ])
      .then(([nextOverview, nextUsers, nextJobs, nextApplications]) => {
        if (!active) return;
        setOverview(nextOverview);
        setUsers(nextUsers.results);
        setJobs(nextJobs.results);
        setApplications(nextApplications.results);
        setError('');
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : 'Could not load the admin dashboard.');
      })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [period, roleFilter, statusFilter]);

  const filteredUsers = useMemo(() => {
    const value = search.trim().toLowerCase();
    return value ? users.filter((user) => `${user.username} ${user.email} ${user.display_name}`.toLowerCase().includes(value)) : users;
  }, [search, users]);
  const filteredJobs = useMemo(() => {
    const value = search.trim().toLowerCase();
    return value ? jobs.filter((job) => `${job.title} ${job.employer_name}`.toLowerCase().includes(value)) : jobs;
  }, [search, jobs]);
  const filteredApplications = useMemo(() => {
    const value = search.trim().toLowerCase();
    return value ? applications.filter((application) => `${application.job_title} ${application.applicant_username} ${application.applicant_email}`.toLowerCase().includes(value)) : applications;
  }, [applications, search]);

  const reloadSection = async (value: string) => {
    try {
      if (section === 'users') setUsers((await api.adminUsers({ search: value, role: roleFilter, status: statusFilter })).results);
      if (section === 'jobs') setJobs((await api.adminJobs(value)).results);
      if (section === 'applications') setApplications((await api.adminApplications({ search: value, status: statusFilter })).results);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not filter the records.');
    }
  };

  const changeUserStatus = async (user: AdminUser, action: 'suspend' | 'reactivate') => {
    const verb = action === 'suspend' ? 'suspend' : 'reactivate';
    if (!window.confirm(`Are you sure you want to ${verb} ${user.display_name}?`)) return;
    try {
      await api.adminUserStatus(user.id, action);
      setUsers((current) => current.map((item) => item.id === user.id ? { ...item, is_active: action === 'reactivate' } : item));
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not ${verb} the account.`);
    }
  };

  const removeJob = async (job: AdminJob) => {
    if (!window.confirm(`Remove “${job.title}”? This permanently removes its applications.`)) return;
    try {
      await api.adminDeleteJob(job.id);
      setJobs((current) => current.filter((item) => item.id !== job.id));
      await loadOverview();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not remove the job.');
    }
  };

  const tabs: { id: Section; label: string; icon: typeof BarChart3 }[] = [
    { id: 'overview', label: 'Overview', icon: BarChart3 },
    { id: 'users', label: 'Users', icon: UsersRound },
    { id: 'jobs', label: 'Jobs', icon: BriefcaseBusiness },
    { id: 'applications', label: 'Applications', icon: Activity },
  ];

  return (
    <AppShell>
      <div className="page-heading admin-heading">
        <div><span className="page-eyebrow">Platform administration</span><h1>Admin dashboard</h1><p>Monitor DaeMatch activity using live database records.</p></div>
        <span className="admin-badge"><ShieldCheck size={15} /> Admin access</span>
      </div>
      <div className="admin-tabs" role="tablist" aria-label="Admin sections">
        {tabs.map(({ id, label, icon: Icon }) => <button key={id} className={`admin-tab${section === id ? ' is-active' : ''}`} type="button" onClick={() => { setSection(id); setSearch(''); setRoleFilter(''); setStatusFilter(''); }}><Icon size={15} />{label}</button>)}
      </div>
      {error && <div className="admin-error" role="alert"><XCircle size={16} />{error}</div>}
      {loading && <div className="inline-loading">Loading live platform data…</div>}
      {!loading && section === 'overview' && overview && (
        <>
          <div className="metrics-grid admin-metrics">
            <MetricCard label="Total users" value={overview.metrics.total_users} note={`${overview.metrics.developers} developers · ${overview.metrics.employers} employers`} icon={<UsersRound size={16} />} />
            <MetricCard label="Registrations this month" value={overview.metrics.registrations_this_month} note={`${overview.metrics.registrations_today} today`} icon={<Activity size={16} />} />
            <MetricCard label="Jobs posted" value={overview.metrics.total_jobs} note="Live database total" icon={<BriefcaseBusiness size={16} />} />
            <MetricCard label="Applications" value={overview.metrics.total_applications} note="All statuses" icon={<CheckCircle2 size={16} />} />
          </div>
          <div className="admin-grid-two">
            <section className="panel"><div className="panel-header"><div><h2>Registration growth</h2><p>{period === 'all' ? 'Platform registration activity' : `Daily registrations over the last ${period} days`}</p></div><select className="admin-search" value={period} onChange={(event) => setPeriod(event.target.value as Period)} aria-label="Trend period"><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="all">All time</option></select></div><TrendBars values={overview.trends.registrations} /></section>
            <section className="panel"><div className="panel-header"><div><h2>Jobs and applications</h2><p>{period === 'all' ? 'Platform activity' : `Daily activity over the last ${period} days`}</p></div></div><div className="admin-chart-pair"><div><span>Jobs</span><TrendBars values={overview.trends.jobs} /></div><div><span>Applications</span><TrendBars values={overview.trends.applications} /></div></div></section>
          </div>
          
          <div className="admin-grid-two">
            <section className="panel"><div className="panel-header"><div><h2>Recent admin activity</h2><p>Actions recorded through Django admin and this dashboard</p></div></div>{overview.recent_activity.length ? <div className="admin-activity-list">{overview.recent_activity.map((item: any)  => <div className="admin-activity" key={item.id}><span className="activity-dot" /><div><strong>{item.action}: {item.object_repr}</strong><span>{item.message} · {item.admin_username}</span></div><time>{formatDate(item.created_at)}</time></div>)}</div> : <p className="admin-muted">No admin activity has been recorded yet.</p>}</section>
            <section className="panel"><div className="panel-header"><div><h2>Website analytics</h2><p>Visitor metrics are kept separate from registered users.</p></div></div><div className="admin-analytics-note"><Activity size={20} /><div><strong>{overview.website_analytics.available ? 'Provider connected' : 'Provider not configured'}</strong><span>{overview.website_analytics.message}</span></div></div></section>
          </div>
        </>
      )}
      {!loading && section !== 'overview' && (
        <section className="panel admin-table-panel">
          <div className="panel-header"><div><h2>{section[0].toUpperCase() + section.slice(1)}</h2><p>Search and manage live records with backend authorization.</p></div><div className="admin-controls"><input className="admin-search" value={search} onChange={(event) => { const value = event.target.value; setSearch(value); void reloadSection(value); }} placeholder={`Search ${section}…`} aria-label={`Search ${section}`} />{section === 'users' && <><select className="admin-search" value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} aria-label="Filter users by role"><option value="">All roles</option><option value="developer">Developers</option><option value="employer">Employers</option></select><select className="admin-search" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter users by status"><option value="">All statuses</option><option value="active">Active</option><option value="suspended">Suspended</option></select></>}{section === 'applications' && <select className="admin-search" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter applications by status"><option value="">All statuses</option><option value="pending">Pending</option><option value="reviewed">Reviewed</option><option value="accepted">Accepted</option><option value="rejected">Rejected</option></select>}</div></div>
          {section === 'users' && <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Account</th><th>Role</th><th>Registered</th><th>Status</th><th>Action</th></tr></thead><tbody>{filteredUsers.map((user) => <tr key={user.id}><td><strong>{user.display_name}</strong><span>{user.email}</span></td><td>{user.role}</td><td>{formatDate(user.date_joined)}</td><td><span className={`status-pill ${user.is_active ? 'status-pill--active' : 'status-pill--suspended'}`}>{user.is_active ? 'Active' : 'Suspended'}</span></td><td>{user.is_admin ? <span className="admin-muted">Protected admin</span> : <button className="table-action" type="button" onClick={() => changeUserStatus(user, user.is_active ? 'suspend' : 'reactivate')}>{user.is_active ? 'Suspend' : 'Reactivate'}</button>}</td></tr>)}</tbody></table>{!filteredUsers.length && <p className="admin-muted">No users match this search.</p>}</div>}
          {section === 'jobs' && <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Job</th><th>Employer</th><th>Applications</th><th>Posted</th><th>Action</th></tr></thead><tbody>{filteredJobs.map((job) => <tr key={job.id}><td><strong>{job.title}</strong><span>{job.location_type}</span></td><td>{job.employer_name}</td><td>{job.application_count}</td><td>{formatDate(job.created_at)}</td><td><button className="table-action table-action--danger" type="button" onClick={() => removeJob(job)}>Remove</button></td></tr>)}</tbody></table>{!filteredJobs.length && <p className="admin-muted">No jobs match this search.</p>}</div>}
          {section === 'applications' && <div className="admin-table-wrap"><table className="admin-table"><thead><tr><th>Applicant</th><th>Job</th><th>Employer</th><th>Status</th><th>Applied</th></tr></thead><tbody>{filteredApplications.map((application) => <tr key={application.id}><td><strong>{application.applicant_username}</strong><span>{application.applicant_email}</span></td><td>{application.job_title}</td><td>{application.employer_name}</td><td><span className="status-pill">{application.status}</span></td><td>{formatDate(application.applied_at)}</td></tr>)}</tbody></table>{!filteredApplications.length && <p className="admin-muted">No applications match this search.</p>}</div>}
        </section>
      )}
      
    </AppShell>
  );
}
