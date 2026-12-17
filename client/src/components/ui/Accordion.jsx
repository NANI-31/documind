import * as RadixAccordion from '@radix-ui/react-accordion'
import { ChevronDown } from 'lucide-react'
import { cn } from '@/lib/cn'

export function Accordion({ className = '', children, ...props }) {
  return (
    <RadixAccordion.Root className={cn('w-full', className)} {...props}>
      {children}
    </RadixAccordion.Root>
  )
}

export function AccordionItem({ value, className = '', children }) {
  return (
    <RadixAccordion.Item value={value} className={cn('w-full', className)}>
      {children}
    </RadixAccordion.Item>
  )
}

export function AccordionTrigger({ className = '', children }) {
  return (
    <RadixAccordion.Header className="flex">
      <RadixAccordion.Trigger
        className={cn(
          'group inline-flex w-full cursor-pointer items-center gap-1.5 text-left text-sm transition',
          className,
        )}
      >
        <ChevronDown className="h-3 w-3 shrink-0 text-accent transition-transform duration-150 group-data-[state=open]:rotate-180" />
        {children}
      </RadixAccordion.Trigger>
    </RadixAccordion.Header>
  )
}

export function AccordionContent({ className = '', children }) {
  return (
    <RadixAccordion.Content className={cn('overflow-hidden', className)}>
      {children}
    </RadixAccordion.Content>
  )
}
