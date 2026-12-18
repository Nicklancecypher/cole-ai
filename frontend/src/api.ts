
const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim()

if (import.meta.env.PROD && !configuredApiBaseUrl) {
  throw new Error(
    "VITE_API_BASE_URL must be configured for production builds.",
  )
}

const API_BASE_URL = (
  configuredApiBaseUrl || "http://127.0.0.1:8000"
).replace(/\/+$/, "")

export interface HealthResponse {
  status: string
  service: string
  version: string
}

export interface OwnerVerificationResponse {
  authenticated: boolean
  message: string
}

export type ApprovalStatus =
  | "pending"
  | "approved"
  | "rejected"
  | "cancelled"
  | "expired"

export interface Approval {
  request_id: string
  action_type: string
  source: string
  sensitivity: "routine" | "sensitive" | "high_impact" | "critical"
  payload: Record<string, unknown>
  payload_hash: string
  status: ApprovalStatus
  created_at: string
  expires_at: string
  decided_at: string | null
  decision_reason: string | null
  decision_actor: string | null
  execution_authorized: false
}

export interface ApprovalListResponse {
  approvals: Approval[]
  total: number
}

export interface ApprovalAuditEvent {
  event_id: string
  approval_id: string
  event_type: string
  actor: string
  occurred_at: string
  details: Record<string, unknown>
}

export type RelationshipType =
  | "inner_circle"
  | "family"
  | "professional"
  | "collaborator"
  | "friend"
  | "acquaintance"
  | "neighbour"
  | "new_contact"
  | "vip"
  | "restricted"
  | "no_contact"

export type ActivitySource = "all" | "approvals" | "whatsapp"

export interface ActivityEvent {
  event_id: string
  source: "approvals" | "whatsapp"
  event_type: string
  occurred_at: string
  recorded_at: string
  actor: string
  summary: string
  status: string | null
  reference_id: string | null
  execution_authorized: false
}

export interface ActivityListResponse {
  events: ActivityEvent[]
  total: number
  limit: number
  offset: number
}

export interface ActivityQuery {
  source: ActivitySource
  event_type?: string
  limit: number
  offset: number
}
export interface Contact {
  contact_id: string
  display_name: string
  phone_number: string
  relationship: RelationshipType
  owner_verified: boolean
  created_at: string
}

export interface ContactCreate {
  display_name: string
  phone_number: string
}

export interface ContactDecision {
  contact_id: string
  relationship: RelationshipType
  engagement_allowed: boolean
  automatic_response_allowed: boolean
  owner_review_required: boolean
  reason: string
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = "ApiError"
    this.status = status
  }
}

type UnauthorizedHandler = (
  rejectedToken: string,
  requestGeneration: number,
) => void

let unauthorizedHandler: UnauthorizedHandler | null = null
let apiSessionGeneration = 0

export function setApiSessionGeneration(generation: number): void {
  apiSessionGeneration = generation
}

export function setUnauthorizedHandler(
  handler: UnauthorizedHandler,
): () => void {
  unauthorizedHandler = handler

  return () => {
    if (unauthorizedHandler === handler) {
      unauthorizedHandler = null
    }
  }
}

async function request<T>(
  path: string,
  token?: string,
  options: RequestInit = {},
  requestConfig: { notifyUnauthorized?: boolean } = {},
): Promise<T> {
  const requestGeneration = apiSessionGeneration
  const headers = new Headers(options.headers)

  if (options.body !== undefined) {
    headers.set("Content-Type", "application/json")
  }

  if (token) {
    headers.set("X-COLE-OWNER-TOKEN", token)
  }

  let response: Response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
    })
  } catch {
    throw new ApiError(
      "Cannot reach the COLE AI backend. Check that the API server is running.",
      0,
    )
  }

  if (!response.ok) {
    let message = `Request failed (${response.status}).`

    try {
      const body: { detail?: string } = await response.json()

      if (body.detail) {
        message = body.detail
      }
    } catch {
      // Keep the HTTP status message if the response is not JSON.
    }

    if (
      response.status === 401 &&
      token &&
      requestConfig.notifyUnauthorized !== false
    ) {
      unauthorizedHandler?.(token, requestGeneration)
    }

    throw new ApiError(message, response.status)
  }

  return response.json() as Promise<T>
}

