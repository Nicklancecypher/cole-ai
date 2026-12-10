import { useEffect, useState, type FormEvent } from "react"
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock3,
  FileText,
  Gauge,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  UserRound,
} from "lucide-react"

import {
  api,
  type Contact,
  type PriorityAssessment,
  type SensitivityLevel,
} from "./api"

type Props = {
  token: string
}

const sensitivityOptions: {
  value: SensitivityLevel
  label: string
}[] = [
  { value: "normal", label: "Normal" },
  { value: "personal", label: "Personal" },
  { value: "legal", label: "Legal" },
  { value: "financial", label: "Financial" },
  { value: "safety", label: "Safety" },
  { value: "security", label: "Security" },
]

const factorLabels: Record<string, string> = {
  urgency: "Urgency",
  importance: "Importance",
  consequence: "Consequence",
  deadline: "Deadline",
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString()
}

function PriorityCentre({ token }: Props) {
  const [contacts, setContacts] = useState<Contact[]>([])
  const [contactsLoading, setContactsLoading] = useState(true)

  const [itemId, setItemId] = useState("")
  const [summary, setSummary] = useState("")
  const [urgency, setUrgency] = useState(3)
  const [importance, setImportance] = useState(3)
  const [consequence, setConsequence] = useState(3)
  const [deadline, setDeadline] = useState("")
  const [sensitivity, setSensitivity] =
    useState<SensitivityLevel>("normal")
  const [sourceReliability, setSourceReliability] = useState(2)
  const [evidenceText, setEvidenceText] = useState("")
  const [contactId, setContactId] = useState("")

  const [assessment, setAssessment] =
    useState<PriorityAssessment | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")

  useEffect(() => {
    let active = true

    api.contacts(token)
      .then((result) => {
        if (active) setContacts(result)
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load contacts.",
          )
        }
      })
      .finally(() => {
        if (active) setContactsLoading(false)
      })

    return () => {
      active = false
    }
  }, [token])


  async function handleAssessment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    const evidence = evidenceText
      .split("\n")
      .map((entry) => entry.trim())
      .filter(Boolean)

    if (evidence.length > 10) {
      setError("Supporting evidence cannot exceed 10 entries.")
      setNotice("")
      setAssessment(null)
      return
    }

    if (evidence.some((entry) => entry.length > 500)) {
      setError(
        "Each supporting evidence entry must be 500 characters or fewer.",
      )
      setNotice("")
      setAssessment(null)
      return
    }

    setLoading(true)
    setError("")
    setNotice("")
    setAssessment(null)

    try {
      const result = await api.assessPriority(token, {
        item_id: itemId.trim(),
        summary: summary.trim(),
        urgency,
        importance,
        consequence,
        deadline_at: deadline
          ? new Date(deadline).toISOString()
          : null,
        sensitivity,
        source_reliability: sourceReliability,
        evidence,
        contact_id: contactId || null,
      })

      setAssessment(result)
      setNotice("Priority assessment completed by the backend.")
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to assess priority.",
      )
    } finally {
      setLoading(false)
    }
  }


  function resetAssessment() {
    setAssessment(null)
    setError("")
    setNotice("")
  }

  return (
    <div className="priority-centre">
      <div className="page-heading">
        <div>
          <p className="section-kicker">PRIORITY INTELLIGENCE</p>
          <h1>Priority Centre</h1>
          <p className="page-description">
            Assess urgency, importance, consequences and risk using
            COLE AI's backend priority engine.
          </p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={resetAssessment}
          disabled={loading || !assessment}
        >
          <RefreshCw size={15} />
          New assessment
        </button>
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={17} />
          {error}
        </div>
      )}

      {notice && (
        <div className="priority-notice" role="status">
          <CheckCircle2 size={16} />
          {notice}
        </div>
      )}

      <div className="priority-workspace">
        <section className="panel priority-form-panel">
          <div className="panel-heading">
            <div>
              <h2>Assessment inputs</h2>
              <p>
                Supply the facts. The backend calculates the priority.
              </p>
            </div>
            <Gauge size={20} />
          </div>

          <form className="priority-form" onSubmit={handleAssessment}>
            <label>
              Item ID
              <input
                value={itemId}
                onChange={(event) => setItemId(event.target.value)}
                maxLength={100}
                placeholder="e.g. project-deadline-001"
                required
              />
              <small>
                A reference you choose to identify this assessment.
              </small>
            </label>

            <label>
              Summary
              <textarea
                value={summary}
                onChange={(event) => setSummary(event.target.value)}
                maxLength={500}
                rows={3}
                placeholder="Describe the matter that needs prioritisation."
                required
              />
            </label>

            <div className="priority-rating-fields">
              <label>
                Urgency <strong>{urgency}/5</strong>
                <input
                  type="range"
                  min={0}
                  max={5}
                  step={1}
                  value={urgency}
                  onChange={(event) =>
                    setUrgency(Number(event.target.value))
                  }
                />
              </label>

              <label>
                Importance <strong>{importance}/5</strong>
                <input
                  type="range"
                  min={0}
                  max={5}
                  step={1}
                  value={importance}
                  onChange={(event) =>
                    setImportance(Number(event.target.value))
                  }
                />
              </label>

              <label>
                Consequence <strong>{consequence}/5</strong>
                <input
                  type="range"
                  min={0}
                  max={5}
                  step={1}
                  value={consequence}
                  onChange={(event) =>
                    setConsequence(Number(event.target.value))
                  }
                />
              </label>
            </div>

            <label>
              Deadline <span className="priority-optional">(optional)</span>
              <input
                type="datetime-local"
                value={deadline}
                onChange={(event) => setDeadline(event.target.value)}
              />
              <small>
                The selected local time is converted to a timezone-aware
                timestamp before submission.
              </small>
            </label>

            <label>
              Sensitivity
              <select
                value={sensitivity}
                onChange={(event) =>
                  setSensitivity(event.target.value as SensitivityLevel)
                }
              >
                {sensitivityOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Source reliability <strong>{sourceReliability}/5</strong>
              <input
                type="range"
                min={0}
                max={5}
                step={1}
                value={sourceReliability}
                onChange={(event) =>
                  setSourceReliability(Number(event.target.value))
                }
              />
              <small>
                This is a declared input, not independent source verification.
              </small>
            </label>

            <label>
              Supporting evidence
              <textarea
                value={evidenceText}
                onChange={(event) => setEvidenceText(event.target.value)}
                rows={3}
                placeholder={
                  "One evidence item per line.\nExample: Deadline confirmed by project owner."
                }
              />
              <small>
                Up to 10 entries, each no longer than 500 characters.
              </small>
            </label>

            <label>
              Associated contact
              <span className="priority-optional">(optional)</span>
              <select
                value={contactId}
                onChange={(event) => setContactId(event.target.value)}
                disabled={contactsLoading}
              >
                <option value="">
                  {contactsLoading
                    ? "Loading contacts..."
                    : "No associated contact"}
                </option>
                {contacts.map((contact) => (
                  <option
                    key={contact.contact_id}
                    value={contact.contact_id}
                  >
                    {contact.display_name} — {contact.relationship}
                  </option>
                ))}
              </select>
              <small>
                When selected, the backend applies that contact's relationship
                policy to the assessment.
              </small>
            </label>

            <button
              className="primary-button priority-submit"
              disabled={loading}
            >
              {loading ? (
                <RefreshCw size={16} className="spin" />
              ) : (
                <Activity size={16} />
              )}
              {loading ? "Assessing..." : "Run priority assessment"}
            </button>
          </form>
        </section>

        <div className="priority-result-column">
          <section className="panel priority-result-panel">
            <div className="panel-heading">
              <div>
                <h2>Assessment result</h2>
                <p>Authoritative response from the priority engine.</p>
              </div>
              <ShieldCheck size={20} />
            </div>

            {!assessment ? (
              <div className="priority-empty">
                <Gauge size={28} />
                <strong>No assessment yet</strong>
                <span>
                  Complete the assessment inputs and run the backend engine
                  to see the result here.
                </span>
              </div>
            ) : (
              <>
                <div className="priority-result-heading">
                  <div>
                    <span className={`priority-level ${assessment.priority}`}>
                      {assessment.priority.toUpperCase()}
                    </span>
                    <h3>{assessment.summary}</h3>
                    <small>{assessment.item_id}</small>
                  </div>

                  <div className="priority-score">
                    <strong>{assessment.score}</strong>
                    <span>/ 100</span>
                  </div>
                </div>

                <div className="priority-result-metrics">
                  <div>
                    <span>Confidence</span>
                    <strong>{assessment.confidence}%</strong>
                  </div>
                  <div>
                    <span>Owner review</span>
                    <strong>
                      {assessment.owner_review_required
                        ? "Required"
                        : "Not required"}
                    </strong>
                  </div>
                  <div>
                    <span>Escalation</span>
                    <strong>
                      {assessment.escalation_recommended
                        ? "Recommended"
                        : "Not recommended"}
                    </strong>
                  </div>
                </div>

                <div className="priority-confidence">
                  <div>
                    <span>Confidence level</span>
                    <strong>{assessment.confidence}%</strong>
                  </div>
                  <div className="priority-progress">
                    <span style={{ width: `${assessment.confidence}%` }} />
                  </div>
                  <p>{assessment.confidence_explanation}</p>
                </div>

                <div className="priority-section">
                  <div className="priority-section-heading">
                    <h3>Scoring factors</h3>
                    <span>BACKEND CALCULATION</span>
                  </div>

                  <div className="priority-factor-list">
                    {assessment.factors.map((factor) => (
                      <div className="priority-factor" key={factor.name}>
                        <div>
                          <strong>
                            {factorLabels[factor.name] ?? factor.name}
                          </strong>
                          <span>{factor.explanation}</span>
                        </div>
                        <div className="priority-factor-score">
                          <strong>+{factor.contribution}</strong>
                          <small>
                            {factor.value} × {factor.weight}
                          </small>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="priority-section">
                  <div className="priority-section-heading">
                    <h3>Decision reasoning</h3>
                    <FileText size={17} />
                  </div>

                  <ul className="priority-reasoning">
                    {assessment.reasoning.map((reason, index) => (
                      <li key={`${index}-${reason}`}>{reason}</li>
                    ))}
                  </ul>
                </div>

                {assessment.escalation_recommended && (
                  <div className="priority-escalation">
                    <AlertTriangle size={18} />
                    <div>
                      <strong>Escalation recommended</strong>
                      {assessment.escalation_reasons.map((reason) => (
                        <span key={reason}>{reason}</span>
                      ))}
                      <small>
                        No notification has been sent.
                      </small>
                    </div>
                  </div>
                )}

                {assessment.contact_id && (
                  <div className="priority-section">
                    <div className="priority-section-heading">
                      <h3>Relationship policy</h3>
                      <UserRound size={17} />
                    </div>

                    <div className="priority-policy-grid">
                      <div>
                        <span>Relationship</span>
                        <strong>{assessment.relationship ?? "Unknown"}</strong>
                      </div>
                      <div>
                        <span>Engagement</span>
                        <strong>
                          {assessment.engagement_allowed
                            ? "Allowed"
                            : "Prohibited"}
                        </strong>
                      </div>
                      <div>
                        <span>Automatic response</span>
                        <strong>
                          {assessment.automatic_response_allowed
                            ? "Allowed"
                            : "Not allowed"}
                        </strong>
                      </div>
                    </div>

                    {assessment.engagement_allowed === false && (
                      <div className="priority-policy-warning">
                        <ShieldAlert size={17} />
                        Relationship policy prohibits engagement regardless
                        of the priority score.
                      </div>
                    )}
                  </div>
                )}

                <div className="priority-assessment-meta">
                  <div>
                    <Clock3 size={15} />
                    <span>Assessed {formatDate(assessment.assessed_at)}</span>
                  </div>
                  <span>Policy version {assessment.policy_version}</span>
                </div>
              </>
            )}
          </section>

          <section className="panel priority-safety-panel">
            <div className="panel-heading">
              <div>
                <h2>Execution and authority boundary</h2>
                <p>What this assessment does—and does not do.</p>
              </div>
              <ShieldAlert size={20} />
            </div>

            <div className="priority-safety-item">
              <CheckCircle2 size={17} />
              <span>
                Calculates priority, confidence, review requirements and
                escalation recommendations.
              </span>
            </div>

            <div className="priority-safety-item">
              <AlertTriangle size={17} />
              <span>
                Does not send notifications, execute actions or create
                approval decisions.
              </span>
            </div>

            <div className="priority-safety-item">
              <ShieldCheck size={17} />
              <span>
                Priority never grants permission. Backend relationship
                restrictions remain authoritative.
              </span>
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}

export default PriorityCentre
