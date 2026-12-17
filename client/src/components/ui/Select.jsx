import * as RadixSelect from '@radix-ui/react-select'
import { Check, ChevronDown } from 'lucide-react'
import { cn } from '@/lib/cn'

const EMPTY_SENTINEL = '__empty__'

export function Select({
  value,
  onValueChange,
  options,
  placeholder = 'Select option...',
  className = '',
  disabled = false,
  ariaLabel,
}) {
  const internalValue = value === '' ? EMPTY_SENTINEL : value

  const handleChange = (nextVal) => {
    onValueChange?.(nextVal === EMPTY_SENTINEL ? '' : nextVal)
  }

  return (
    <RadixSelect.Root value={internalValue} onValueChange={handleChange} disabled={disabled}>
      <RadixSelect.Trigger
        aria-label={ariaLabel || placeholder}
        className={cn(
          'inline-flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg border border-slate-200 bg-surface px-3 py-2 text-sm text-ink shadow-2xs transition hover:border-slate-300 focus:border-accent focus:outline-none focus:ring-2 focus:ring-blue-500/15 disabled:cursor-not-allowed disabled:opacity-60',
          className,
        )}
      >
        <RadixSelect.Value placeholder={placeholder} />
        <RadixSelect.Icon className="shrink-0 text-ink-muted">
          <ChevronDown className="h-3.5 w-3.5" />
        </RadixSelect.Icon>
      </RadixSelect.Trigger>

      <RadixSelect.Portal>
        <RadixSelect.Content
          position="popper"
          sideOffset={6}
          className="z-50 max-h-64 min-w-[var(--radix-select-trigger-width)] overflow-hidden rounded-lg border border-slate-200 bg-surface p-1 text-sm text-ink shadow-xl"
        >
          <RadixSelect.Viewport className="custom-scrollbar space-y-0.5">
            {options.map((opt) => {
              const itemVal = opt.value === '' ? EMPTY_SENTINEL : opt.value
              return (
                <RadixSelect.Item
                  key={itemVal}
                  value={itemVal}
                  className="relative flex cursor-pointer select-none items-center justify-between rounded-md px-2.5 py-1.5 text-sm text-ink outline-none data-[highlighted]:bg-blue-50 data-[highlighted]:text-accent data-[state=checked]:font-semibold"
                >
                  <RadixSelect.ItemText>{opt.label}</RadixSelect.ItemText>
                  <RadixSelect.ItemIndicator className="ml-2 text-accent">
                    <Check className="h-3.5 w-3.5" />
                  </RadixSelect.ItemIndicator>
                </RadixSelect.Item>
              )
            })}
          </RadixSelect.Viewport>
        </RadixSelect.Content>
      </RadixSelect.Portal>
    </RadixSelect.Root>
  )
}
