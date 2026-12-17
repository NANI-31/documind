import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { apiClient } from '@/lib/apiClient'

export const fetchDocumentFindings = createAsyncThunk(
  'findings/fetchDocumentFindings',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`/documents/${documentId}/findings`)
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to load findings.')
    }
  },
)

export const extractDocumentFindings = createAsyncThunk(
  'findings/extractDocumentFindings',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.post(`/documents/${documentId}/extract`)
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Extraction failed.')
    }
  },
)

export const reviewFinding = createAsyncThunk(
  'findings/reviewFinding',
  async ({ findingId, reviewStatus, editedValue = null, reviewNotes = null }, { rejectWithValue }) => {
    try {
      const response = await apiClient.patch(`/findings/${findingId}/review`, {
        review_status: reviewStatus,
        edited_value: editedValue,
        review_notes: reviewNotes,
      })
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to save review.')
    }
  },
)

const initialState = {
  items: [],
  summary: '',
  warnings: [],
  loading: false,
  extracting: false,
  reviewing: false,
  error: null,
}

const findingsSlice = createSlice({
  name: 'findings',
  initialState,
  reducers: {
    clearFindingsState(state) {
      state.items = []
      state.summary = ''
      state.warnings = []
      state.error = null
    },
    setDocumentSummary(state, action) {
      state.summary = action.payload || ''
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchDocumentFindings.pending, (state) => {
        state.loading = true
        state.error = null
      })
      .addCase(fetchDocumentFindings.fulfilled, (state, action) => {
        state.loading = false
        state.items = action.payload || []
      })
      .addCase(fetchDocumentFindings.rejected, (state, action) => {
        state.loading = false
        state.error = action.payload
      })
      .addCase(extractDocumentFindings.pending, (state) => {
        state.extracting = true
        state.error = null
      })
      .addCase(extractDocumentFindings.fulfilled, (state, action) => {
        state.extracting = false
        state.items = action.payload?.findings || []
        state.summary = action.payload?.summary || ''
        state.warnings = action.payload?.warnings || []
      })
      .addCase(extractDocumentFindings.rejected, (state, action) => {
        state.extracting = false
        state.error = action.payload
      })
      .addCase(reviewFinding.pending, (state) => {
        state.reviewing = true
        state.error = null
      })
      .addCase(reviewFinding.fulfilled, (state, action) => {
        state.reviewing = false
        const updated = action.payload
        state.items = state.items.map((item) => (item.id === updated.id ? updated : item))
      })
      .addCase(reviewFinding.rejected, (state, action) => {
        state.reviewing = false
        state.error = action.payload
      })
  },
})

export const { clearFindingsState, setDocumentSummary } = findingsSlice.actions
export default findingsSlice.reducer
