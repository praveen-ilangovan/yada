// shadcn/ui's Popover on Radix, adapted to YADA's tokens: a surface anchored to its trigger, above the page, closed by
// Escape or a click outside. Radix provides the behaviour: positioning, focus, and the trigger's aria-expanded.
import * as React from 'react'
import { cn } from 'cn'
import { Popover as PopoverPrimitive } from 'radix-ui'

function Popover({ ...props }: React.ComponentProps<typeof PopoverPrimitive.Root>) {
  return <PopoverPrimitive.Root data-slot="popover" {...props} />
}

function PopoverTrigger({ ...props }: React.ComponentProps<typeof PopoverPrimitive.Trigger>) {
  return <PopoverPrimitive.Trigger data-slot="popover-trigger" {...props} />
}

function PopoverContent({
  className,
  align = 'end',
  sideOffset = 8,
  collisionPadding = 16,
  ...props
}: React.ComponentProps<typeof PopoverPrimitive.Content>) {
  return (
    <PopoverPrimitive.Portal>
      <PopoverPrimitive.Content
        data-slot="popover-content"
        align={align}
        sideOffset={sideOffset}
        // Kept off the screen's edges by the page's own gutter.
        collisionPadding={collisionPadding}
        // Within the viewport whatever the trigger's place: as wide as it allows, up to 20rem.
        className={cn(
          'z-50 w-80 max-w-[var(--radix-popover-content-available-width)] rounded-xl border border-border bg-background p-3 shadow-md outline-none',
          className,
        )}
        {...props}
      />
    </PopoverPrimitive.Portal>
  )
}

export { Popover, PopoverContent, PopoverTrigger }
