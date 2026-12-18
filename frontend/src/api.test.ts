import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import {
  api,
  ApiError,
  setApiSessionGeneration,
  setUnauthorizedHandler,
} from "./api"

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
    },
  })
}

describe("COLE AI API client", () => {
  let fetchMock: ReturnType<typeof vi.fn>
  let unauthorizedHandler: ReturnType<typeof vi.fn>
  let unregisterUnauthorizedHandler: (() => void) | undefined

  beforeEach(() => {
    fetchMock = vi.fn()
    vi.stubGlobal("fetch", fetchMock)

    unauthorizedHandler = vi.fn()

    unregisterUnauthorizedHandler = setUnauthorizedHandler(
      unauthorizedHandler as (
        rejectedToken: string,
        requestGeneration: number,
      ) => void,
    )

    setApiSessionGeneration(0)
  })

  afterEach(() => {
    unregisterUnauthorizedHandler?.()
    unregisterUnauthorizedHandler = undefined
    vi.unstubAllGlobals()
  })

  it("attaches the owner token to protected API requests", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse([]))

    await api.contacts("owner-secret-token")

    const [, options] = fetchMock.mock.calls[0] as [
      string,
      RequestInit,
    ]

    const headers = new Headers(options.headers)

    expect(headers.get("X-COLE-OWNER-TOKEN")).toBe(
      "owner-secret-token",
    )
  })

  it("does not attach an owner token to public health requests", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        status: "ok",
        service: "COLE AI",
        version: "0.1.0",
      }),
    )

    await api.health()

    const [, options] = fetchMock.mock.calls[0] as [
      string,
      RequestInit,
    ]

    const headers = new Headers(options.headers)

    expect(headers.has("X-COLE-OWNER-TOKEN")).toBe(false)
  })

  it("notifies the unauthorized handler when a protected request receives 401", async () => {
    setApiSessionGeneration(12)

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: "Owner authentication required." },
        401,
      ),
    )

    await expect(
      api.contacts("owner-secret-token"),
    ).rejects.toMatchObject({
      name: "ApiError",
      message: "Owner authentication required.",
      status: 401,
    })

    expect(unauthorizedHandler).toHaveBeenCalledWith(
      "owner-secret-token",
      12,
    )
  })

  it("does not invalidate an existing session when owner verification fails", async () => {
    setApiSessionGeneration(15)

    fetchMock.mockResolvedValueOnce(
      jsonResponse(
        { detail: "Invalid owner token." },
        401,
      ),
    )

    await expect(
      api.verifyOwner("invalid-login-token"),
    ).rejects.toMatchObject({
      status: 401,
    })

    expect(unauthorizedHandler).not.toHaveBeenCalled()
  })

  it("preserves the request generation when a 401 arrives late", async () => {
    let resolveResponse!: (response: Response) => void

    fetchMock.mockReturnValueOnce(
      new Promise<Response>((resolve) => {
        resolveResponse = resolve
      }),
    )

    setApiSessionGeneration(20)

    const pendingRequest = api.contacts("old-owner-token")

    setApiSessionGeneration(21)

    resolveResponse(
      jsonResponse(
        { detail: "Session expired." },
        401,
      ),
    )

    await expect(pendingRequest).rejects.toBeInstanceOf(ApiError)

    expect(unauthorizedHandler).toHaveBeenCalledWith(
      "old-owner-token",
      20,
    )
  })

  it("converts network failures into an ApiError with status zero", async () => {
    fetchMock.mockRejectedValueOnce(
      new TypeError("Network unavailable"),
    )

    await expect(
      api.contacts("owner-secret-token"),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 0,
      message:
        "Cannot reach the COLE AI backend. Check that the API server is running.",
    })

    expect(unauthorizedHandler).not.toHaveBeenCalled()
  })

  it("preserves HTTP error status when the response body is not JSON", async () => {
    fetchMock.mockResolvedValueOnce(
      new Response("Internal Server Error", {
        status: 500,
      }),
    )

    await expect(
      api.contacts("owner-secret-token"),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
      message: "Request failed (500).",
    })
  })
})