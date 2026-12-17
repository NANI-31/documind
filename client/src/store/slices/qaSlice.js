import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { apiClient } from '@/lib/apiClient'

export const fetchConversations = createAsyncThunk(
  'qa/fetchConversations',
  async (documentId = '', { rejectWithValue }) => {
    try {
      const params = documentId ? { document_id: documentId } : {}
      const response = await apiClient.get('/conversations', { params })
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to load conversations.')
    }
  },
)

export const deleteConversation = createAsyncThunk(
  'qa/deleteConversation',
  async (conversationId, { rejectWithValue }) => {
    try {
      await apiClient.delete(`/conversations/${conversationId}`)
      return conversationId
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to delete conversation.')
    }
  },
)

const initialState = {
  conversations: [],
  activeConversationId: null,
  messages: [],
  isStreaming: false,
  error: null,
}

const qaSlice = createSlice({
  name: 'qa',
  initialState,
  reducers: {
    resetActiveChat(state) {
      state.activeConversationId = null
      state.messages = []
      state.error = null
    },
    selectConversation(state, action) {
      const conv = action.payload
      if (!conv) return
      state.activeConversationId = conv.id
      state.messages = conv.messages || []
      state.error = null
    },
    startStreamTurn(state, action) {
      const { question } = action.payload
      const nowIso = new Date().toISOString()
      state.isStreaming = true
      state.error = null
      state.messages.push(
        {
          id: `u-${Date.now()}`,
          role: 'user',
          content: question,
          citations: [],
          retrieval_trace: null,
          created_at: nowIso,
        },
        {
          id: `a-${Date.now() + 1}`,
          role: 'assistant',
          content: '',
          citations: [],
          retrieval_trace: null,
          created_at: nowIso,
        },
      )
    },
    setStreamMeta(state, action) {
      const { conversation_id: conversationId, retrieval_trace: trace } = action.payload || {}
      if (conversationId) state.activeConversationId = conversationId
      const last = state.messages[state.messages.length - 1]
      if (last && last.role === 'assistant' && trace) {
        last.retrieval_trace = trace
      }
    },
    attachStreamCitations(state, action) {
      const last = state.messages[state.messages.length - 1]
      if (last && last.role === 'assistant') {
        last.citations = action.payload || []
      }
    },
    appendStreamToken(state, action) {
      const last = state.messages[state.messages.length - 1]
      if (last && last.role === 'assistant') {
        last.content += action.payload || ''
      }
    },
    finishStreamTurn(state, action) {
      state.isStreaming = false
      const { conversation_id: conversationId, retrieval_trace: trace } = action.payload || {}
      if (conversationId) state.activeConversationId = conversationId
      const last = state.messages[state.messages.length - 1]
      if (last && last.role === 'assistant' && trace) {
        last.retrieval_trace = trace
      }
    },
    failStreamTurn(state, action) {
      state.isStreaming = false
      state.error = action.payload || 'Streaming failed.'
      const last = state.messages[state.messages.length - 1]
      if (last && last.role === 'assistant' && !last.content) {
        last.content = 'Unable to complete response. Please retry.'
      }
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchConversations.fulfilled, (state, action) => {
        state.conversations = action.payload || []
      })
      .addCase(deleteConversation.fulfilled, (state, action) => {
        state.conversations = state.conversations.filter((c) => c.id !== action.payload)
        if (state.activeConversationId === action.payload) {
          state.activeConversationId = null
          state.messages = []
        }
      })
  },
})

export const {
  resetActiveChat,
  selectConversation,
  startStreamTurn,
  setStreamMeta,
  attachStreamCitations,
  appendStreamToken,
  finishStreamTurn,
  failStreamTurn,
} = qaSlice.actions
export default qaSlice.reducer
