import { createAsyncThunk, createSlice } from '@reduxjs/toolkit'
import { TASK_STATUS } from '@/config/constants'
import { apiClient } from '@/lib/apiClient'

export const fetchDocuments = createAsyncThunk(
  'documents/fetchDocuments',
  async ({ status = '', search = '' } = {}, { rejectWithValue }) => {
    try {
      const params = {}
      if (status) params.status = status
      if (search) params.search = search
      const response = await apiClient.get('/documents', { params })
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to load documents.')
    }
  },
)

export const uploadDocument = createAsyncThunk(
  'documents/uploadDocument',
  async ({ file, parentDocId = null, onProgress = null }, { rejectWithValue }) => {
    try {
      const formData = new FormData()
      formData.append('file', file)
      if (parentDocId) {
        formData.append('parent_doc_id', parentDocId)
      }

      const response = await apiClient.post('/documents/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          if (onProgress && progressEvent.total) {
            const pct = Math.round((progressEvent.loaded * 100) / progressEvent.total)
            onProgress(pct)
          }
        },
      })
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Document upload failed.')
    }
  },
)

export const pollTaskStatus = createAsyncThunk(
  'documents/pollTaskStatus',
  async (taskId, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`/tasks/${taskId}`)
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to fetch task status.')
    }
  },
)

export const reingestDocument = createAsyncThunk(
  'documents/reingestDocument',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.post(`/documents/${documentId}/reingest`)
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to queue document re-ingestion.')
    }
  },
)

export const fetchDocumentDetail = createAsyncThunk(
  'documents/fetchDocumentDetail',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`/documents/${documentId}`)
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to load document details.')
    }
  },
)

export const fetchDocumentChunks = createAsyncThunk(
  'documents/fetchDocumentChunks',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`/documents/${documentId}/chunks`)
      return { documentId, chunks: response.data }
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to load document chunks.')
    }
  },
)

export const semanticSearchDocuments = createAsyncThunk(
  'documents/semanticSearchDocuments',
  async ({ query, limit = 6 }, { rejectWithValue }) => {
    try {
      const response = await apiClient.post('/documents/search', { query, limit })
      return response.data
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Semantic search failed.')
    }
  },
)

export const deleteDocument = createAsyncThunk(
  'documents/deleteDocument',
  async (documentId, { rejectWithValue }) => {
    try {
      await apiClient.delete(`/documents/${documentId}`)
      return documentId
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to delete document.')
    }
  },
)

export const downloadDocument = createAsyncThunk(
  'documents/downloadDocument',
  async (documentId, { rejectWithValue }) => {
    try {
      const response = await apiClient.get(`/documents/${documentId}/download`)
      const { download_url: downloadUrl, filename, storage_mode: storageMode } = response.data

      if (storageMode === 'r2' && downloadUrl) {
        window.open(downloadUrl, '_blank', 'noopener,noreferrer')
        return documentId
      }

      const rawResponse = await apiClient.get(`/documents/${documentId}/raw`, {
        responseType: 'blob',
      })
      const blobUrl = window.URL.createObjectURL(rawResponse.data)
      const link = document.createElement('a')
      link.href = blobUrl
      link.download = filename || 'document'
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.URL.revokeObjectURL(blobUrl)
      return documentId
    } catch (err) {
      return rejectWithValue(err.response?.data?.detail || 'Failed to download document.')
    }
  },
)

const initialState = {
  items: [],
  currentDocument: null,
  detailLoading: false,
  tasksByDocId: {},
  selectedChunksDocId: null,
  chunks: [],
  chunksLoading: false,
  searchHits: [],
  searching: false,
  status: 'idle',
  uploading: false,
  error: null,
}

