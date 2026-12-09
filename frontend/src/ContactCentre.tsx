
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react"
import {
  AlertTriangle,
  CheckCircle2,
  CircleAlert,
  LockKeyhole,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  UserRound,
  Users,
} from "lucide-react"

import {
  api,
  type Contact,
  type ContactDecision,
  type RelationshipType,
} from "./api"

type Props = {
  token: string
  onContactsChanged: () => void
}

const relationshipOptions: { value: RelationshipType; label: string }[] = [
  { value: "new_contact", label: "New contact" },
  { value: "inner_circle", label: "Inner circle" },
  { value: "family", label: "Family" },
  { value: "professional", label: "Professional" },
  { value: "collaborator", label: "Collaborator" },
  { value: "friend", label: "Friend" },
  { value: "acquaintance", label: "Acquaintance" },
  { value: "neighbour", label: "Neighbour" },
  { value: "vip", label: "VIP" },
  { value: "restricted", label: "Restricted" },
  { value: "no_contact", label: "No Contact" },
]

function relationshipLabel(value: RelationshipType) {
  return relationshipOptions.find((item) => item.value === value)?.label ?? value
}

function maskPhoneNumber(value: string) {
  const visible = value.slice(-4)
  return `${"*".repeat(Math.max(0, value.length - 4))}${visible}`
}

function formatDate(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString()
}

