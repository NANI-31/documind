import { useEffect } from 'react'
import { useDispatch, useSelector } from 'react-redux'
import { TASK_STATUS } from '@/config/constants'
import { fetchDocuments, pollTaskStatus } from '@/store/slices/documentsSlice'

export function useTaskPolling(intervalMs = 2000) {
  const dispatch = useDispatch()
  const tasksByDocId = useSelector((state) => state.documents.tasksByDocId)

  const activeTaskIds = Object.values(tasksByDocId)
    .filter(
      (task) => task.status === TASK_STATUS.QUEUED || task.status === TASK_STATUS.RUNNING,
    )
    .map((task) => task.id)

  const activeKey = activeTaskIds.join(',')

  useEffect(() => {
    if (!activeKey) return undefined
    const ids = activeKey.split(',')

    const timer = window.setInterval(async () => {
      for (const taskId of ids) {
        const res = await dispatch(pollTaskStatus(taskId))
        const status = res.payload?.status
        if (status === TASK_STATUS.COMPLETED || status === TASK_STATUS.FAILED) {
          dispatch(fetchDocuments())
        }
      }
    }, intervalMs)

    return () => window.clearInterval(timer)
  }, [activeKey, dispatch, intervalMs])
}
