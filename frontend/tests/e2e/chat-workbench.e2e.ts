import { expect, test, type Page, type Route } from '@playwright/test'

const apiBase = 'http://127.0.0.1:5173'
const now = '2026-07-18T04:00:00.000Z'

const citation = {
  citation_id: 'S1',
  document_uuid: 'doc-1',
  chunk_uuid: 'chunk-1',
  original_filename: 'refund-policy.md',
  chunk_index: 0,
  vector_id: 'vec-1',
  page_number: 2,
  section_title: 'Refund window',
  rank: 1,
  score: 0.91,
}

function envelope(data: unknown) {
  return {
    success: true,
    code: 'OK',
    message: 'OK',
    data,
    trace_id: null,
  }
}

function session(uuid: string, title: string, messageCount = 0) {
  return {
    uuid,
    title,
    channel: 'web',
    status: 'active',
    message_count: messageCount,
    last_message_at: messageCount > 0 ? now : null,
    created_at: now,
    updated_at: now,
  }
}

function message(uuid: string, role: 'user' | 'assistant', content: string) {
  return {
    uuid,
    role,
    content,
    user_uuid: role === 'user' ? 'user-1' : null,
    parent_message_uuid: null,
    model_name: role === 'assistant' ? 'gpt-test' : null,
    prompt_tokens: role === 'assistant' ? 18 : 0,
    completion_tokens: role === 'assistant' ? 24 : 0,
    latency_ms: role === 'assistant' ? 320 : null,
    finish_reason: role === 'assistant' ? 'stop' : null,
    citations: role === 'assistant' ? [citation] : null,
    created_at: now,
  }
}

function sseBlock(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
}

async function fulfillJson(route: Route, data: unknown, status = 200): Promise<void> {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body: JSON.stringify(data),
  })
}

async function fulfillSse(route: Route, blocks: string[]): Promise<void> {
  await route.fulfill({
    status: 200,
    contentType: 'text/event-stream',
    body: blocks.join(''),
  })
}

async function installMockApi(page: Page): Promise<{ streamRequests: string[]; feedbackRequests: unknown[] }> {
  const streamRequests: string[] = []
  const feedbackRequests: unknown[] = []
  const seededSession = session('session-1', 'Billing support', 2)
  const createdSession = session('session-2', 'New conversation', 0)
  const persistedMessages = [
    message('user-seeded-1', 'user', 'Can I get a refund?'),
    message('assistant-seeded-1', 'assistant', 'Refunds are available within 30 days.'),
  ]
  let streamedMessages: ReturnType<typeof message>[] = []
  let streamedSession: typeof createdSession = createdSession

  await page.route(`${apiBase}/auth/login`, async (route) => {
    await fulfillJson(route, envelope({
      access_token: 'test-token',
      token_type: 'bearer',
      expires_in: 3600,
      user: {
        uuid: 'user-1',
        email: 'agent@example.com',
        full_name: 'Support Agent',
        role: 'agent',
        status: 'active',
        last_login_at: now,
        created_at: now,
      },
    }))
  })

  await page.route(`${apiBase}/auth/logout`, async (route) => {
    await fulfillJson(route, envelope({ revoked: true, message: 'Signed out.' }))
  })

  await page.route(`${apiBase}/sessions?*`, async (route) => {
    await fulfillJson(route, envelope({
      sessions: [seededSession],
      total: 1,
      limit: 100,
      offset: 0,
    }))
  })

  await page.route(`${apiBase}/sessions`, async (route) => {
    if (route.request().method() === 'POST') {
      await fulfillJson(route, envelope({ session: createdSession }))
      return
    }
    await fulfillJson(route, envelope({
      sessions: [seededSession],
      total: 1,
      limit: 100,
      offset: 0,
    }))
  })

  await page.route(`${apiBase}/sessions/session-1`, async (route) => {
    await fulfillJson(route, envelope({ session: seededSession, messages: persistedMessages }))
  })

  await page.route(`${apiBase}/sessions/session-2`, async (route) => {
    await fulfillJson(route, envelope({ session: streamedSession, messages: streamedMessages }))
  })

  await page.route(`${apiBase}/sessions/session-2/chat/stream`, async (route) => {
    const body = route.request().postDataJSON() as { content: string }
    streamRequests.push(body.content)
    const requestCount = streamRequests.filter((item) => item === body.content).length
    if (body.content.includes('stop') && requestCount === 1) {
      await new Promise((resolve) => setTimeout(resolve, 1000))
      await route.abort('failed')
      return
    }
    streamedMessages = [
      message('user-streamed-1', 'user', body.content),
      message('assistant-streamed-1', 'assistant', 'You can request a refund within 30 days.'),
    ]
    streamedSession = session('session-2', 'New conversation', streamedMessages.length)
    await fulfillSse(route, [
      sseBlock('metadata', {
        retry: 1500,
        user_message_uuid: 'user-streamed-1',
        model_name: 'gpt-test',
        citations: [citation],
        retrieval_snapshot: {
          query: body.content,
          top_k: 4,
          similarity_threshold: 0.72,
          candidates_considered: 8,
          returned_count: 1,
          embedding_model: 'embedding-test',
          vector_collection: 'kb-test',
        },
      }),
      sseBlock('delta', { content: 'You can request a refund ' }),
      sseBlock('delta', { content: 'within 30 days.' }),
      sseBlock('heartbeat', { interval_seconds: 10 }),
      sseBlock('done', {
        assistant_message_uuid: 'assistant-streamed-1',
        model_name: 'gpt-test',
        prompt_tokens: 18,
        completion_tokens: 24,
        finish_reason: 'stop',
        citations: [citation],
        retrieval_snapshot: {
          query: body.content,
          top_k: 4,
          similarity_threshold: 0.72,
          candidates_considered: 8,
          returned_count: 1,
          embedding_model: 'embedding-test',
          vector_collection: 'kb-test',
        },
      }),
    ])
  })

  await page.route(`${apiBase}/messages/assistant-streamed-1/feedback`, async (route) => {
    feedbackRequests.push(route.request().postDataJSON())
    await fulfillJson(route, envelope({
      feedback: {
        uuid: 'feedback-1',
        message_uuid: 'assistant-streamed-1',
        rating: 5,
        category: 'helpful',
        comment: 'Clear answer',
        citation_id: null,
        citation_snapshot: null,
        created_at: now,
      },
    }))
  })

  return { streamRequests, feedbackRequests }
}

