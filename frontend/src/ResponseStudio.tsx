import { useCallback, useEffect, useMemo, useRef, useState, type FormEvent } from "react"
import {
  Archive,
  AlertTriangle,
  CheckCircle2,
  Clock3,
  FileText,
  History,
  LockKeyhole,
  MessageSquare,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
} from "lucide-react"

import {
  api,
  ApiError,
  type Contact,
  type DraftAuditResponse,
  type DraftResponse,
  type DraftStatus,
  type PersonalityType,
  type ResponseIntent,
  type ResponseSensitivity,
} from "./api"

type Props = {
  token: string
}

const personalityOptions: { value: PersonalityType; label: string; description: string }[] = [
  { value: "architect", label: "Architect", description: "Precise, structured and analytical" },
  { value: "companion", label: "Companion", description: "Supportive and conversational" },
  { value: "community", label: "Community", description: "Inclusive and collaborative" },
  { value: "negotiator", label: "Negotiator", description: "Diplomatic and outcome-oriented" },
  { value: "banter", label: "Banter", description: "Playful and witty" },
  { value: "chaos", label: "Chaos", description: "Unconventional and challenging" },
  { value: "gatekeeper", label: "Gatekeeper", description: "Protective and security-conscious" },
]

const intentOptions: { value: ResponseIntent; label: string }[] = [
  { value: "inform", label: "Inform" },
  { value: "advise", label: "Advise" },
  { value: "question", label: "Ask a question" },
  { value: "challenge", label: "Challenge" },
  { value: "acknowledge", label: "Acknowledge" },
  { value: "decline", label: "Decline" },
]

const sensitivityOptions: { value: ResponseSensitivity; label: string }[] = [
  { value: "normal", label: "Normal" },
  { value: "personal", label: "Personal" },
  { value: "legal", label: "Legal" },
  { value: "financial", label: "Financial" },
  { value: "safety", label: "Safety" },
  { value: "security", label: "Security" },
]

const statusOptions: { value: DraftStatus | "all"; label: string }[] = [
  { value: "all", label: "All drafts" },
  { value: "draft", label: "Draft" },
  { value: "review_required", label: "Review required" },
  { value: "archived", label: "Archived" },
]

const pageSize = 20

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

function formatLabel(value: string) {
  return value.replaceAll("_", " ")
}

function statusClass(status: DraftStatus) {
  return status === "review_required" ? "review" : status
}

