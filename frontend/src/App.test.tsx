import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react"
import App from "./App"

const mocks = vi.hoisted(() => ({
  health: vi.fn(),
  verifyOwner: vi.fn(),
  approvals: vi.fn(),
  contacts: vi.fn(),
  setApiSessionGeneration: vi.fn(),
  setUnauthorizedHandler: vi.fn(),
  unauthorizedHandler: null as
    | ((token: string, generation: number) => void)
    | null,
}))

vi.mock("./api", () => ({
  api: {
    health: mocks.health,
    verifyOwner: mocks.verifyOwner,
    approvals: mocks.approvals,
    contacts: mocks.contacts,
  },
  setApiSessionGeneration: mocks.setApiSessionGeneration,
  setUnauthorizedHandler: (handler: typeof mocks.unauthorizedHandler) => {
    mocks.unauthorizedHandler = handler
    return () => {
      mocks.unauthorizedHandler = null
    }
  },
}))

function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason?: unknown) => void

  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise
    reject = rejectPromise
  })

  return { promise, resolve, reject }
}

function enterToken(token: string) {
  fireEvent.change(screen.getByLabelText("Owner API token"), {
    target: { value: token },
  })

  fireEvent.click(
    screen.getByRole("button", { name: /authenticate/i }),
  )
}

function approvalResponse(total: number) {
  return {
    approvals: [],
    total,
  }
}

function contactResponse() {
  return []
}

describe("COLE AI owner session integration", () => {
  beforeEach(() => {
    mocks.health.mockResolvedValue({
      status: "ok",
      service: "COLE AI",
      version: "0.1.0",
    })

    mocks.verifyOwner.mockResolvedValue({
      authenticated: true,
      message: "Owner authenticated",
    })

    mocks.approvals.mockResolvedValue(approvalResponse(0))
    mocks.contacts.mockResolvedValue(contactResponse())

    mocks.unauthorizedHandler = null
  })

  afterEach(() => {
    cleanup()
    vi.clearAllMocks()
  })

  it("authenticates an owner and opens the control centre", async () => {
    render(<App />)

    enterToken("valid-owner-token")

    expect(
      await screen.findByRole("heading", {
        name: "Command overview",
      }),
    ).toBeInTheDocument()

    expect(mocks.verifyOwner).toHaveBeenCalledWith(
      "valid-owner-token",
    )

    expect(mocks.approvals).toHaveBeenCalledWith(
      "valid-owner-token",
    )

    expect(mocks.contacts).toHaveBeenCalledWith(
      "valid-owner-token",
    )

    expect(
      screen.getByText("Owner authenticated"),
    ).toBeInTheDocument()
  })

  it("rejects an invalid owner token without opening the control centre", async () => {
    mocks.verifyOwner.mockRejectedValueOnce(
      new Error("Invalid owner token"),
    )

    render(<App />)

    enterToken("invalid-owner-token")

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid owner token",
    )

    expect(
      screen.queryByRole("heading", {
        name: "Command overview",
      }),
    ).not.toBeInTheDocument()

    expect(mocks.approvals).not.toHaveBeenCalled()
    expect(mocks.contacts).not.toHaveBeenCalled()
  })

  it("clears the authenticated session when the owner signs out", async () => {
    render(<App />)

    enterToken("valid-owner-token")

    expect(
      await screen.findByRole("button", {
        name: /sign out/i,
      }),
    ).toBeInTheDocument()

    fireEvent.click(
      screen.getByRole("button", {
        name: /sign out/i,
      }),
    )

    expect(
      screen.getByRole("heading", {
        name: "Owner access",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByLabelText("Owner API token"),
    ).toHaveValue("")

    expect(
      screen.queryByText("Owner authenticated"),
    ).not.toBeInTheDocument()
  })

  it("invalidates the active session when its authenticated request receives a 401", async () => {
    render(<App />)

    enterToken("valid-owner-token")

    expect(
      await screen.findByRole("button", {
        name: /sign out/i,
      }),
    ).toBeInTheDocument()

    const generation = mocks.setApiSessionGeneration.mock.calls.at(-1)?.[0]

    expect(mocks.unauthorizedHandler).toBeTypeOf("function")

    mocks.unauthorizedHandler?.(
      "valid-owner-token",
      generation,
    )

    expect(
      await screen.findByRole("heading", {
        name: "Owner access",
      }),
    ).toBeInTheDocument()

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Your owner session is no longer valid.",
    )
  })

  it("ignores a delayed 401 belonging to an older session", async () => {
    render(<App />)

    enterToken("first-owner-token")

    expect(
      await screen.findByRole("button", {
        name: /sign out/i,
      }),
    ).toBeInTheDocument()

    const oldGeneration =
      mocks.setApiSessionGeneration.mock.calls.at(-1)?.[0]

    fireEvent.click(
      screen.getByRole("button", {
        name: /sign out/i,
      }),
    )

    enterToken("second-owner-token")

    expect(
      await screen.findByRole("button", {
        name: /sign out/i,
      }),
    ).toBeInTheDocument()

    mocks.unauthorizedHandler?.(
      "first-owner-token",
      oldGeneration,
    )

    expect(
      screen.getByRole("heading", {
        name: "Command overview",
      }),
    ).toBeInTheDocument()

    expect(
      screen.getByText("Owner authenticated"),
    ).toBeInTheDocument()
  })

  it("prevents an older dashboard response from overwriting newer session data", async () => {
    const oldApprovals = deferred<ReturnType<typeof approvalResponse>>()
    const oldContacts = deferred<ReturnType<typeof contactResponse>>()

    const newApprovals = deferred<ReturnType<typeof approvalResponse>>()
    const newContacts = deferred<ReturnType<typeof contactResponse>>()

    mocks.approvals
      .mockReturnValueOnce(oldApprovals.promise)
      .mockReturnValueOnce(newApprovals.promise)

    mocks.contacts
      .mockReturnValueOnce(oldContacts.promise)
      .mockReturnValueOnce(newContacts.promise)

    render(<App />)

    enterToken("first-owner-token")

    await waitFor(() => {
      expect(mocks.approvals).toHaveBeenCalledTimes(1)
    })

    fireEvent.click(
      screen.getByRole("button", {
        name: /sign out/i,
      }),
    )

    enterToken("second-owner-token")

    await waitFor(() => {
      expect(mocks.approvals).toHaveBeenCalledTimes(2)
    })

    newApprovals.resolve(approvalResponse(42))
    newContacts.resolve(contactResponse())

    await waitFor(() => {
      expect(
        screen.getByText("42"),
      ).toBeInTheDocument()
    })

    oldApprovals.resolve(approvalResponse(7))
    oldContacts.resolve(contactResponse())

    await waitFor(() => {
      expect(screen.getByText("42")).toBeInTheDocument()
    })

    expect(screen.queryByText("7")).not.toBeInTheDocument()
  })
})
