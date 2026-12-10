import * as React from "react"
import { cn } from "cn"

// A text field. Its typography is a semantic style (`typography`): a general field by default (`type-field`), or
// the style of what the field edits, such as an entity's name (`type-entity-field`).
function Input({
  className,
  type,
  typography = "type-field",
  ...props
}: React.ComponentProps<"input"> & { typography?: string }) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-9 w-full min-w-0 rounded-md border border-input bg-transparent px-3 py-1 shadow-xs transition-[color,box-shadow] outline-none selection:bg-primary selection:text-primary-foreground file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-foreground placeholder:text-muted-foreground disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50",
        "focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
        "aria-invalid:border-destructive aria-invalid:ring-destructive/20",
        typography,
        className
      )}
      {...props}
    />
  )
}

export { Input }
