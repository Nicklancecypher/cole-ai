import { useEffect, useState } from "react"
import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock3,
  MessageCircle,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react"

import {
  api,
  ApiError,
  type ActivityEvent,
  type ActivityListResponse,
  type ActivitySource,
} from "./api"

interface ActivityAuditCentreProps {
  token: string
}

const PAGE_SIZE = 20

const EVENT_TYPES = [
  { value: "all", label: "All event types" },
  { value: "created", label: "Approval created" },
  { value: "approved", label: "Approval approved" },
  { value: "rejected", label: "Approval rejected" },
  { value: "cancelled", label: "Approval cancelled" },
  { value: "expired", label: "Approval expired" },
  { value: "message_accepted", label: "Message accepted" },
  { value: "message_review_required", label: "Message review required" },
  { value: "message_engagement_blocked", label: "Engagement blocked" },
]

function formatDate(value: string): string {
  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return value
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date)
}

function eventIcon(event: ActivityEvent) {
  if (event.source === "approvals") {
    if (event.event_type === "approved") {
      return <CheckCircle2 size={17} />
    }

    if (
      event.event_type === "rejected" ||
      event.event_type === "cancelled" ||
      event.event_type === "expired"
    ) {
      return <XCircle size={17} />
    }

    return <ShieldCheck size={17} />
  }

  return <MessageCircle size={17} />
}

function eventTone(event: ActivityEvent): string {
  if (event.event_type === "approved" || event.event_type === "message_accepted") {
    return "success"
  }

  if (
    event.event_type === "rejected" ||
    event.event_type === "cancelled" ||
    event.event_type === "expired" ||
    event.event_type === "message_engagement_blocked"
  ) {
    return "warning"
  }

  return "neutral"
}

function ActivityEventRow({ event }: { event: ActivityEvent }) {
  return (
    <article className="activity-event">
      <div className={`activity-event-icon ${eventTone(event)}`}>
        {eventIcon(event)}
      </div>

      <div className="activity-event-content">
        <div className="activity-event-heading">
          <div>
            <h3>{event.summary}</h3>
            <div className="activity-event-meta">
              <span className={`activity-source ${event.source}`}>
                {event.source === "approvals" ? "Approval lifecycle" : "WhatsApp processing"}
              </span>
              <span>{event.actor}</span>
            </div>
          </div>

          {event.status && (
            <span className={`activity-status ${event.status}`}>
              {event.status.replaceAll("_", " ")}
            </span>
          )}
        </div>

        <div className="activity-event-times">
          <span>
            <Clock3 size={12} />
            Recorded {formatDate(event.recorded_at)}
          </span>
          <span>
            Occurred {formatDate(event.occurred_at)}
          </span>
        </div>

        {event.reference_id && (
          <div className="activity-reference">
            Approval reference <code>{event.reference_id}</code>
          </div>
        )}
      </div>
    </article>
  )
}

