
import { useEffect, useState } from "react"
import {
  AlertTriangle,
  Check,
  Clock3,
  FileText,
  RefreshCw,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react"

import {
  api,
  ApiError,
  type Approval,
  type ApprovalAuditEvent,
  type ApprovalStatus,
} from "./api"

type Props = {
  token: string
}

type ApprovalFilter = "all" | ApprovalStatus

const statusLabels: Record<ApprovalStatus, string> = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  cancelled: "Cancelled",
  expired: "Expired",
}

function formatDate(value: string) {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return "Invalid date"
  }

  return date.toLocaleString()
}

function maskHash(value: string) {
  if (value.length <= 28) {
    return value
  }

  return `${value.slice(0, 16)}…${value.slice(-12)}`
}

function getApprovalError(caught: unknown, fallback: string) {
  if (caught instanceof ApiError && caught.status === 401) {
    return "Your owner session is no longer valid. Sign in again."
  }

  return caught instanceof Error ? caught.message : fallback
}

function ApprovalCentre({ token }: Props) {
  const [approvals, setApprovals] = useState<Approval[]>([])
  const [totalRecords, setTotalRecords] = useState(0)
  const [selectedId, setSelectedId] = useState("")
  const [audit, setAudit] = useState<ApprovalAuditEvent[]>([])
  const [auditError, setAuditError] = useState("")
  const [auditLoading, setAuditLoading] = useState(false)
  const [reason, setReason] = useState("")
  const [filter, setFilter] = useState<ApprovalFilter>("all")
  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  const selected = approvals.find(
    (approval) => approval.request_id === selectedId,
  ) ?? null

  const visibleApprovals = filter === "all"
    ? approvals
    : approvals.filter((approval) => approval.status === filter)

  async function refreshApprovals(preferredId?: string) {
    setLoading(true)
    setError("")

    try {
      const result = await api.approvals(token)

      setApprovals(result.approvals)
      setTotalRecords(result.total)

      const matchingApprovals = filter === "all"
        ? result.approvals
        : result.approvals.filter((item) => item.status === filter)

      const nextSelection =
        matchingApprovals.find(
          (item) => item.request_id === preferredId,
        )
        ?? matchingApprovals.find(
          (item) => item.request_id === selectedId,
        )
        ?? matchingApprovals.find(
          (item) => item.status === "pending",
        )
        ?? matchingApprovals[0]

      setSelectedId(nextSelection?.request_id ?? "")
    } catch (caught) {
      setError(
        getApprovalError(
          caught,
          "Unable to retrieve approval requests.",
        ),
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    let active = true

    async function load() {
      try {
        const result = await api.approvals(token)

        if (!active) return

        setApprovals(result.approvals)
        setTotalRecords(result.total)

        const first =
          result.approvals.find((item) => item.status === "pending")
          ?? result.approvals[0]

        setSelectedId(first?.request_id ?? "")
      } catch (caught) {
        if (!active) return

        setError(
          getApprovalError(
            caught,
            "Unable to retrieve approval requests.",
          ),
        )
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    void load()

    return () => {
      active = false
    }
  }, [token])

  useEffect(() => {
    let active = true

    async function loadAudit() {
      if (!selectedId) {
        setAudit([])
        setAuditError("")
        setAuditLoading(false)
        return
      }

      setAuditLoading(true)
      setAuditError("")
      setAudit([])

      try {
        const events = await api.approvalAudit(token, selectedId)

        if (active) {
          setAudit(events)
        }
      } catch (caught) {
        if (active) {
          setAudit([])
          setAuditError(
            getApprovalError(
              caught,
              "Unable to retrieve audit history.",
            ),
          )
        }
      } finally {
        if (active) {
          setAuditLoading(false)
        }
      }
    }

    void loadAudit()

    return () => {
      active = false
    }
  }, [token, selectedId])

  async function submitDecision(
    decision: "approved" | "rejected",
  ) {
    if (!selected || selected.status !== "pending") return

    const actionLabel = decision === "approved" ? "approve" : "reject"

    const confirmed = window.confirm(
      `Confirm that you want to ${actionLabel} this exact approval request?`,
    )

    if (!confirmed) return

    setActionLoading(true)
    setError("")
    setNotice("")

    try {
      await api.decideApproval(
        token,
        selected.request_id,
        decision,
        selected.payload_hash,
        reason,
      )

      setNotice(
        `Approval request ${decision}. No action was executed.`,
      )

      setReason("")

      await refreshApprovals(selected.request_id)
    } catch (caught) {
      setError(
        getApprovalError(
          caught,
          "The decision could not be recorded.",
        ),
      )

      await refreshApprovals(selected.request_id)
    } finally {
      setActionLoading(false)
    }
  }

  async function cancelSelected() {
    if (!selected || selected.status !== "pending") return

    if (!window.confirm("Cancel this pending approval request?")) {
      return
    }

    setActionLoading(true)
    setError("")
    setNotice("")

    try {
      await api.cancelApproval(
        token,
        selected.request_id,
        reason,
      )

      setNotice(
        "Approval request cancelled. No action was executed.",
      )

      setReason("")

      await refreshApprovals(selected.request_id)
    } catch (caught) {
      setError(
        getApprovalError(
          caught,
          "The request could not be cancelled.",
        ),
      )

      await refreshApprovals(selected.request_id)
    } finally {
      setActionLoading(false)
    }
  }

  function handleFilterChange(nextFilter: ApprovalFilter) {
    setFilter(nextFilter)

    const matching = nextFilter === "all"
      ? approvals
      : approvals.filter((item) => item.status === nextFilter)

    if (!matching.some((item) => item.request_id === selectedId)) {
      setSelectedId(matching[0]?.request_id ?? "")
      setReason("")
    }

    setNotice("")
  }

  const pendingCount = approvals.filter(
    (item) => item.status === "pending",
  ).length

  return (
    <div className="approval-centre">
      <div className="page-heading">
        <div>
          <p className="section-kicker">
            OWNER DECISION WORKSPACE
          </p>

          <h1>Approval Centre</h1>

          <p className="page-description">
            Review the exact request, inspect its integrity hash,
            and record your decision.
          </p>
        </div>

        <button
          className="secondary-button"
          onClick={() => void refreshApprovals(selectedId)}
          disabled={loading || actionLoading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="approval-summary">
        <div>
          <span className="summary-label">
            Total records
          </span>

          <strong>{totalRecords}</strong>
        </div>

        <div>
          <span className="summary-label">
            Awaiting decision
          </span>

          <strong className="summary-pending">
            {pendingCount}
          </strong>
        </div>

        <div>
          <span className="summary-label">
            Execution authority
          </span>

          <strong className="summary-disabled">
            Disabled
          </strong>
        </div>
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={17} />
          {error}
        </div>
      )}

      {notice && (
        <div className="approval-notice" role="status">
          <Check size={17} />
          {notice}
        </div>
      )}

      <div className="approval-workspace">
        <section className="panel approval-queue">
          <div className="panel-heading">
            <div>
              <h2>Approval queue</h2>
              <p>Select a request to inspect its details.</p>
            </div>

            <Clock3 size={20} />
          </div>

          <div className="approval-filters">
            <label htmlFor="approval-filter">
              Filter records
            </label>

            <select
              id="approval-filter"
              value={filter}
              onChange={(event) =>
                handleFilterChange(
                  event.target.value as ApprovalFilter,
                )
              }
            >
              <option value="all">All statuses</option>
              <option value="pending">Pending</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
              <option value="cancelled">Cancelled</option>
              <option value="expired">Expired</option>
            </select>
          </div>

          {loading ? (
            <div className="approval-empty">
              Loading approval records…
            </div>
          ) : visibleApprovals.length === 0 ? (
            <div className="approval-empty">
              <FileText size={24} />

              <strong>
                No approval requests found
              </strong>

              <span>
                There are no records matching this filter.
              </span>
            </div>
          ) : (
            <div className="approval-list">
              {visibleApprovals.map((item) => (
                <button
                  key={item.request_id}
                  className={`approval-list-item ${
                    selectedId === item.request_id
                      ? "selected"
                      : ""
                  }`}
                  onClick={() => {
                    setSelectedId(item.request_id)
                    setReason("")
                    setNotice("")
                  }}
                >
                  <span
                    className={`approval-status ${item.status}`}
                  >
                    {statusLabels[item.status]}
                  </span>

                  <strong>{item.action_type}</strong>

                  <span>
                    {item.source} ·{" "}
                    {item.sensitivity.replace("_", " ")}
                  </span>

                  <small>
                    {formatDate(item.created_at)}
                  </small>
                </button>
              ))}
            </div>
          )}
        </section>

        <div className="approval-detail-column">
          <section className="panel approval-detail">
            <div className="panel-heading">
              <div>
                <h2>Request inspection</h2>
                <p>
                  Review all submitted data before deciding.
                </p>
              </div>

              <ShieldCheck size={20} />
            </div>

            {!selected ? (
              <div className="approval-empty">
                Select an approval request to inspect it.
              </div>
            ) : (
              <>
                <div className="approval-detail-title">
                  <div>
                    <span
                      className={`approval-status ${selected.status}`}
                    >
                      {statusLabels[selected.status]}
                    </span>

                    <h3>{selected.action_type}</h3>

                    <p>{selected.request_id}</p>
                  </div>

                  <span
                    className={`sensitivity-tag ${selected.sensitivity}`}
                  >
                    {selected.sensitivity.replace("_", " ")}
                  </span>
                </div>

                <div className="approval-meta-grid">
                  <div>
                    <span>Source</span>
                    <strong>{selected.source}</strong>
                  </div>

                  <div>
                    <span>Created</span>
                    <strong>
                      {formatDate(selected.created_at)}
                    </strong>
                  </div>

                  <div>
                    <span>Expires</span>
                    <strong>
                      {formatDate(selected.expires_at)}
                    </strong>
                  </div>

                  <div>
                    <span>Decision actor</span>
                    <strong>
                      {selected.decision_actor ?? "—"}
                    </strong>
                  </div>
                </div>

                <div className="payload-section">
                  <div className="payload-heading">
                    <h3>Exact approval payload</h3>
                    <span>Read-only</span>
                  </div>

                  <pre>
                    {JSON.stringify(selected.payload, null, 2)}
                  </pre>
                </div>

                <div className="hash-section">
                  <span>
                    SHA-256 payload integrity hash
                  </span>

                  <code title={selected.payload_hash}>
                    {maskHash(selected.payload_hash)}
                  </code>

                  <small>
                    The backend verifies this hash again
                    when recording your decision.
                  </small>
                </div>

                <div className="execution-warning">
                  <AlertTriangle size={17} />

                  <span>
                    Approval records a human decision only.
                    Execution is disabled by design.
                  </span>
                </div>

                {selected.status === "pending" && (
                  <div className="approval-decision">
                    <label htmlFor="decision-reason">
                      Decision reason <span>(optional)</span>
                    </label>

                    <textarea
                      id="decision-reason"
                      value={reason}
                      onChange={(event) =>
                        setReason(event.target.value)
                      }
                      placeholder="Record why you are approving, rejecting, or cancelling this request."
                      maxLength={1000}
                      rows={3}
                    />

                    <div className="decision-actions">
                      <button
                        className="primary-button"
                        onClick={() =>
                          void submitDecision("approved")
                        }
                        disabled={actionLoading}
                      >
                        <Check size={16} />
                        Approve
                      </button>

                      <button
                        className="danger-button"
                        onClick={() =>
                          void submitDecision("rejected")
                        }
                        disabled={actionLoading}
                      >
                        <XCircle size={16} />
                        Reject
                      </button>

                      <button
                        className="secondary-button"
                        onClick={() => void cancelSelected()}
                        disabled={actionLoading}
                      >
                        <X size={16} />
                        Cancel request
                      </button>
                    </div>
                  </div>
                )}

                {selected.status !== "pending" && (
                  <div className="decision-recorded">
                    <strong>Decision recorded</strong>

                    <span>
                      {selected.decision_reason
                        || "No decision reason supplied."}
                    </span>

                    {selected.decided_at && (
                      <small>
                        {formatDate(selected.decided_at)}
                      </small>
                    )}
                  </div>
                )}
              </>
            )}
          </section>

          <section className="panel audit-panel">
            <div className="panel-heading">
              <div>
                <h2>Immutable audit history</h2>
                <p>Events recorded by the backend.</p>
              </div>

              <FileText size={19} />
            </div>

            {auditLoading ? (
              <div className="audit-empty">
                Loading audit history…
              </div>
            ) : auditError ? (
              <div className="dashboard-error" role="alert">
                <AlertTriangle size={17} />
                {auditError}
              </div>
            ) : audit.length === 0 ? (
              <div className="audit-empty">
                No audit events available for this selection.
              </div>
            ) : (
              <div className="audit-list">
                {audit.map((event) => (
                  <div
                    className="audit-event"
                    key={event.event_id}
                  >
                    <span
                      className={`audit-marker ${event.event_type}`}
                    />

                    <div>
                      <strong>{event.event_type}</strong>

                      <span>
                        {event.actor} ·{" "}
                        {formatDate(event.occurred_at)}
                      </span>

                      {Object.keys(event.details).length > 0 && (
                        <code>
                          {JSON.stringify(event.details)}
                        </code>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}

export default ApprovalCentre
