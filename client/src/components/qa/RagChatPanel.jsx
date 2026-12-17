import { Activity, ArrowUp, Bot, ShieldAlert, Square } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useSelector } from 'react-redux'
import { RetrievedChunkCard } from '@/components/qa/RetrievedChunkCard'
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from '@/components/ui/Accordion'
import { Button } from '@/components/ui/Button'
import { Tooltip } from '@/components/ui/Tooltip'
import { useRagStream } from '@/hooks/useRagStream'

const PRESET_QUESTIONS = [
  'What is the termination notice period?',
  'Summarize payment terms, fees, and liability cap.',
  'What SLA uptime and governing law apply?',
]

function renderInlineMarkdown(text, citations = [], onSelectCitation) {
  const tokenRegex = /(\*\*[^*]+\*\*|`[^`]+`|\[Page\s+\d+\])/gi
  const parts = text.split(tokenRegex)

  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      )
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={idx}
          className="rounded border border-slate-200 bg-surface px-1.5 py-0.5 font-mono text-xs text-accent"
        >
          {part.slice(1, -1)}
        </code>
      )
    }
    const pageMatch = part.match(/^\[Page\s+(\d+)\]$/i)
    if (pageMatch) {
      const pageNum = Number(pageMatch[1])
      const matchedCitation = citations.find((c) => Number(c.page_number) === pageNum)
      if (matchedCitation && onSelectCitation) {
        return (
          <button
            key={idx}
            type="button"
            onClick={() => onSelectCitation(matchedCitation)}
            className="mx-0.5 inline-flex cursor-pointer items-center rounded border border-blue-200 bg-blue-50 px-1.5 py-0.5 font-mono text-xs font-semibold text-accent hover:bg-blue-100"
          >
            {part}
          </button>
        )
      }
      return (
        <span key={idx} className="font-mono font-semibold text-accent">
          {part}
        </span>
      )
    }
    return part
  })
}

function FormattedAnswer({ content, citations, onSelectCitation }) {
  const lines = content.split('\n')

  return (
    <div className="space-y-1.5 leading-relaxed">
      {lines.map((line, idx) => {
        const trimmed = line.trim()
        if (!trimmed) {
          return <div key={idx} className="h-1" />
        }
        const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/)
        if (bulletMatch) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-accent" />
              <span>{renderInlineMarkdown(bulletMatch[1], citations, onSelectCitation)}</span>
            </div>
          )
        }
        const numMatch = trimmed.match(/^(\d+\.)\s+(.+)$/)
        if (numMatch) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="font-mono text-xs font-semibold text-accent">{numMatch[1]}</span>
              <span>{renderInlineMarkdown(numMatch[2], citations, onSelectCitation)}</span>
            </div>
          )
        }
        return <p key={idx}>{renderInlineMarkdown(trimmed, citations, onSelectCitation)}</p>
      })}
    </div>
  )
}

export function RagChatPanel({ documentId, activeChunkId, onSelectCitation }) {
  const { messages, error } = useSelector((state) => state.qa)
  const { sendQuestion, stopStreaming, isStreaming } = useRagStream(documentId)
  const [input, setInput] = useState('')
  const scrollRef = useRef(null)
  const shouldStickToBottomRef = useRef(true)

  const handleScroll = () => {
    const el = scrollRef.current
    if (!el) return
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight
    shouldStickToBottomRef.current = distanceFromBottom < 96
  }

  useEffect(() => {
    const el = scrollRef.current
    if (el && shouldStickToBottomRef.current) {
      el.scrollTop = el.scrollHeight
    }
  }, [messages])

  const submit = (text) => {
    const q = String(text || '').trim()
    if (!q || isStreaming) return
    shouldStickToBottomRef.current = true
    setInput('')
    sendQuestion(q)
  }

  return (
    <div className="flex min-h-[460px] flex-col rounded-xl border border-slate-200 bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] lg:h-[calc(100vh-14rem)]">
      <div className="flex items-center justify-between border-b border-slate-200 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-50 text-accent">
            <Bot className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base font-semibold text-ink">Grounded Document Q&amp;A (MMR + SSE)</h2>
            <p className="text-xs text-ink-muted">
              Tenant pre-filtered · XML evidence isolation · Click citations to jump to chunk
            </p>
          </div>
        </div>
      </div>

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className="custom-scrollbar stable-scrollbar flex-1 space-y-4 overflow-y-auto py-4 pr-1.5"
      >
        {!messages.length ? (
          <div className="flex h-full flex-col justify-between gap-4">
            <div className="rounded-lg border border-slate-200 bg-canvas p-4 text-sm leading-relaxed text-ink-muted">
              Ask a question scoped strictly to this document. Answers cite exact{' '}
              <span className="font-mono font-semibold text-accent">[Page N]</span> snippets and
              refuse when similarity drops below threshold.
            </div>

            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Suggested Prompts
              </p>
              <div className="flex flex-wrap gap-2">
                {PRESET_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    disabled={isStreaming}
                    onClick={() => submit(q)}
                    className="cursor-pointer rounded-lg border border-slate-200 bg-canvas px-3 py-1.5 text-sm font-medium text-ink-muted transition hover:border-blue-300 hover:bg-blue-50/60 hover:text-accent disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          messages.map((msg, idx) => {
            const msgKey = msg.id || `${msg.role}-${idx}`
            return (
              <div key={msgKey} className="space-y-2">
                <div
                  className={
                    msg.role === 'user'
                      ? 'ml-auto max-w-[85%] rounded-xl bg-navy px-4 py-3 text-sm text-white shadow-2xs'
                      : 'rounded-xl border border-slate-200 bg-canvas px-4 py-3.5 text-sm text-ink'
                  }
                >
                  {msg.role === 'user' ? (
                    <p className="whitespace-pre-wrap">{msg.content}</p>
                  ) : msg.content ? (
                    <FormattedAnswer
                      content={msg.content}
                      citations={msg.citations || []}
                      onSelectCitation={onSelectCitation}
                    />
                  ) : isStreaming && idx === messages.length - 1 ? (
                    <p className="text-ink-muted">Thinking...</p>
                  ) : null}

                  {msg.role === 'assistant' && msg.citations?.length > 0 ? (
                    <div className="mt-3 space-y-2 border-t border-slate-200 pt-2.5">
                      <div className="flex flex-wrap gap-1.5">
                        {msg.citations.map((cit, cIdx) => (
                          <button
                            key={`${cit.chunk_id}-${cIdx}`}
                            type="button"
                            onClick={() => onSelectCitation?.(cit)}
                            className="cursor-pointer rounded-md border border-blue-200 bg-blue-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-accent hover:bg-blue-100"
                          >
                            [Page {cit.page_number}]
                          </button>
                        ))}
                      </div>

                      <div className="space-y-1.5">
                        {msg.citations.map((cit, cIdx) => (
                          <RetrievedChunkCard
                            key={`${cit.chunk_id}-card-${cIdx}`}
                            citation={cit}
                            isActive={activeChunkId === cit.chunk_id}
                            onSelect={onSelectCitation}
                          />
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {msg.role === 'assistant' && msg.retrieval_trace ? (
                    <div className="mt-2.5 border-t border-slate-200 pt-2">
                      <Accordion
                        type="single"
                        collapsible
                        defaultValue={idx === messages.length - 1 ? 'trace' : undefined}
                      >
                        <AccordionItem value="trace">
                          <AccordionTrigger className="font-mono text-xs text-ink-muted hover:text-ink">
                            <Activity className="h-3.5 w-3.5 shrink-0 text-accent" />
                            <span>
                              Retrieval Trace · {msg.retrieval_trace.selected_count}/
                              {msg.retrieval_trace.candidate_count} chunks · top{' '}
                              {Number(msg.retrieval_trace.top_score || 0).toFixed(3)} ·{' '}
                              {msg.retrieval_trace.latency_ms
                                ? `${msg.retrieval_trace.latency_ms}ms`
                                : 'streaming...'}
                            </span>
                          </AccordionTrigger>

                          <AccordionContent>
                            <div className="mt-2 space-y-2 rounded-lg border border-slate-200 bg-surface p-3 font-mono text-xs">
                              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                                <div className="rounded-md bg-canvas p-2.5">
                                  <p className="text-[11px] uppercase text-ink-muted">Candidates</p>
                                  <p className="mt-0.5 text-sm font-semibold text-ink">
                                    {msg.retrieval_trace.selected_count} /{' '}
                                    {msg.retrieval_trace.candidate_count}
                                  </p>
                                  <p className="text-[11px] text-ink-muted">
                                    top_k={msg.retrieval_trace.top_k}
                                  </p>
                                </div>

                                <div className="rounded-md bg-canvas p-2.5">
                                  <p className="text-[11px] uppercase text-ink-muted">
                                    MMR lambda_mult
                                  </p>
                                  <p className="mt-0.5 text-sm font-semibold text-accent">
                                    {msg.retrieval_trace.lambda_mult}
                                  </p>
                                  <p className="text-[11px] text-ink-muted">relevance/diversity</p>
                                </div>

                                <div className="rounded-md bg-canvas p-2.5">
                                  <p className="text-[11px] uppercase text-ink-muted">Top Score</p>
                                  <p
                                    className={`mt-0.5 text-sm font-semibold ${
                                      msg.retrieval_trace.grounded ? 'text-success' : 'text-warning'
                                    }`}
                                  >
                                    {Number(msg.retrieval_trace.top_score || 0).toFixed(4)}
                                  </p>
                                  <p className="text-[11px] text-ink-muted">
                                    min ≥ {msg.retrieval_trace.min_score_threshold}
                                  </p>
                                </div>

                                <div className="rounded-md bg-canvas p-2.5">
                                  <p className="text-[11px] uppercase text-ink-muted">E2E Latency</p>
                                  <p className="mt-0.5 text-sm font-semibold text-ink">
                                    {msg.retrieval_trace.latency_ms
                                      ? `${msg.retrieval_trace.latency_ms} ms`
                                      : 'Streaming...'}
                                  </p>
                                  <p className="text-[11px] text-ink-muted">
                                    {msg.retrieval_trace.grounded ? 'Grounded' : 'Refused'}
                                  </p>
                                </div>
                              </div>

                              {msg.citations?.length > 0 ? (
                                <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px] text-ink-muted">
                                  <span>Selected scores:</span>
                                  {msg.citations.map((c, cIdx) => (
                                    <span
                                      key={`${c.chunk_id}-trace-${cIdx}`}
                                      className="rounded border border-slate-200 bg-canvas px-1.5 py-0.5 text-ink"
                                    >
                                      Pg {c.page_number}: {Number(c.score || 0).toFixed(3)}
                                    </span>
                                  ))}
                                </div>
                              ) : null}
                            </div>
                          </AccordionContent>
                        </AccordionItem>
                      </Accordion>
                    </div>
                  ) : null}
                </div>
              </div>
            )
          })
        )}
      </div>

      {error ? (
        <div className="mb-2 flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm font-medium text-rose-700">
          <ShieldAlert className="h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      ) : null}

      <form
        onSubmit={(e) => {
          e.preventDefault()
          submit(input)
        }}
        className="flex items-center gap-2 border-t border-slate-200 pt-3"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about clauses, obligations, dates, or fees..."
          className="flex-1 rounded-lg border border-slate-200 bg-surface px-3.5 py-2 text-sm text-ink placeholder:text-slate-400 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15"
        />

        {isStreaming ? (
          <Tooltip content="Stop response generation">
            <Button
              variant="danger"
              size="icon"
              onClick={stopStreaming}
              aria-label="Stop streaming"
            >
              <Square className="h-3.5 w-3.5 fill-current" />
            </Button>
          </Tooltip>
        ) : (
          <Tooltip content="Send question">
            <Button
              type="submit"
              size="icon"
              disabled={!input.trim()}
              aria-label="Send question"
            >
              <ArrowUp className="h-4 w-4" />
            </Button>
          </Tooltip>
        )}
      </form>
    </div>
  )
}
