import { request } from '@/api/client'
import type { CreateFeedbackInput, Feedback, FeedbackPayload } from '@/types/chat'

export async function createFeedback(
  messageUuid: string,
  input: CreateFeedbackInput,
): Promise<Feedback> {
  const payload = await request<FeedbackPayload>(
    `/messages/${encodeURIComponent(messageUuid)}/feedback`,
    {
      method: 'POST',
      body: JSON.stringify(input),
    },
  )
  return payload.feedback
}
