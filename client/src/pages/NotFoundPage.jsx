import { FileQuestion } from 'lucide-react'
import { Link } from 'react-router'
import { Card } from '@/components/ui/Card'

export default function NotFoundPage() {
  return (
    <Card className="mx-auto max-w-md text-center">
      <FileQuestion className="mx-auto h-10 w-10 text-accent" />
      <h1 className="mt-4 text-2xl font-bold text-ink">Page not found</h1>
      <p className="mt-2 text-sm text-ink-muted">
        The workspace route you requested does not exist or has moved.
      </p>
      <div className="mt-5 flex justify-center gap-3">
        <Link
          to="/dashboard"
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white transition hover:bg-accent-strong"
        >
          Dashboard
        </Link>
        <Link
          to="/documents"
          className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-ink-muted transition hover:text-ink"
        >
          Document Library
        </Link>
      </div>
    </Card>
  )
}