export default function ActivityAuditCentre({
  token,
}: ActivityAuditCentreProps) {
  const [source, setSource] = useState<ActivitySource>("all")
  const [eventType, setEventType] = useState("all")
  const [offset, setOffset] = useState(0)
  const [refreshKey, setRefreshKey] = useState(0)
  const [response, setResponse] = useState<ActivityListResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let active = true

    const load = async () => {
      try {
        const result = await api.activity(token, {
          source,
          event_type: eventType === "all" ? undefined : eventType,
          limit: PAGE_SIZE,
          offset,
        })

        if (active) {
          setResponse(result)
          setError("")
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof ApiError
              ? err.message
              : "The activity feed could not be loaded.",
          )
          setResponse(null)
        }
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
  }, [token, source, eventType, offset, refreshKey])

  const total = response?.total ?? 0
  const currentPage = Math.floor(offset / PAGE_SIZE) + 1
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const hasPrevious = offset > 0
  const hasNext = offset + PAGE_SIZE < total

  function changeSource(value: ActivitySource) {
    setLoading(true)
    setOffset(0)
    setSource(value)
  }

  function changeEventType(value: string) {
    setLoading(true)
    setOffset(0)
    setEventType(value)
  }

  function refresh() {
    setLoading(true)
    setRefreshKey((value) => value + 1)
  }

  function previousPage() {
    setLoading(true)
    setOffset((value) => Math.max(0, value - PAGE_SIZE))
  }

  function nextPage() {
    setLoading(true)
    setOffset((value) => value + PAGE_SIZE)
  }

  return (
    <div className="activity-centre">
      <div className="page-heading">
        <div>
          <p className="section-kicker">SYSTEM RECORDS</p>
          <h1>Activity &amp; Audit Centre</h1>
          <p className="page-description">
            A chronological, read-only record of recorded system events.
          </p>
        </div>

        <button
          className="secondary-button"
          onClick={refresh}
          disabled={loading}
          type="button"
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} />
          Refresh feed
        </button>
      </div>

      <section className="activity-summary-grid">
        <div className="activity-summary-card">
          <span className="activity-summary-label">Recorded events</span>
          <strong>{loading && !response ? "—" : total}</strong>
          <span className="activity-summary-detail">Matching current filters</span>
        </div>

        <div className="activity-summary-card">
          <span className="activity-summary-label">Event sources</span>
          <strong>{source === "all" ? "02" : "01"}</strong>
          <span className="activity-summary-detail">
            {source === "all"
              ? "Approvals and WhatsApp"
              : source === "approvals"
                ? "Approval lifecycle"
                : "WhatsApp processing"}
          </span>
        </div>

        <div className="activity-summary-card">
          <span className="activity-summary-label">Access mode</span>
          <strong>Read only</strong>
          <span className="activity-summary-detail">No execution or mutation controls</span>
        </div>
      </section>

      <section className="activity-panel">
        <div className="activity-toolbar">
          <div>
            <h2>Event timeline</h2>
            <p>Events are ordered by when they were recorded.</p>
          </div>

          <div className="activity-filters">
            <label>
              <span>Source</span>
              <select
                value={source}
                onChange={(event) => changeSource(event.target.value as ActivitySource)}
              >
                <option value="all">All sources</option>
                <option value="approvals">Approvals</option>
                <option value="whatsapp">WhatsApp</option>
              </select>
            </label>

            <label>
              <span>Event type</span>
              <select
                value={eventType}
                onChange={(event) => changeEventType(event.target.value)}
              >
                {EVENT_TYPES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>

        {error && (
          <div className="activity-error" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>
            <button type="button" onClick={refresh}>Retry</button>
          </div>
        )}

        {loading ? (
          <div className="activity-empty">
            <RefreshCw size={21} className="spin" />
            <strong>Loading activity</strong>
            <span>Retrieving recorded events.</span>
          </div>
        ) : error ? null : response && response.events.length > 0 ? (
          <>
            <div className="activity-event-list">
              {response.events.map((event) => (
                <ActivityEventRow key={event.event_id} event={event} />
              ))}
            </div>

            <div className="activity-pagination">
              <span>
                Showing {offset + 1}–{Math.min(offset + response.events.length, total)} of {total}
              </span>

              <div>
                <button
                  type="button"
                  className="activity-page-button"
                  onClick={previousPage}
                  disabled={!hasPrevious || loading}
                  aria-label="Previous page"
                >
                  <ChevronLeft size={16} />
                </button>
                <span>Page {currentPage} of {totalPages}</span>
                <button
                  type="button"
                  className="activity-page-button"
                  onClick={nextPage}
                  disabled={!hasNext || loading}
                  aria-label="Next page"
                >
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="activity-empty">
            <Clock3 size={23} />
            <strong>No recorded events found</strong>
            <span>
              There are no events matching the selected source and event filters.
              New events will appear here when recorded by the system.
            </span>
          </div>
        )}
      </section>

      <section className="activity-integrity-note">
        <ShieldCheck size={18} />
        <div>
          <strong>Audit integrity and authority boundary</strong>
          <p>
            This centre displays recorded approval lifecycle and WhatsApp processing
            events. It does not expose message content or grant permission to execute
            actions. Audit records remain immutable.
          </p>
        </div>
      </section>
    </div>
  )
}
