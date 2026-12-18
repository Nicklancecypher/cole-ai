import { test, expect } from "@playwright/test"

const OWNER_TOKEN =
  "cole-ai-e2e-owner-token-2026-isolated-test-only"

const API_URL = "http://127.0.0.1:8000"

test.describe("COLE AI browser-to-backend integration", () => {
  test("loads the application and confirms backend availability", async ({
    page,
  }) => {
    await page.goto("/")

    await expect(
      page.getByRole("heading", { name: "Owner access" }),
    ).toBeVisible()

    await expect(
      page.getByText("API reachable"),
    ).toBeVisible()
  })

  test("rejects invalid owner credentials", async ({ page }) => {
    await page.goto("/")

    await page.getByLabel("Owner API token").fill(
      "invalid-e2e-owner-token",
    )

    await page.getByRole("button", {
      name: /authenticate/i,
    }).click()

    await expect(
      page.getByRole("alert"),
    ).toContainText(/invalid|credentials/i)

    await expect(
      page.getByRole("heading", {
        name: "Owner access",
      }),
    ).toBeVisible()

    await expect(
      page.getByRole("heading", {
        name: "Command overview",
      }),
    ).not.toBeVisible()
  })

  test("authenticates against the real backend and loads dashboard data", async ({
    page,
  }) => {
    const protectedRequests = []

    page.on("request", (request) => {
      if (
        request.url().includes("/approvals") ||
        request.url().includes("/contacts")
      ) {
        protectedRequests.push(request.url())
      }
    })

    await page.goto("/")

    await page.getByLabel("Owner API token").fill(OWNER_TOKEN)

    await page.getByRole("button", {
      name: /authenticate/i,
    }).click()

    await expect(
      page.getByRole("heading", {
        name: "Command overview",
      }),
    ).toBeVisible()

    await expect(
      page.getByText("Owner authenticated"),
    ).toBeVisible()

    await expect(
      page.getByText("COLE AI API · Version 0.1.0"),
    ).toBeVisible()

    await expect(
      page.getByText("No pending approvals"),
    ).toBeVisible()

    await expect.poll(() => protectedRequests.length).toBeGreaterThanOrEqual(2)
  })

  test("sign out clears the authenticated browser session", async ({
    page,
  }) => {
    await page.goto("/")

    await page.getByLabel("Owner API token").fill(OWNER_TOKEN)

    await page.getByRole("button", {
      name: /authenticate/i,
    }).click()

    await expect(
      page.getByRole("heading", {
        name: "Command overview",
      }),
    ).toBeVisible()

    await page.getByRole("button", {
      name: /sign out/i,
    }).click()

    await expect(
      page.getByRole("heading", {
        name: "Owner access",
      }),
    ).toBeVisible()

    await expect(
      page.getByLabel("Owner API token"),
    ).toHaveValue("")

    await expect(
      page.getByText("Owner authenticated"),
    ).not.toBeVisible()
  })
})

test.describe("COLE AI backend authentication boundaries", () => {
  test("health endpoint remains publicly accessible", async ({
    request,
  }) => {
    const response = await request.get(`${API_URL}/health`)

    expect(response.status()).toBe(200)

    const body = await response.json()

    expect(body.status).toBe("healthy")
    expect(body.service).toBe("COLE AI")
  })

  test("owner verification rejects missing credentials", async ({
    request,
  }) => {
    const response = await request.get(
      `${API_URL}/owner/verify`,
    )

    expect(response.status()).toBe(401)
  })

  test("owner verification rejects invalid credentials", async ({
    request,
  }) => {
    const response = await request.get(
      `${API_URL}/owner/verify`,
      {
        headers: {
          "X-COLE-OWNER-TOKEN": "invalid-e2e-token",
        },
      },
    )

    expect(response.status()).toBe(401)
  })

  test("owner verification accepts the isolated test credential", async ({
    request,
  }) => {
    const response = await request.get(
      `${API_URL}/owner/verify`,
      {
        headers: {
          "X-COLE-OWNER-TOKEN": OWNER_TOKEN,
        },
      },
    )

    expect(response.status()).toBe(200)

    const body = await response.json()

    expect(body.authenticated).toBe(true)
  })

  test("protected contacts endpoint rejects unauthenticated access", async ({
    request,
  }) => {
    const response = await request.get(
      `${API_URL}/contacts`,
    )

    expect(response.status()).toBe(401)
  })
})
