import { useCallback, useRef } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { streamSsePost } from '@/lib/sseClient'
import {
  appendStreamToken,
  attachStreamCitations,
  failStreamTurn,
  fetchConversations,
  finishStreamTurn,
  setStreamMeta,
  startStreamTurn,
} from '@/store/slices/qaSlice'

export function useRagStream(documentId = null) {
  const dispatch = useDispatch()
  const { activeConversationId, isStreaming } = useSelector((state) => state.qa)
  const abortRef = useRef(null)

  const stopStreaming = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort()
      abortRef.current = null
    }
    dispatch(finishStreamTurn({}))
  }, [dispatch])

  const sendQuestion = useCallback(
    async (question) => {
      const trimmed = String(question || '').trim()
      if (!trimmed || isStreaming) return

      const controller = new AbortController()
      abortRef.current = controller
      dispatch(startStreamTurn({ question: trimmed }))

      try {
        await streamSsePost(
          '/qa/stream',
          {
            query: trimmed,
            document_ids: documentId ? [documentId] : null,
            conversation_id: activeConversationId,
            top_k: 5,
            lambda_mult: 0.65,
          },
          {
            signal: controller.signal,
            onEvent: (eventName, data) => {
              if (eventName === 'meta') {
                dispatch(setStreamMeta(data))
              } else if (eventName === 'citations') {
                dispatch(attachStreamCitations(data))
              } else if (eventName === 'token') {
                dispatch(appendStreamToken(data?.token || ''))
              } else if (eventName === 'error') {
                dispatch(failStreamTurn(data?.detail || 'LLM stream error.'))
              } else if (eventName === 'done') {
                dispatch(finishStreamTurn(data))
                dispatch(fetchConversations(documentId || ''))
              }
            },
          },
        )
      } catch (err) {
        if (err.name !== 'AbortError') {
          dispatch(failStreamTurn(err.message))
        }
      } finally {
        abortRef.current = null
      }
    },
    [activeConversationId, dispatch, documentId, isStreaming],
  )

  return { sendQuestion, stopStreaming, isStreaming }
}
