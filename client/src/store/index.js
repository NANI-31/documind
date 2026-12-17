import { configureStore } from '@reduxjs/toolkit'
import authReducer from '@/store/slices/authSlice'
import documentsReducer from '@/store/slices/documentsSlice'
import findingsReducer from '@/store/slices/findingsSlice'
import qaReducer from '@/store/slices/qaSlice'

export const store = configureStore({
  reducer: {
    auth: authReducer,
    documents: documentsReducer,
    findings: findingsReducer,
    qa: qaReducer,
  },
})