function ResponseStudio({ token }: Props) {
  const [contacts, setContacts] = useState<Contact[]>([])
  const [drafts, setDrafts] = useState<DraftResponse[]>([])
  const [total, setTotal] = useState(0)
  const [selectedDraftId, setSelectedDraftId] = useState("")
  const [selectedDraft, setSelectedDraft] = useState<DraftResponse | null>(null)
  const [audit, setAudit] = useState<DraftAuditResponse | null>(null)

  const [contactId, setContactId] = useState("")
  const [personality, setPersonality] = useState<PersonalityType>("architect")
  const [intent, setIntent] = useState<ResponseIntent>("inform")
  const [sensitivity, setSensitivity] = useState<ResponseSensitivity>("normal")
  const [objective, setObjective] = useState("")
  const [ownerInstruction, setOwnerInstruction] = useState("")

  const [draftText, setDraftText] = useState("")
  const [statusFilter, setStatusFilter] = useState<DraftStatus | "all">("all")
  const [contactFilter, setContactFilter] = useState("")
  const [offset, setOffset] = useState(0)

  const [loading, setLoading] = useState(true)
  const [detailLoading, setDetailLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const draftsRequestId = useRef(0)

  const activeContact = useMemo(
    () => contacts.find((contact) => contact.contact_id === contactId) ?? null,
    [contacts, contactId],
  )

  const loadContacts = useCallback(async () => {
    const result = await api.contacts(token)
    setContacts(result)

    setContactId((current) => {
      if (current && result.some((item) => item.contact_id === current)) {
        return current
      }
      return result[0]?.contact_id ?? ""
    })
  }, [token])

  const loadDrafts = useCallback(async (nextOffset = offset) => {
    const requestId = ++draftsRequestId.current

    setLoading(true)
    setError("")

    try {
      const result = await api.drafts(token, {
        status: statusFilter,
        contact_id: contactFilter || undefined,
        limit: pageSize,
        offset: nextOffset,
      })

      if (requestId !== draftsRequestId.current) return

      setDrafts(result.drafts)
      setTotal(result.total)
      setOffset(nextOffset)

      if (result.drafts.length === 0) {
        setSelectedDraftId("")
        setSelectedDraft(null)
        setDraftText("")
        setAudit(null)
        setDetailLoading(false)
      } else {
        setSelectedDraftId((current) => {
          if (current && result.drafts.some((item) => item.draft_id === current)) {
            return current
          }
          return result.drafts[0].draft_id
        })
      }
    } catch (err) {
      if (requestId === draftsRequestId.current) {
        setError(err instanceof Error ? err.message : "Unable to load drafts.")
      }
    } finally {
      if (requestId === draftsRequestId.current) {
        setLoading(false)
      }
    }
  }, [token, statusFilter, contactFilter, offset])
  useEffect(() => {
    let active = true

    async function initialize() {
      setLoading(true)
      setError("")

      try {
        const [contactResult, draftResult] = await Promise.all([
          api.contacts(token),
          api.drafts(token, {
            status: "all",
            limit: pageSize,
            offset: 0,
          }),
        ])

        if (!active) return

        setContacts(contactResult)
        setContactId(contactResult[0]?.contact_id ?? "")
        setDrafts(draftResult.drafts)
        setTotal(draftResult.total)
        setSelectedDraftId(draftResult.drafts[0]?.draft_id ?? "")
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Unable to initialize Response Studio.")
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    void initialize()

    return () => {
      active = false
    }
  }, [token])

  useEffect(() => {
    if (!selectedDraftId) {
      return
    }

    let active = true

    async function loadSelectedDraft() {
      setDetailLoading(true)
      setSelectedDraft(null)
      setAudit(null)

      try {
        const result = await api.draft(token, selectedDraftId)
        const auditResult = await api.draftAudit(token, selectedDraftId)

        if (active) {
          setSelectedDraft(result)
          setDraftText(result.draft_text)
          setAudit(auditResult)
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : "Unable to load draft details.")
        }
      } finally {
        if (active) setDetailLoading(false)
      }
    }

    void loadSelectedDraft()

    return () => {
      active = false
    }
  }, [token, selectedDraftId])

  async function handleCreateDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError("")
    setNotice("")

    try {
      const created = await api.createDraft(token, {
        contact_id: contactId,
        personality,
        intent,
        sensitivity,
        objective,
        owner_instruction: ownerInstruction.trim() || null,
      })

      setObjective("")
      setOwnerInstruction("")
      setStatusFilter("all")
      setContactFilter("")
      setOffset(0)
      setSelectedDraftId(created.draft_id)
      setNotice(
        created.status === "review_required"
          ? "Draft created. Owner review is required before any further consideration."
          : "Draft created successfully. It has not been sent.",
      )

      const refreshed = await api.drafts(token, {
        status: "all",
        limit: pageSize,
        offset: 0,
      })

      setDrafts(refreshed.drafts)
      setTotal(refreshed.total)
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Unable to generate draft.",
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleSaveDraft(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!selectedDraft || selectedDraft.status === "archived") return

    setSaving(true)
    setError("")
    setNotice("")

    try {
      const updated = await api.updateDraft(
        token,
        selectedDraft.draft_id,
        draftText,
      )

      setSelectedDraft(updated)
      setDraftText(updated.draft_text)
      setNotice(`Draft saved. Revision ${updated.revision} recorded.`)

      const auditResult = await api.draftAudit(token, updated.draft_id)
      setAudit(auditResult)
      await loadDrafts(offset)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to save draft.")
    } finally {
      setSaving(false)
    }
  }

  async function handleArchiveDraft() {
    if (!selectedDraft || selectedDraft.status === "archived") return

    const confirmed = window.confirm(
      "Archive this draft? Archived drafts cannot be edited.",
    )

    if (!confirmed) return

    setSaving(true)
    setError("")
    setNotice("")

    try {
      const archived = await api.archiveDraft(token, selectedDraft.draft_id)
      setSelectedDraft(archived)
      setDraftText(archived.draft_text)
      setNotice("Draft archived. No message was sent.")

      const auditResult = await api.draftAudit(token, archived.draft_id)
      setAudit(auditResult)
      await loadDrafts(offset)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to archive draft.")
    } finally {
      setSaving(false)
    }
  }

  function handleFilterChange(
    nextStatus: DraftStatus | "all",
    nextContact = contactFilter,
  ) {
    const requestId = ++draftsRequestId.current

    setStatusFilter(nextStatus)
    setContactFilter(nextContact)
    setOffset(0)
    setSelectedDraftId("")
    setSelectedDraft(null)
    setDraftText("")
    setAudit(null)
    setDetailLoading(false)
    setDrafts([])
    setLoading(true)
    setError("")

    void api.drafts(token, {
      status: nextStatus,
      contact_id: nextContact || undefined,
      limit: pageSize,
      offset: 0,
    }).then((result) => {
      if (requestId !== draftsRequestId.current) return

      setDrafts(result.drafts)
      setTotal(result.total)
      setSelectedDraftId(result.drafts[0]?.draft_id ?? "")
    }).catch((err: unknown) => {
      if (requestId === draftsRequestId.current) {
        setError(err instanceof Error ? err.message : "Unable to filter drafts.")
      }
    }).finally(() => {
      if (requestId === draftsRequestId.current) {
        setLoading(false)
      }
    })
  }
  const restrictedContact =
    activeContact?.relationship === "restricted" ||
    activeContact?.relationship === "no_contact"

  return (
    <div className="response-studio">
      <div className="page-heading">
        <div>
          <p className="section-kicker">COMMUNICATION INTELLIGENCE</p>
          <h1>Response Studio</h1>
          <p className="page-description">
            Prepare, review and maintain owner-controlled communication drafts.
          </p>
        </div>

        <button
          type="button"
          className="secondary-button"
          onClick={() => {
            void loadContacts()
            void loadDrafts(0)
          }}
          disabled={loading}
        >
          <RefreshCw size={15} className={loading ? "spin" : ""} />
          Refresh
        </button>
      </div>

      <div className="response-safety-banner">
        <ShieldCheck size={19} />
        <div>
          <strong>Draft-only workspace · Owner authority preserved</strong>
          <span>
            Response Studio cannot send messages, execute actions or bypass the Approval Centre.
          </span>
        </div>
        <span className="response-safety-badge">NO EXECUTION</span>
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          <AlertTriangle size={16} />
          {error}
        </div>
      )}

      {notice && (
        <div className="response-notice" role="status">
          <CheckCircle2 size={16} />
          {notice}
        </div>
      )}

      <div className="response-summary">
        <div>
          <FileText size={18} />
          <span>Loaded drafts</span>
          <strong>{drafts.length}</strong>
        </div>
        <div>
          <Clock3 size={18} />
          <span>Total matching drafts</span>
          <strong>{total}</strong>
        </div>
        <div>
          <ShieldCheck size={18} />
          <span>Review required</span>
          <strong>{drafts.filter((item) => item.status === "review_required").length}</strong>
        </div>
      </div>

      <div className="response-workspace">
        <section className="panel response-composer">
          <div className="panel-heading">
            <div>
              <h2>Draft composer</h2>
              <p>Define the intended communication.</p>
            </div>
            <Sparkles size={19} />
          </div>

          {contacts.length === 0 ? (
            <div className="response-empty">
              <MessageSquare size={24} />
              <strong>No contacts available</strong>
              <span>Register a contact in Contact Centre before creating a draft.</span>
            </div>
          ) : (
            <form className="response-form" onSubmit={handleCreateDraft}>
              <label>
                Recipient contact
                <select
                  value={contactId}
                  onChange={(event) => setContactId(event.target.value)}
                  required
                >
                  {contacts.map((contact) => (
                    <option key={contact.contact_id} value={contact.contact_id}>
                      {contact.display_name} · {formatLabel(contact.relationship)}
                    </option>
                  ))}
                </select>
              </label>

              {activeContact && (
                <div className={`response-contact-context ${restrictedContact ? "blocked" : ""}`}>
                  {restrictedContact ? <LockKeyhole size={16} /> : <ShieldCheck size={16} />}
                  <div>
                    <strong>{formatLabel(activeContact.relationship)}</strong>
                    <span>
                      {restrictedContact
                        ? "The backend will block draft generation for this relationship."
                        : activeContact.owner_verified
                          ? "Owner classification recorded."
                          : "Unverified contact. Owner review will be required."}
                    </span>
                  </div>
                </div>
              )}

              <label>
                Communication personality
                <select
                  value={personality}
                  onChange={(event) => setPersonality(event.target.value as PersonalityType)}
                >
                  {personalityOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label} — {option.description}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Response intent
                <select
                  value={intent}
                  onChange={(event) => setIntent(event.target.value as ResponseIntent)}
                >
                  {intentOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Sensitivity classification
                <select
                  value={sensitivity}
                  onChange={(event) => setSensitivity(event.target.value as ResponseSensitivity)}
                >
                  {sensitivityOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                <small>
                  Personal, legal, financial, safety and security drafts require owner review.
                </small>
              </label>

              <label>
                Communication objective
                <textarea
                  value={objective}
                  onChange={(event) => setObjective(event.target.value)}
                  minLength={3}
                  maxLength={500}
                  rows={4}
                  placeholder="What should this communication achieve?"
                  required
                />
                <small>{objective.length}/500 characters</small>
              </label>

              <label>
                Private owner instruction <span className="response-optional">OPTIONAL</span>
                <textarea
                  value={ownerInstruction}
                  onChange={(event) => setOwnerInstruction(event.target.value)}
                  maxLength={1000}
                  rows={3}
                  placeholder="Internal guidance for this drafting request..."
                />
                <small>
                  Internal metadata only. This instruction is not inserted into recipient-facing draft text.
                </small>
              </label>

              <button
                type="submit"
                className="primary-button response-submit"
                disabled={saving || !contactId || objective.trim().length < 3}
              >
                <Sparkles size={16} />
                {saving ? "Generating..." : "Generate draft"}
              </button>
            </form>
          )}
        </section>

        <div className="response-right-column">
          <section className="panel response-draft-panel">
            <div className="panel-heading">
              <div>
                <h2>Draft workspace</h2>
                <p>Select a draft to inspect, edit or archive.</p>
              </div>
              <FileText size={19} />
            </div>

            <div className="response-filters">
              <label>
                Status
                <select
                  value={statusFilter}
                  onChange={(event) =>
                    handleFilterChange(event.target.value as DraftStatus | "all")
                  }
                >
                  {statusOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </label>

              <label>
                Contact
                <select
                  value={contactFilter}
                  onChange={(event) => handleFilterChange(statusFilter, event.target.value)}
                >
                  <option value="">All contacts</option>
                  {contacts.map((contact) => (
                    <option key={contact.contact_id} value={contact.contact_id}>
                      {contact.display_name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {loading ? (
              <div className="response-empty">
                <RefreshCw size={20} className="spin" />
                <span>Loading drafts...</span>
              </div>
            ) : drafts.length === 0 ? (
              <div className="response-empty">
                <FileText size={24} />
                <strong>No drafts found</strong>
                <span>Generated drafts will appear here.</span>
              </div>
            ) : (
              <div className="response-draft-list">
                {drafts.map((draft) => (
                  <button
                    type="button"
                    key={draft.draft_id}
                    className={`response-draft-item ${
                      selectedDraftId === draft.draft_id ? "selected" : ""
                    }`}
                    onClick={() => setSelectedDraftId(draft.draft_id)}
                  >
                    <span className="response-draft-icon">
                      <MessageSquare size={16} />
                    </span>
                    <span className="response-draft-copy">
                      <strong>{draft.contact_name}</strong>
                      <span>{draft.objective}</span>
                      <small>
                        Revision {draft.revision} · {formatDate(draft.updated_at)}
                      </small>
                    </span>
                    <span className={`response-status ${statusClass(draft.status)}`}>
                      {formatLabel(draft.status)}
                    </span>
                  </button>
                ))}
              </div>
            )}

            <div className="response-pagination">
              <span>
                {total === 0
                  ? "No results"
                  : `${offset + 1}â€“${Math.min(offset + drafts.length, total)} of ${total}`}
              </span>
              <div>
                <button
                  type="button"
                  className="response-page-button"
                  disabled={offset === 0 || loading}
                  onClick={() => void loadDrafts(Math.max(0, offset - pageSize))}
                  aria-label="Previous page"
                >
                  â€¹
                </button>
                <button
                  type="button"
                  className="response-page-button"
                  disabled={offset + pageSize >= total || loading}
                  onClick={() => void loadDrafts(offset + pageSize)}
                  aria-label="Next page"
                >
                  â€º
                </button>
              </div>
            </div>
          </section>

          <section className="panel response-editor-panel">
            <div className="panel-heading">
              <div>
                <h2>Draft editor</h2>
                <p>Review and revise recipient-facing text.</p>
              </div>
              <MessageSquare size={19} />
            </div>

            {detailLoading ? (
              <div className="response-empty">
                <RefreshCw size={20} className="spin" />
                <span>Loading selected draft...</span>
              </div>
            ) : !selectedDraft ? (
              <div className="response-empty">
                <FileText size={24} />
                <strong>Select a draft</strong>
                <span>Choose a draft from the workspace to inspect its content and history.</span>
              </div>
            ) : (
              <>
                <div className="response-editor-meta">
                  <div>
                    <span>Recipient</span>
                    <strong>{selectedDraft.contact_name}</strong>
                  </div>
                  <div>
                    <span>Relationship</span>
                    <strong>{formatLabel(selectedDraft.relationship)}</strong>
                  </div>
                  <div>
                    <span>Personality</span>
                    <strong>{formatLabel(selectedDraft.personality)}</strong>
                  </div>
                  <div>
                    <span>Intent</span>
                    <strong>{formatLabel(selectedDraft.intent)}</strong>
                  </div>
                  <div>
                    <span>Sensitivity</span>
                    <strong>{formatLabel(selectedDraft.sensitivity)}</strong>
                  </div>
                  <div>
                    <span>Revision</span>
                    <strong>{selectedDraft.revision}</strong>
                  </div>
                </div>

                {selectedDraft.owner_review_required && (
                  <div className="response-review-warning">
                    <AlertTriangle size={17} />
                    <span>
                      Owner review required. This draft must not be treated as approved or ready for execution.
                    </span>
                  </div>
                )}

                <form className="response-editor-form" onSubmit={handleSaveDraft}>
                  <label htmlFor="response-draft-text">Recipient-facing draft</label>
                  <textarea
                    id="response-draft-text"
                    value={draftText}
                    onChange={(event) => setDraftText(event.target.value)}
                    maxLength={10000}
                    rows={10}
                    disabled={selectedDraft.status === "archived"}
                  />
                  <div className="response-editor-footer">
                    <span>{draftText.length} characters</span>
                    <button
                      type="submit"
                      className="primary-button"
                      disabled={
                        saving ||
                        selectedDraft.status === "archived" ||
                        !draftText.trim() ||
                        draftText === selectedDraft.draft_text
                      }
                    >
                      <Save size={15} />
                      {saving ? "Saving..." : "Save revision"}
                    </button>
                  </div>
                </form>

                <div className="response-generation-note">
                  <Sparkles size={16} />
                  <div>
                    <strong>Generation method: {selectedDraft.generation_method}</strong>
                    <span>
                      Deterministic metadata template. This is not contextual LLM generation and does not use inbound message transcripts.
                    </span>
                  </div>
                </div>

                <div className="response-integrity">
                  <div>
                    <span>Content hash</span>
                    <code>{selectedDraft.content_hash}</code>
                  </div>
                  <div>
                    <span>Policy version</span>
                    <strong>{selectedDraft.policy_version}</strong>
                  </div>
                  <div>
                    <span>Owner verified</span>
                    <strong>{selectedDraft.owner_verified ? "Yes" : "No"}</strong>
                  </div>
                </div>

                <div className="response-editor-actions">
                  <span className={`response-status ${statusClass(selectedDraft.status)}`}>
                    {formatLabel(selectedDraft.status)}
                  </span>
                  <button
                    type="button"
                    className="secondary-button response-archive-button"
                    onClick={() => void handleArchiveDraft()}
                    disabled={saving || selectedDraft.status === "archived"}
                  >
                    <Archive size={15} />
                    {selectedDraft.status === "archived" ? "Archived" : "Archive draft"}
                  </button>
                </div>
              </>
            )}
          </section>

          <section className="panel response-audit-panel">
            <div className="panel-heading">
              <div>
                <h2>Draft audit history</h2>
                <p>Recorded events for the selected draft.</p>
              </div>
              <History size={19} />
            </div>

            {!selectedDraft ? (
              <div className="response-empty compact">
                Select a draft to inspect its audit history.
              </div>
            ) : !audit ? (
              <div className="response-empty compact">
                <RefreshCw size={17} className="spin" />
                Loading audit history...
              </div>
            ) : audit.events.length === 0 ? (
              <div className="response-empty compact">
                No audit events recorded.
              </div>
            ) : (
              <div className="response-audit-list">
                {audit.events.map((event) => (
                  <div className="response-audit-event" key={event.event_id}>
                    <span className="response-audit-marker">
                      <History size={14} />
                    </span>
                    <div>
                      <strong>{formatLabel(event.event_type)}</strong>
                      <span>{event.actor} · {formatDate(event.occurred_at)}</span>
                      {event.revision !== null && (
                        <small>Revision {event.revision}</small>
                      )}
                      {event.content_hash && (
                        <code>{event.content_hash}</code>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="response-audit-footer">
              <ShieldCheck size={14} />
              <span>Audit history is read-only. Execution authorization is always false.</span>
            </div>
          </section>
        </div>
      </div>

      <div className="response-integrity-note">
        <LockKeyhole size={18} />
        <div>
          <strong>Communication control boundary</strong>
          <p>
            Saving or archiving a draft does not approve, transmit or execute it.
            Response Studio has no message-sending capability. Owner approval remains a separate control.
          </p>
        </div>
      </div>
    </div>
  )
}

export default ResponseStudio