export const api = {
  health: () => request<HealthResponse>("/health"),

  verifyOwner: (token: string) =>
    request<OwnerVerificationResponse>(
      "/owner/verify",
      token,
      {},
      { notifyUnauthorized: false },
    ),

  approvals: async (token: string): Promise<ApprovalListResponse> => {
    const pageSize = 200

    const firstPage = await request<ApprovalListResponse>(
      `/approvals?limit=${pageSize}&offset=0`,
      token,
    )

    const allApprovals: Approval[] = [...firstPage.approvals]
    let offset = firstPage.approvals.length

    while (offset < firstPage.total) {
      const page = await request<ApprovalListResponse>(
        `/approvals?limit=${pageSize}&offset=${offset}`,
        token,
      )

      if (page.approvals.length === 0) {
        break
      }

      allApprovals.push(...page.approvals)
      offset += page.approvals.length
    }

    return {
      approvals: allApprovals,
      total: firstPage.total,
    }
  },

  approvalAudit: (token: string, requestId: string) =>
    request<ApprovalAuditEvent[]>(
      `/approvals/${encodeURIComponent(requestId)}/audit`,
      token,
    ),

  decideApproval: (
    token: string,
    requestId: string,
    decision: "approved" | "rejected",
    expectedPayloadHash: string,
    reason: string,
  ) =>
    request<Approval>(
      `/approvals/${encodeURIComponent(requestId)}/decision`,
      token,
      {
        method: "POST",
        body: JSON.stringify({
          decision,
          expected_payload_hash: expectedPayloadHash,
          reason: reason.trim() || null,
        }),
      },
    ),

  cancelApproval: (
    token: string,
    requestId: string,
    reason: string,
  ) =>
    request<Approval>(
      `/approvals/${encodeURIComponent(requestId)}/cancel`,
      token,
      {
        method: "POST",
        body: JSON.stringify({
          reason: reason.trim() || null,
        }),
      },
    ),

  activity: (token: string, query: ActivityQuery) => {
    const params = new URLSearchParams({
      source: query.source,
      limit: String(query.limit),
      offset: String(query.offset),
    })

    if (query.event_type) {
      params.set("event_type", query.event_type)
    }

    return request<ActivityListResponse>(
      `/activity?${params.toString()}`,
      token,
    )
  },
  contacts: (token: string) =>
    request<Contact[]>("/contacts", token),

  contact: (token: string, contactId: string) =>
    request<Contact>(
      `/contacts/${encodeURIComponent(contactId)}`,
      token,
    ),

  createContact: (token: string, data: ContactCreate) =>
    request<Contact>("/contacts", token, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  classifyContact: (
    token: string,
    contactId: string,
    relationship: RelationshipType,
  ) =>
    request<Contact>(
      `/contacts/${encodeURIComponent(contactId)}/classification`,
      token,
      {
        method: "PATCH",
        body: JSON.stringify({ relationship }),
      },
    ),

    contactDecision: (token: string, contactId: string) =>
    request<ContactDecision>(
      `/contacts/${encodeURIComponent(contactId)}/decision`,
      token,
    ),

  createDraft: (token: string, data: DraftCreate) =>
    request<DraftResponse>("/response-studio/drafts", token, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  drafts: (token: string, query: DraftListQuery) => {
    const params = new URLSearchParams({
      limit: String(query.limit),
      offset: String(query.offset),
    })

    if (query.status && query.status !== "all") {
      params.set("status", query.status)
    }

    if (query.contact_id) {
      params.set("contact_id", query.contact_id)
    }

    return request<DraftListResponse>(
      `/response-studio/drafts?${params.toString()}`,
      token,
    )
  },

  draft: (token: string, draftId: string) =>
    request<DraftResponse>(
      `/response-studio/drafts/${encodeURIComponent(draftId)}`,
      token,
    ),

  updateDraft: (token: string, draftId: string, draftText: string) =>
    request<DraftResponse>(
      `/response-studio/drafts/${encodeURIComponent(draftId)}`,
      token,
      {
        method: "PATCH",
        body: JSON.stringify({ draft_text: draftText }),
      },
    ),

  archiveDraft: (token: string, draftId: string) =>
    request<DraftResponse>(
      `/response-studio/drafts/${encodeURIComponent(draftId)}/archive`,
      token,
      { method: "POST" },
    ),

  draftAudit: (token: string, draftId: string) =>
    request<DraftAuditResponse>(
      `/response-studio/drafts/${encodeURIComponent(draftId)}/audit`,
      token,
    ),
  assessPriority: (
    token: string,
    data: PriorityAssessmentRequest,
  ) =>
    request<PriorityAssessment>(
      "/priorities/assessments",
      token,
      {
        method: "POST",
        body: JSON.stringify(data),
      },
    ),
}


export type PersonalityType =
  | "architect"
  | "companion"
  | "community"
  | "negotiator"
  | "banter"
  | "chaos"
  | "gatekeeper"

export type ResponseIntent =
  | "inform"
  | "advise"
  | "question"
  | "challenge"
  | "acknowledge"
  | "decline"

export type ResponseSensitivity =
  | "normal"
  | "personal"
  | "legal"
  | "financial"
  | "safety"
  | "security"

export type DraftStatus = "draft" | "review_required" | "archived"

export interface DraftCreate {
  contact_id: string
  personality: PersonalityType
  intent: ResponseIntent
  sensitivity: ResponseSensitivity
  objective: string
  owner_instruction: string | null
}

export interface DraftResponse {
  draft_id: string
  contact_id: string
  contact_name: string
  personality: PersonalityType
  intent: ResponseIntent
  sensitivity: ResponseSensitivity
  objective: string
  owner_instruction: string | null
  draft_text: string
  status: DraftStatus
  relationship: string
  owner_verified: boolean
  owner_review_required: boolean
  generation_method: string
  policy_version: string
  content_hash: string
  revision: number
  created_at: string
  updated_at: string
  archived_at: string | null
  automatic_response_allowed: false
  execution_authorized: false
}

export interface DraftListResponse {
  drafts: DraftResponse[]
  total: number
}

export interface DraftEventResponse {
  event_id: string
  draft_id: string | null
  event_type: string
  actor: string
  occurred_at: string
  revision: number | null
  content_hash: string | null
  character_count: number | null
  metadata: Record<string, unknown>
  execution_authorized: false
}

export interface DraftAuditResponse {
  draft_id: string
  events: DraftEventResponse[]
  total: number
  execution_authorized: false
}

export interface DraftListQuery {
  status?: DraftStatus | "all"
  contact_id?: string
  limit: number
  offset: number
}
export type PriorityLevel = "p0" | "p1" | "p2" | "p3"

export type SensitivityLevel =
  | "normal"
  | "personal"
  | "legal"
  | "financial"
  | "safety"
  | "security"

export interface PriorityAssessmentRequest {
  item_id: string
  summary: string
  urgency: number
  importance: number
  consequence: number
  deadline_at: string | null
  sensitivity: SensitivityLevel
  source_reliability: number
  evidence: string[]
  contact_id: string | null
}

export interface PriorityFactor {
  name: string
  value: number
  weight: number
  contribution: number
  explanation: string
}

export interface PriorityAssessment {
  assessment_id: string
  item_id: string
  summary: string
  priority: PriorityLevel
  score: number
  confidence: number
  confidence_explanation: string
  sensitivity: SensitivityLevel
  assessed_at: string
  deadline_status: string
  factors: PriorityFactor[]
  reasoning: string[]
  escalation_recommended: boolean
  escalation_reasons: string[]
  owner_review_required: boolean
  contact_id: string | null
  relationship: RelationshipType | null
  engagement_allowed: boolean | null
  automatic_response_allowed: boolean | null
  policy_version: string
}