function ContactCentre({ token, onContactsChanged }: Props) {
  const [contacts, setContacts] = useState<Contact[]>([])
  const [selectedId, setSelectedId] = useState("")
  const [selectedContact, setSelectedContact] = useState<Contact | null>(null)
  const [decision, setDecision] = useState<ContactDecision | null>(null)

  const [loading, setLoading] = useState(true)
  const [loadedContactId, setLoadedContactId] = useState("")
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  const [search, setSearch] = useState("")

  const [showCreateForm, setShowCreateForm] = useState(false)
  const [displayName, setDisplayName] = useState("")
  const [phoneNumber, setPhoneNumber] = useState("")

  const [relationship, setRelationship] =
    useState<RelationshipType>("new_contact")

  // Only display profile data belonging to the currently selected contact.
  const activeContact =
    selectedId && selectedContact?.contact_id === selectedId
      ? selectedContact
      : null

  const activeDecision =
    activeContact && decision?.contact_id === activeContact.contact_id
      ? decision
      : null

  const detailLoading =
    Boolean(selectedId) && loadedContactId !== selectedId

  const loadContacts = useCallback(async () => {
    setLoading(true)
    setError("")

    try {
      const result = await api.contacts(token)
      setContacts(result)

      setSelectedId((current) => {
        if (current && result.some((contact) => contact.contact_id === current)) {
          return current
        }

        return result[0]?.contact_id ?? ""
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load contacts.")
    } finally {
      setLoading(false)
    }
  }, [token])

  // Load the directory when the owner session becomes available.
  useEffect(() => {
    let active = true

    api.contacts(token)
      .then((result) => {
        if (!active) return

        setContacts(result)

        setSelectedId((current) => {
          if (current && result.some((contact) => contact.contact_id === current)) {
            return current
          }

          return result[0]?.contact_id ?? ""
        })
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Unable to load contacts.",
          )
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [token])

  // Load the selected contact and its authoritative backend policy decision.
  useEffect(() => {
    let active = true

    if (!selectedId) {
      return () => {
        active = false
      }
    }

    async function loadContactDetails() {
      try {
        const [contact, contactDecision] = await Promise.all([
          api.contact(token, selectedId),
          api.contactDecision(token, selectedId),
        ])

        if (active) {
          setSelectedContact(contact)
          setDecision(contactDecision)
          setRelationship(contact.relationship)
          setError("")
        }
      } catch (err) {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Unable to load contact details.",
          )
          setSelectedContact(null)
          setDecision(null)
        }
      } finally {
        if (active) {
          setLoadedContactId(selectedId)
        }
      }
    }

    void loadContactDetails()

    return () => {
      active = false
    }
  }, [token, selectedId])

  const filteredContacts = useMemo(() => {
    const query = search.trim().toLowerCase()

    if (!query) return contacts

    return contacts.filter((contact) =>
      [
        contact.display_name,
        contact.relationship,
        contact.phone_number.slice(-4),
      ].some((value) => value.toLowerCase().includes(query)),
    )
  }, [contacts, search])

  async function handleCreateContact(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    setError("")
    setNotice("")

    try {
      const created = await api.createContact(token, {
        display_name: displayName,
        phone_number: phoneNumber,
      })

      setDisplayName("")
      setPhoneNumber("")
      setShowCreateForm(false)
      setSelectedId(created.contact_id)

      await loadContacts()

      setSelectedId(created.contact_id)
      setNotice("Contact registered. Owner classification is still required.")
      onContactsChanged()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to register contact.",
      )
    } finally {
      setSaving(false)
    }
  }

  async function handleClassification(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()

    if (!activeContact) return

    setSaving(true)
    setError("")
    setNotice("")

    try {
      const updated = await api.classifyContact(
        token,
        activeContact.contact_id,
        relationship,
      )

      setSelectedContact(updated)

      const updatedDecision = await api.contactDecision(
        token,
        updated.contact_id,
      )

      setDecision(updatedDecision)
      setNotice("Relationship classification updated by owner.")

      await loadContacts()
      onContactsChanged()
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to update classification.",
      )
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="contact-centre">
      <div className="page-heading">
        <div>
          <p className="section-kicker">RELATIONSHIP INTELLIGENCE</p>
          <h1>Contact Centre</h1>
          <p className="page-description">
            Manage contacts, owner classifications and relationship policies.
          </p>
        </div>

        <div className="contact-heading-actions">
          <button
            className="secondary-button"
            onClick={() => void loadContacts()}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? "spin" : ""} />
            Refresh
          </button>

          <button
            className="primary-button"
            onClick={() => {
              setShowCreateForm((current) => !current)
              setError("")
              setNotice("")
            }}
          >
            <Plus size={16} />
            Register contact
          </button>
        </div>
      </div>

      {error && (
        <div className="dashboard-error" role="alert">
          <CircleAlert size={16} />
          {error}
        </div>
      )}

      {notice && (
        <div className="contact-notice" role="status">
          <CheckCircle2 size={16} />
          {notice}
        </div>
      )}

      {showCreateForm && (
        <section className="panel contact-create-panel">
          <div className="panel-heading">
            <div>
              <h2>Register a contact</h2>
              <p>New contacts begin with conservative permissions.</p>
            </div>
            <UserRound size={20} />
          </div>

          <form className="contact-form" onSubmit={handleCreateContact}>
            <div className="contact-form-grid">
              <label>
                Display name
                <input
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  maxLength={100}
                  minLength={1}
                  placeholder="e.g. Alex Mwangi"
                  required
                />
              </label>

              <label>
                Phone number
                <input
                  type="tel"
                  value={phoneNumber}
                  onChange={(event) => setPhoneNumber(event.target.value)}
                  minLength={7}
                  maxLength={20}
                  placeholder="e.g. +254712345678"
                  required
                />
                <small>
                  Use an international number. The backend validates and
                  normalizes it.
                </small>
              </label>
            </div>

            <div className="contact-form-actions">
              <button
                type="button"
                className="secondary-button"
                onClick={() => setShowCreateForm(false)}
                disabled={saving}
              >
                Cancel
              </button>

              <button className="primary-button" disabled={saving}>
                <Plus size={15} />
                {saving ? "Registering..." : "Create contact"}
              </button>
            </div>
          </form>
        </section>
      )}

      <div className="contact-summary">
        <div>
          <Users size={19} />
          <span>Registered contacts</span>
          <strong>{contacts.length}</strong>
        </div>

        <div>
          <ShieldCheck size={19} />
          <span>Owner classified</span>
          <strong>{contacts.filter((item) => item.owner_verified).length}</strong>
        </div>

        <div>
          <LockKeyhole size={19} />
          <span>Restricted / No Contact</span>
          <strong>
            {
              contacts.filter(
                (item) =>
                  item.relationship === "restricted" ||
                  item.relationship === "no_contact",
              ).length
            }
          </strong>
        </div>
      </div>

      <div className="contact-workspace">
        <section className="panel contact-directory">
          <div className="panel-heading">
            <div>
              <h2>Directory</h2>
              <p>Search and select a registered contact.</p>
            </div>
            <Users size={19} />
          </div>

          <div className="contact-search">
            <Search size={15} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, relationship or last 4 digits"
              aria-label="Search contacts"
            />
          </div>

          {loading ? (
            <div className="contact-empty">
              <RefreshCw size={20} className="spin" />
              Loading contacts...
            </div>
          ) : filteredContacts.length === 0 ? (
            <div className="contact-empty">
              <Users size={23} />
              <strong>
                {contacts.length ? "No matching contacts" : "No contacts yet"}
              </strong>
              <span>
                {contacts.length
                  ? "Try another search term."
                  : "Register a contact to begin building your relationship directory."}
              </span>
            </div>
          ) : (
            <div className="contact-list">
              {filteredContacts.map((contact) => (
                <button
                  key={contact.contact_id}
                  type="button"
                  className={`contact-list-item ${
                    selectedId === contact.contact_id ? "selected" : ""
                  }`}
                  onClick={() => setSelectedId(contact.contact_id)}
                >
                  <span className="contact-avatar">
                    {contact.display_name.charAt(0).toUpperCase()}
                  </span>

                  <span className="contact-list-copy">
                    <strong>{contact.display_name}</strong>
                    <small>{maskPhoneNumber(contact.phone_number)}</small>
                    <span className="contact-relationship">
                      {relationshipLabel(contact.relationship)}
                    </span>
                  </span>

                  <span
                    className={`contact-verification ${
                      contact.owner_verified ? "verified" : "unverified"
                    }`}
                    title={
                      contact.owner_verified
                        ? "Owner classified"
                        : "Awaiting owner classification"
                    }
                  >
                    {contact.owner_verified ? "Classified" : "Unverified"}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="panel contact-profile">
          <div className="panel-heading">
            <div>
              <h2>Contact profile</h2>
              <p>Classification and policy decision.</p>
            </div>
            <UserRound size={19} />
          </div>

          {detailLoading ? (
            <div className="contact-empty">
              <RefreshCw size={20} className="spin" />
              Loading contact profile...
            </div>
          ) : !activeContact ? (
            <div className="contact-empty">
              <UserRound size={23} />
              <strong>Select a contact</strong>
              <span>
                Choose a contact from the directory to inspect its profile.
              </span>
            </div>
          ) : (
            <>
              <div className="contact-profile-heading">
                <span className="contact-profile-avatar">
                  {activeContact.display_name.charAt(0).toUpperCase()}
                </span>
                <div>
                  <h3>{activeContact.display_name}</h3>
                  <span>{maskPhoneNumber(activeContact.phone_number)}</span>
                </div>
              </div>

              <div className="contact-meta-grid">
                <div>
                  <span>Contact ID</span>
                  <code>{activeContact.contact_id}</code>
                </div>

                <div>
                  <span>Registered</span>
                  <strong>{formatDate(activeContact.created_at)}</strong>
                </div>

                <div>
                  <span>Owner classification</span>
                  <strong>
                    {activeContact.owner_verified ? "Completed" : "Pending"}
                  </strong>
                </div>

                <div>
                  <span>Current relationship</span>
                  <strong>{relationshipLabel(activeContact.relationship)}</strong>
                </div>
              </div>

              <form
                className="contact-classification"
                onSubmit={handleClassification}
              >
                <label htmlFor="contact-relationship">
                  Owner relationship classification
                </label>

                <select
                  id="contact-relationship"
                  value={relationship}
                  onChange={(event) =>
                    setRelationship(event.target.value as RelationshipType)
                  }
                >
                  {relationshipOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>

                <p>
                  Classification is an explicit owner action. The backend
                  determines the resulting policy.
                </p>

                <button
                  className="primary-button"
                  disabled={
                    saving ||
                    (relationship === activeContact.relationship &&
                      activeContact.owner_verified)
                  }
                >
                  <ShieldCheck size={15} />
                  {saving ? "Saving..." : "Save classification"}
                </button>
              </form>

              <div className="contact-policy">
                <div className="contact-policy-heading">
                  <h3>Backend relationship decision</h3>
                  <span>LIVE POLICY RESULT</span>
                </div>

                {!activeDecision ? (
                  <div className="contact-empty compact">
                    Policy decision unavailable.
                  </div>
                ) : (
                  <>
                    <div
                      className={`contact-policy-status ${
                        activeDecision.engagement_allowed ? "allowed" : "blocked"
                      }`}
                    >
                      {activeDecision.engagement_allowed ? (
                        <CheckCircle2 size={17} />
                      ) : (
                        <AlertTriangle size={17} />
                      )}

                      <strong>
                        {activeDecision.engagement_allowed
                          ? "Engagement allowed by default policy"
                          : "Engagement prohibited"}
                      </strong>
                    </div>

                    <div className="contact-policy-grid">
                      <div>
                        <span>Automatic response</span>
                        <strong>
                          {activeDecision.automatic_response_allowed
                            ? "Allowed by default"
                            : "Not allowed"}
                        </strong>
                      </div>

                      <div>
                        <span>Owner review</span>
                        <strong>
                          {activeDecision.owner_review_required
                            ? "Required"
                            : "Not required by default"}
                        </strong>
                      </div>
                    </div>

                    <p className="contact-policy-reason">
                      {activeDecision.reason}
                    </p>
                  </>
                )}
              </div>

              {activeContact.relationship === "no_contact" && (
                <div className="contact-no-contact-warning">
                  <LockKeyhole size={17} />
                  <span>
                    No Contact Protocol is active. Automated engagement is
                    prohibited by the backend policy.
                  </span>
                </div>
              )}

              <p className="contact-verification-note">
                Owner classification does not independently verify a person's
                identity.
              </p>
            </>
          )}
        </section>
      </div>
    </div>
  )
}

export default ContactCentre
