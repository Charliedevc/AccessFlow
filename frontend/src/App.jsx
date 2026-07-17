import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api.js'

const navItems = [
  ['overview', 'Overview'],
  ['people', 'People'],
  ['requests', 'Access requests'],
  ['reviews', 'Access reviews'],
  ['audit', 'Audit trail'],
]

const formatDate = (value) => value ? new Intl.DateTimeFormat('en-US', {
  month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit'
}).format(new Date(value)) : '—'

function Badge({ children, tone = 'neutral' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>
}

function StatCard({ label, value, detail, tone = 'blue' }) {
  return (
    <article className={`stat-card stat-${tone}`}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value ?? '—'}</div>
      <div className="stat-detail">{detail}</div>
    </article>
  )
}

function EmptyState({ children }) {
  return <div className="empty-state">{children}</div>
}

function App() {
  const [view, setView] = useState('overview')
  const [summary, setSummary] = useState(null)
  const [employees, setEmployees] = useState([])
  const [requests, setRequests] = useState([])
  const [assignments, setAssignments] = useState([])
  const [reviews, setReviews] = useState([])
  const [conflicts, setConflicts] = useState([])
  const [auditEvents, setAuditEvents] = useState([])
  const [chainValid, setChainValid] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const loadData = useCallback(async () => {
    try {
      setLoading(true)
      setError('')
      const [summaryData, employeeData, requestData, assignmentData, reviewData, conflictData, auditData, verifyData] = await Promise.all([
        api('/dashboard/summary'),
        api('/employees'),
        api('/access/requests'),
        api('/access/assignments'),
        api('/reviews'),
        api('/governance/conflicts'),
        api('/audit/events?limit=80'),
        api('/audit/verify'),
      ])
      setSummary(summaryData)
      setEmployees(employeeData)
      setRequests(requestData)
      setAssignments(assignmentData)
      setReviews(reviewData)
      setConflicts(conflictData)
      setAuditEvents(auditData)
      setChainValid(verifyData.valid)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadData() }, [loadData])

  const notify = (message) => {
    setToast(message)
    window.setTimeout(() => setToast(''), 2600)
  }

  const decideRequest = async (requestId, approved) => {
    try {
      await api(`/access/requests/${requestId}/decision`, {
        method: 'POST',
        body: JSON.stringify({
          approved,
          comment: approved ? 'Approved through the AccessFlow administrator dashboard.' : 'Denied after access-governance review.',
        }),
      })
      notify(approved ? 'Request approved and provisioned' : 'Request denied')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const activeEmployees = useMemo(() => employees.filter((employee) => employee.status === 'active'), [employees])
  const pendingRequests = useMemo(() => requests.filter((request) => request.status === 'pending'), [requests])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">AF</div>
          <div>
            <div className="brand-name">AccessFlow</div>
            <div className="brand-subtitle">Identity governance</div>
          </div>
        </div>

        <nav>
          {navItems.map(([key, label]) => (
            <button key={key} className={view === key ? 'nav-item active' : 'nav-item'} onClick={() => setView(key)}>
              <span className="nav-dot" />{label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className="environment"><span /> Demo environment</div>
          <div className="signed-in">iam.admin@accessflow.dev</div>
          <div className="role-label">Administrator</div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <div className="eyebrow">Enterprise access operations</div>
            <h1>{navItems.find(([key]) => key === view)?.[1]}</h1>
          </div>
          <div className="topbar-actions">
            <a className="secondary-button" href="http://localhost:8000/docs" target="_blank" rel="noreferrer">API docs</a>
            <button className="primary-button" onClick={loadData}>Refresh data</button>
          </div>
        </header>

        {error && <div className="error-banner"><strong>Action needed:</strong> {error}<button onClick={() => setError('')}>×</button></div>}
        {toast && <div className="toast">{toast}</div>}
        {loading ? <div className="loading-panel">Loading governed access data…</div> : (
          <>
            {view === 'overview' && <Overview summary={summary} requests={pendingRequests} conflicts={conflicts} assignments={assignments} />}
            {view === 'people' && <People employees={employees} assignments={assignments} />}
            {view === 'requests' && <Requests requests={requests} onDecision={decideRequest} />}
            {view === 'reviews' && <Reviews reviews={reviews} />}
            {view === 'audit' && <Audit events={auditEvents} chainValid={chainValid} />}
          </>
        )}
      </main>
    </div>
  )
}

function Overview({ summary, requests, conflicts, assignments }) {
  const expiring = assignments.filter((assignment) => assignment.expires_at)
  return (
    <div className="page-stack">
      <section className="stats-grid">
        <StatCard label="Active workforce" value={summary?.active_employees} detail="Identities in active lifecycle state" tone="blue" />
        <StatCard label="Pending approvals" value={summary?.pending_requests} detail="Awaiting manager decision" tone="amber" />
        <StatCard label="Privileged access" value={summary?.privileged_assignments} detail="Active elevated assignments" tone="purple" />
        <StatCard label="SoD conflicts" value={summary?.sod_conflicts} detail="Conflicting role combinations" tone="red" />
        <StatCard label="Expiring soon" value={summary?.expiring_within_30_days} detail="Within the next 30 days" tone="teal" />
        <StatCard label="Open reviews" value={summary?.open_reviews} detail="Quarterly certifications in progress" tone="gray" />
      </section>

      <section className="two-column">
        <article className="panel">
          <div className="panel-header"><div><div className="panel-kicker">Approval queue</div><h2>Manager decisions</h2></div><Badge tone="warning">{requests.length} pending</Badge></div>
          {requests.length === 0 ? <EmptyState>No requests are waiting for approval.</EmptyState> : requests.slice(0, 5).map((request) => (
            <div className="list-row" key={request.id}>
              <div className="avatar">{request.employee.full_name.split(' ').map((part) => part[0]).join('').slice(0, 2)}</div>
              <div className="row-main"><strong>{request.employee.full_name}</strong><span>{request.role.name}</span></div>
              <div className="row-meta">{request.temporary ? 'Temporary' : 'Permanent'}<small>{request.service_now_ticket}</small></div>
            </div>
          ))}
        </article>

        <article className="panel">
          <div className="panel-header"><div><div className="panel-kicker">Control monitoring</div><h2>Segregation of duties</h2></div><Badge tone={conflicts.length ? 'danger' : 'success'}>{conflicts.length} findings</Badge></div>
          {conflicts.length === 0 ? <EmptyState>No conflicting role combinations detected.</EmptyState> : conflicts.map((conflict, index) => (
            <div className="risk-card" key={`${conflict.employee_id}-${index}`}>
              <div className="risk-icon">!</div>
              <div><strong>{conflict.employee_name}</strong><p>{conflict.role_a} + {conflict.role_b}</p><small>{conflict.reason}</small></div>
              <Badge tone="danger">{conflict.severity}</Badge>
            </div>
          ))}
        </article>
      </section>

      <section className="panel">
        <div className="panel-header"><div><div className="panel-kicker">Time-bound control</div><h2>Temporary access expirations</h2></div></div>
        <div className="table-wrap">
          <table><thead><tr><th>Employee</th><th>Role</th><th>Granted by</th><th>Expires</th><th>Status</th></tr></thead>
            <tbody>{expiring.map((assignment) => (
              <tr key={assignment.id}><td><strong>{assignment.employee.full_name}</strong><span>{assignment.employee.department}</span></td><td>{assignment.role.name}</td><td>{assignment.granted_by}</td><td>{formatDate(assignment.expires_at)}</td><td><Badge tone="warning">Time-bound</Badge></td></tr>
            ))}</tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

function People({ employees, assignments }) {
  const assignmentCount = (employeeId) => assignments.filter((item) => item.employee_id === employeeId).length
  return (
    <section className="panel">
      <div className="panel-header"><div><div className="panel-kicker">Identity inventory</div><h2>Workforce directory</h2></div><Badge tone="info">{employees.length} identities</Badge></div>
      <div className="table-wrap"><table><thead><tr><th>Employee</th><th>Department</th><th>Job title</th><th>Access</th><th>Lifecycle state</th></tr></thead>
        <tbody>{employees.map((employee) => (
          <tr key={employee.id}><td><strong>{employee.full_name}</strong><span>{employee.email}</span></td><td>{employee.department}</td><td>{employee.job_title}</td><td>{assignmentCount(employee.id)} active roles</td><td><Badge tone={employee.status === 'active' ? 'success' : employee.status === 'pending' ? 'warning' : 'neutral'}>{employee.status}</Badge></td></tr>
        ))}</tbody>
      </table></div>
    </section>
  )
}

function Requests({ requests, onDecision }) {
  return (
    <section className="panel">
      <div className="panel-header"><div><div className="panel-kicker">Controlled change workflow</div><h2>Access request register</h2></div><Badge tone="info">{requests.length} total</Badge></div>
      <div className="table-wrap"><table><thead><tr><th>Request</th><th>Employee</th><th>Role</th><th>Justification</th><th>Status</th><th>Decision</th></tr></thead>
        <tbody>{requests.map((request) => (
          <tr key={request.id}>
            <td><strong>#{request.id}</strong><span>{request.service_now_ticket}</span></td>
            <td><strong>{request.employee.full_name}</strong><span>{request.employee.department}</span></td>
            <td>{request.role.name}<span>{request.temporary ? `Expires ${formatDate(request.requested_expiration)}` : 'Permanent'}</span></td>
            <td className="justification">{request.business_justification}</td>
            <td><Badge tone={request.status === 'pending' ? 'warning' : request.status === 'fulfilled' ? 'success' : request.status === 'denied' ? 'danger' : 'neutral'}>{request.status}</Badge></td>
            <td>{request.status === 'pending' ? <div className="decision-buttons"><button className="approve" onClick={() => onDecision(request.id, true)}>Approve</button><button className="deny" onClick={() => onDecision(request.id, false)}>Deny</button></div> : <span className="muted">Completed</span>}</td>
          </tr>
        ))}</tbody>
      </table></div>
    </section>
  )
}

function Reviews({ reviews }) {
  return (
    <div className="card-grid">
      {reviews.length === 0 ? <section className="panel"><EmptyState>No quarterly review has been launched yet. Create one through the API to snapshot all active assignments.</EmptyState></section> : reviews.map((review) => {
        const pending = review.items.filter((item) => item.decision === 'pending').length
        const progress = review.items.length ? Math.round(((review.items.length - pending) / review.items.length) * 100) : 100
        return <article className="review-card" key={review.id}>
          <div className="panel-kicker">{review.quarter}</div><h2>{review.name}</h2><p>Owner: {review.owner}</p>
          <div className="progress-track"><div style={{ width: `${progress}%` }} /></div>
          <div className="review-stats"><span><strong>{progress}%</strong> complete</span><span><strong>{pending}</strong> pending</span><span>Due {formatDate(review.due_at)}</span></div>
          <Badge tone={review.status === 'completed' ? 'success' : 'warning'}>{review.status}</Badge>
        </article>
      })}
    </div>
  )
}

function Audit({ events, chainValid }) {
  return (
    <section className="panel">
      <div className="panel-header"><div><div className="panel-kicker">Tamper-evident history</div><h2>Immutable-style audit chain</h2></div><Badge tone={chainValid ? 'success' : 'danger'}>{chainValid ? 'Chain verified' : 'Integrity failure'}</Badge></div>
      <div className="audit-list">{events.map((event) => (
        <div className="audit-row" key={event.id}>
          <div className="audit-timeline"><span /></div>
          <div className="audit-content"><div><strong>{event.action}</strong><Badge>{event.entity_type}</Badge></div><p>{event.actor} changed {event.entity_type} {event.entity_id}</p><small>{formatDate(event.occurred_at)} · hash {event.event_hash.slice(0, 14)}…</small></div>
        </div>
      ))}</div>
    </section>
  )
}

export default App