const documentsSlice = createSlice({
  name: 'documents',
  initialState,
  reducers: {
    clearDocumentsError(state) {
      state.error = null
    },
    clearSelectedChunks(state) {
      state.selectedChunksDocId = null
      state.chunks = []
    },
    clearSearchHits(state) {
      state.searchHits = []
    },
    clearCurrentDocument(state) {
      state.currentDocument = null
      state.detailLoading = false
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchDocuments.pending, (state) => {
        state.status = 'loading'
        state.error = null
      })
      .addCase(fetchDocuments.fulfilled, (state, action) => {
        state.status = 'succeeded'
        state.items = action.payload || []
      })
      .addCase(fetchDocuments.rejected, (state, action) => {
        state.status = 'failed'
        state.error = action.payload
      })
      .addCase(uploadDocument.pending, (state) => {
        state.uploading = true
        state.error = null
      })
      .addCase(uploadDocument.fulfilled, (state, action) => {
        state.uploading = false
        const { document: doc, task } = action.payload
        state.items = [doc, ...state.items.filter((item) => item.id !== doc.id)]
        if (task) {
          state.tasksByDocId[doc.id] = task
        }
      })
      .addCase(uploadDocument.rejected, (state, action) => {
        state.uploading = false
        state.error = action.payload
      })
      .addCase(pollTaskStatus.fulfilled, (state, action) => {
        const task = action.payload
        state.tasksByDocId[task.document_id] = task
        const target = state.items.find((d) => d.id === task.document_id)
        if (target) {
          if (task.status === TASK_STATUS.RUNNING) target.status = 'processing'
          if (task.status === TASK_STATUS.COMPLETED) target.status = 'ready'
          if (task.status === TASK_STATUS.FAILED) target.status = 'failed'
        }
      })
      .addCase(reingestDocument.fulfilled, (state, action) => {
        const task = action.payload
        state.tasksByDocId[task.document_id] = task
        const target = state.items.find((d) => d.id === task.document_id)
        if (target) target.status = 'processing'
      })
      .addCase(fetchDocumentDetail.pending, (state) => {
        state.detailLoading = true
        state.error = null
      })
      .addCase(fetchDocumentDetail.fulfilled, (state, action) => {
        state.detailLoading = false
        state.currentDocument = action.payload?.document || null
        if (action.payload?.latest_task && action.payload?.document?.id) {
          state.tasksByDocId[action.payload.document.id] = action.payload.latest_task
        }
      })
      .addCase(fetchDocumentDetail.rejected, (state, action) => {
        state.detailLoading = false
        state.currentDocument = null
        state.error = action.payload
      })
      .addCase(fetchDocumentChunks.pending, (state, action) => {
        state.chunksLoading = true
        if (state.selectedChunksDocId !== action.meta.arg) {
          state.chunks = []
        }
      })
      .addCase(fetchDocumentChunks.fulfilled, (state, action) => {
        state.chunksLoading = false
        state.selectedChunksDocId = action.payload.documentId
        state.chunks = action.payload.chunks || []
      })
      .addCase(fetchDocumentChunks.rejected, (state, action) => {
        state.chunksLoading = false
        state.error = action.payload
      })
      .addCase(semanticSearchDocuments.pending, (state) => {
        state.searching = true
        state.error = null
      })
      .addCase(semanticSearchDocuments.fulfilled, (state, action) => {
        state.searching = false
        state.searchHits = action.payload || []
      })
      .addCase(semanticSearchDocuments.rejected, (state, action) => {
        state.searching = false
        state.error = action.payload
      })
      .addCase(deleteDocument.fulfilled, (state, action) => {
        state.items = state.items.filter((doc) => doc.id !== action.payload)
        delete state.tasksByDocId[action.payload]
        if (state.selectedChunksDocId === action.payload) {
          state.selectedChunksDocId = null
          state.chunks = []
        }
      })
      .addCase(deleteDocument.rejected, (state, action) => {
        state.error = action.payload
      })
  },
})

export const {
  clearCurrentDocument,
  clearDocumentsError,
  clearSearchHits,
  clearSelectedChunks,
} = documentsSlice.actions
export default documentsSlice.reducer