async function signIn(page: Page): Promise<void> {
  await page.goto('/login')
  await page.getByLabel('Email').fill('agent@example.com')
  await page.getByLabel('Password').fill('correct-password')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page).toHaveURL(/\/chat$/)
}

test('covers login, session creation, streaming answer, citations, feedback, and logout', async ({ page }) => {
  const api = await installMockApi(page)

  await signIn(page)
  await expect(page.getByRole('heading', { name: 'Billing support' })).toBeVisible()

  await page.getByRole('button', { name: 'New conversation' }).click()
  await expect(page.getByText('No messages yet.')).toBeVisible()

  await page.getByRole('textbox', { name: 'Message' }).fill('How do refunds work?')
  await page.getByRole('button', { name: 'Send message' }).click()

  await expect(page.getByText('You can request a refund within 30 days.', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Source S1' }).click()
  await expect(page.getByTestId('citation-panel')).toContainText('refund-policy.md')
  await expect(page.getByTestId('citation-panel')).toContainText('Refund window')

  await page.getByLabel('Comment').fill('Clear answer')
  await page.getByRole('button', { name: 'Submit feedback' }).click()
  await expect(page.getByRole('button', { name: 'Feedback sent' })).toBeVisible()

  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.evaluate(() => localStorage.getItem('acs.auth'))).resolves.toBeNull()
  expect(api.streamRequests).toEqual(['How do refunds work?'])
  expect(api.feedbackRequests).toEqual([
    {
      rating: 5,
      category: 'helpful',
      comment: 'Clear answer',
      citation_id: null,
    },
  ])
})

test('covers stopping an in-flight answer and retrying the interrupted question', async ({ page }) => {
  const api = await installMockApi(page)

  await signIn(page)
  await page.getByRole('button', { name: 'New conversation' }).click()

  await page.getByRole('textbox', { name: 'Message' }).fill('Please stop this answer')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByRole('button', { name: 'Stop response' })).toBeVisible()
  await page.waitForTimeout(100)
  await page.getByRole('button', { name: 'Stop response' }).click()
  await expect(page.getByText('Stopped', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Retry' })).toBeVisible()

  await page.getByRole('button', { name: 'Retry' }).click()
  await expect(page.getByText('You can request a refund within 30 days.', { exact: true })).toBeVisible()
  expect(api.streamRequests).toEqual(['Please stop this answer', 'Please stop this answer'])
})
