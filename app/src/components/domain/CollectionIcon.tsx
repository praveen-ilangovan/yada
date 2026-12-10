// A collection's mark beside its name, wherever a collection is named (its card, its panel's title, the collections a
// document can be put in, the session's collection in the navbar): the fanned files of FileStackIcon, sized to the
// name's text and quieter than it. Decorative: the name says what it is.
import { FileStackIcon } from '@/components/ui/file-stack-icon'
import { cn } from 'cn'

export function CollectionIcon({ className }: { className?: string }) {
  return <FileStackIcon className={cn('size-[1.25em] self-center text-muted-foreground', className)} />
}
