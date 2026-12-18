
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react"
import {
  Activity,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  CircleAlert,
  Clock3,
  Fingerprint,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  MessageSquare,
  Network,
  RefreshCw,
  ShieldCheck,
  Users,
  Workflow,
} from "lucide-react"

import {
  api,
  setApiSessionGeneration,
  setUnauthorizedHandler,
  type ApprovalListResponse,
  type Contact,
  type HealthResponse,
} from "./api"

import "./App.css"
import ApprovalCentre from "./ApprovalCentre"
import ContactCentre from "./ContactCentre"
import PriorityCentre from "./PriorityCentre"
import ActivityAuditCentre from "./ActivityAuditCentre"
import ResponseStudio from "./ResponseStudio"

type DashboardData = {
  approvals: ApprovalListResponse
  contacts: Contact[]
}

type ActiveSection = "overview" | "approvals" | "contacts" | "priorities" | "response_studio" | "activity"

function App() {
  const [token, setToken] = useState("")
  const [authenticated, setAuthenticated] = useState(false)
  const [loginToken, setLoginToken] = useState("")
  const [loginError, setLoginError] = useState("")
  const [loginLoading, setLoginLoading] = useState(false)

  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [dashboard, setDashboard] = useState<DashboardData | null>(null)
  const [dashboardError, setDashboardError] = useState("")
  const [loading, setLoading] = useState(false)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [activeSection, setActiveSection] =
    useState<ActiveSection>("overview")

  const activeTokenRef = useRef("")
  const sessionGenerationRef = useRef(0)

  const invalidateSession = useCallback((message = "") => {
    sessionGenerationRef.current += 1
    setApiSessionGeneration(sessionGenerationRef.current)
    activeTokenRef.current = ""

    setAuthenticated(false)
    setToken("")
    setDashboard(null)
    setDashboardError("")
    setLoading(false)
    setLastUpdated(null)
    setLoginToken("")
    setLoginError(message)
    setActiveSection("overview")
  }, [])

  const loadDashboard = useCallback(async (ownerToken: string) => {
    const requestGeneration = sessionGenerationRef.current

    setLoading(true)
    setDashboardError("")

    try {
      const [approvals, contacts] = await Promise.all([
        api.approvals(ownerToken),
        api.contacts(ownerToken),
      ])

      if (
        sessionGenerationRef.current !== requestGeneration ||
        activeTokenRef.current !== ownerToken
      ) {
        return
      }

      setDashboard({ approvals, contacts })
      setLastUpdated(new Date())
    } catch (error) {
      if (
        sessionGenerationRef.current !== requestGeneration ||
        activeTokenRef.current !== ownerToken
      ) {
        return
      }

      setDashboardError(
        error instanceof Error
          ? error.message
          : "Unable to load dashboard data.",
      )
    } finally {
      if (sessionGenerationRef.current === requestGeneration) {
        setLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    let active = true

    api.health()
      .then((result) => {
        if (active) setHealth(result)
      })
      .catch(() => {
        if (active) setHealth(null)
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    return setUnauthorizedHandler((rejectedToken, requestGeneration) => {
      if (
        !rejectedToken ||
        requestGeneration !== sessionGenerationRef.current ||
        activeTokenRef.current !== rejectedToken
      ) {
        return
      }

      invalidateSession(
        "Your owner session is no longer valid. Please sign in again.",
      )
    })
  }, [invalidateSession])

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoginError("")
    setLoginLoading(true)

    const candidate = loginToken.trim()

    if (!candidate) {
      setLoginError("Enter your owner API token.")
      setLoginLoading(false)
      return
    }

    try {
      await api.verifyOwner(candidate)

      sessionGenerationRef.current += 1
      setApiSessionGeneration(sessionGenerationRef.current)
      activeTokenRef.current = candidate

      setToken(candidate)
      setAuthenticated(true)
      setLoginToken("")
      setDashboard(null)
      setDashboardError("")
      setLastUpdated(null)
      setActiveSection("overview")

      void loadDashboard(candidate)
    } catch (error) {
      setLoginError(
        error instanceof Error ? error.message : "Authentication failed.",
      )
    } finally {
      setLoginLoading(false)
    }
  }

  function handleLogout() {
    invalidateSession()
  }

  const pendingApprovals =
    dashboard?.approvals.approvals.filter(
      (item) => item.status === "pending",
    ).length ?? 0

  const sectionLabels: Record<ActiveSection, string> = {
    overview: "Overview",
    approvals: "Approval Centre",
    contacts: "Contact Centre",
    priorities: "Priority Centre",
    response_studio: "Response Studio",
    activity: "Activity & Audit Centre",
  }

  if (!authenticated) {
    return (
      <main className="login-screen">
        <div className="login-card">
          <div className="brand-mark">
            <Bot size={30} strokeWidth={1.7} />
          </div>

          <div className="brand-name">
            COLE<span> AI</span>
          </div>
          <p className="login-eyebrow">PERSONAL INTELLIGENCE SYSTEM</p>

          <div className="login-divider" />

          <div className="login-heading">
            <h1>Owner access</h1>
            <p>Authenticate to access your private control centre.</p>
          </div>

          <form onSubmit={handleLogin} className="login-form">
            <label htmlFor="owner-token">Owner API token</label>
            <div className="token-input-wrap">
              <LockKeyhole size={17} />
              <input
                id="owner-token"
                type="password"
                value={loginToken}
                onChange={(event) => setLoginToken(event.target.value)}
                placeholder="Enter your owner token"
                autoComplete="off"
                required
              />
            </div>

            {loginError && (
              <div className="form-error" role="alert">
                <CircleAlert size={16} />
                {loginError}
              </div>
            )}

            <button
              className="primary-button login-button"
              disabled={loginLoading}
            >
              {loginLoading ? "Verifying..." : "Authenticate"}
              <ArrowUpRight size={17} />
            </button>
          </form>

          <div className="login-security">
            <ShieldCheck size={16} />
            <span>Owner-controlled access · Session held in memory only</span>
          </div>

          <div className="login-footer">
            <span className={`status-dot ${health ? "online" : "offline"}`} />
            API {health ? "reachable" : "unavailable"}
          </div>
        </div>
      </main>
    )
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark small">
            <Bot size={23} />
          </div>
          <div>
            <div className="brand-name">
              COLE<span> AI</span>
            </div>
            <div className="brand-subtitle">CONTROL CENTRE</div>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>
        <nav className="sidebar-nav" aria-label="Main navigation">
          <button
            className={`nav-item ${activeSection === "overview" ? "active" : ""}`}
            onClick={() => setActiveSection("overview")}
          >
            <LayoutDashboard size={18} />
            Overview
          </button>

          <button
            className={`nav-item ${activeSection === "approvals" ? "active" : ""}`}
            onClick={() => setActiveSection("approvals")}
          >
            <ShieldCheck size={18} />
            Approval Centre
          </button>

          <button
            className={`nav-item ${activeSection === "contacts" ? "active" : ""}`}
            onClick={() => setActiveSection("contacts")}
          >
            <Users size={18} />
            Contact Centre
          </button>

          <button
            className={`nav-item ${activeSection === "priorities" ? "active" : ""}`}
            onClick={() => setActiveSection("priorities")}
          >
            <Activity size={18} />
            Priority Centre
          </button>
          <button
            className={`nav-item ${activeSection === "response_studio" ? "active" : ""}`}
            onClick={() => setActiveSection("response_studio")}
            type="button"
          >
            <MessageSquare size={18} />
            Response Studio
          </button>
          <button
            className={`nav-item ${activeSection === "activity" ? "active" : ""}`}
            onClick={() => setActiveSection("activity")}
            type="button"
          >
            <Workflow size={18} />
            Activity &amp; Audit
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="security-note">
            <Fingerprint size={19} />
            <div>
              <strong>Owner authority</strong>
              <span>Policies enforced by backend</span>
            </div>
          </div>
          <button className="logout-button" onClick={handleLogout}>
            <LogOut size={17} />
            Sign out
          </button>
          <div className="sidebar-version">COLE AI · VERSION 0.1.0</div>
        </div>
      </aside>

      <main className="main-content" id="overview">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> {sectionLabels[activeSection]}
          </div>
          <div className="topbar-right">
            <div className="owner-indicator">
              <span className="status-dot online" />
              Owner authenticated
            </div>
            <div className="avatar">C</div>
          </div>
        </header>

        <section className="page-content">
          {activeSection === "overview" ? (
            <>
              <div className="page-heading">
                <div>
                  <p className="section-kicker">
                    PERSONAL INTELLIGENCE SYSTEM
                  </p>
                  <h1>Command overview</h1>
                  <p className="page-description">
                    Your intelligence and operational control, in one place.
                  </p>
                </div>
                <button
                  className="secondary-button"
                  onClick={() => void loadDashboard(token)}
                  disabled={loading}
                >
                  <RefreshCw
                    size={16}
                    className={loading ? "spin" : ""}
                  />
                  Refresh
                </button>
              </div>

              <section className="system-banner">
                <div className="system-banner-icon">
                  <Activity size={21} />
                </div>
                <div className="system-banner-copy">
                  <strong>System connectivity</strong>
                  <span>
                    {health
                      ? `${health.service} API · Version ${health.version}`
                      : "Backend health could not be verified"}
                  </span>
                </div>
                <div className="system-banner-status">
                  <span
                    className={`status-dot ${health ? "online" : "offline"}`}
                  />
                  {health ? "Operational" : "Unavailable"}
                </div>
              </section>

              <div className="section-title-row">
                <div>
                  <h2>Operational snapshot</h2>
                  <p>Live figures retrieved from your backend.</p>
                </div>
                {lastUpdated && (
                  <span className="updated-label">
                    Updated {lastUpdated.toLocaleTimeString()}
                  </span>
                )}
              </div>

              {dashboardError && (
                <div className="dashboard-error" role="alert">
                  <CircleAlert size={17} />
                  {dashboardError}
                </div>
              )}

              <section className="metric-grid">
                <MetricCard
                  icon={<Clock3 size={19} />}
                  label="Pending approvals"
                  value={dashboard ? String(pendingApprovals) : "—"}
                  detail={
                    dashboard ? "Awaiting owner decision" : "Awaiting data"
                  }
                  accent="gold"
                />
                <MetricCard
                  icon={<ShieldCheck size={19} />}
                  label="Total approval records"
                  value={
                    dashboard ? String(dashboard.approvals.total) : "—"
                  }
                  detail="All recorded approval states"
                />
                <MetricCard
                  icon={<Users size={19} />}
                  label="Registered contacts"
                  value={
                    dashboard ? String(dashboard.contacts.length) : "—"
                  }
                  detail="Owner-managed contacts"
                />
                <MetricCard
                  icon={<Network size={19} />}
                  label="API connectivity"
                  value={health ? "Online" : "Offline"}
                  detail={
                    health
                      ? "Health endpoint responding"
                      : "Connection unavailable"
                  }
                  accent={health ? "green" : "red"}
                />
              </section>

              <div className="content-grid">
                <section className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Approval intelligence</h2>
                      <p>Owner decisions remain the authority.</p>
                    </div>
                    <ShieldCheck size={20} />
                  </div>
                  <div className="panel-empty">
                    <div className="empty-icon">
                      <CheckCircle2 size={22} />
                    </div>
                    <strong>
                      {dashboard
                        ? pendingApprovals === 0
                          ? "No pending approvals"
                          : `${pendingApprovals} decision${pendingApprovals === 1 ? "" : "s"} awaiting review`
                        : "Loading approval records"}
                    </strong>
                    <span>
                      Approval management and payload review are available
                      in the Approval Centre.
                    </span>
                  </div>
                </section>

                <section className="panel">
                  <div className="panel-heading">
                    <div>
                      <h2>Intelligence status</h2>
                      <p>Core system capabilities.</p>
                    </div>
                    <Bot size={20} />
                  </div>
                  <div className="capability-list">
                    <Capability
                      name="Relationship intelligence"
                      status="Available"
                    />
                    <Capability
                      name="Priority assessment"
                      status="Available"
                    />
                    <Capability
                      name="Personality planning"
                      status="Available"
                    />
                    <Capability
                      name="Human approval engine"
                      status="Available"
                    />
                    <Capability
                      name="Automated execution"
                      status="Disabled by design"
                    />
                  </div>
                </section>
              </div>

              <div className="principle-strip">
                <div><span>01</span> Intelligence</div>
                <ArrowUpRight size={15} />
                <div><span>02</span> Decisions</div>
                <ArrowUpRight size={15} />
                <div><span>03</span> Execution</div>
                <ArrowUpRight size={15} />
                <div><span>04</span> Evidence</div>
                <ArrowUpRight size={15} />
                <div><span>05</span> Improvement</div>
              </div>

              <footer className="page-footer">
                <span>COLE AI · BUILT FOR OWNER CONTROL</span>
                <span>Intelligence does not override authority.</span>
              </footer>
            </>
          ) : activeSection === "approvals" ? (
            <ApprovalCentre token={token} />
          ) : activeSection === "contacts" ? (
            <ContactCentre
              token={token}
              onContactsChanged={() => void loadDashboard(token)}
            />
          ) : activeSection === "priorities" ? (
            <PriorityCentre token={token} />
          ) : activeSection === "response_studio" ? (
            <ResponseStudio token={token} />
          ) : (
            <ActivityAuditCentre token={token} />
          )}
        </section>
      </main>
    </div>
  )
}

function MetricCard({
  icon,
  label,
  value,
  detail,
  accent = "",
}: {
  icon: ReactNode
  label: string
  value: string
  detail: string
  accent?: string
}) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${accent}`}>{icon}</div>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      <div className="metric-detail">{detail}</div>
    </article>
  )
}

function Capability({
  name,
  status,
}: {
  name: string
  status: string
}) {
  return (
    <div className="capability-row">
      <span>{name}</span>
      <span className="capability-status">{status}</span>
    </div>
  )
}

export default App
