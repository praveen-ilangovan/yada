// How many things a heading's section or group holds, beside its title: " (12)", in the muted foreground, at the
// heading's size and a regular weight. Shared by every heading that shows a count. The space is outside the span, so
// assistive technology reads "Processing (2)", not "Processing(2)". Given a `description` ("12 documents"), assistive
// technology reads that instead of the bare number: "literature, 12 documents".
export function HeadingCount({ count, description }: { count: number; description?: string }) {
  if (description === undefined) {
    return (
      <>
        {' '}
        <span className="type-count text-muted-foreground">({count})</span>
      </>
    )
  }
  return (
    <>
      {' '}
      <span aria-hidden className="type-count text-muted-foreground">
        ({count})
      </span>
      <span className="sr-only">, {description}</span>
    </>
  )
}
