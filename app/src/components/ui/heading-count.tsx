// How many things a heading's section or group holds, beside its title: " (12)", in the muted foreground, at the
// heading's size and a regular weight. Shared by every heading that shows a count. The space is outside the span, so
// assistive technology reads "Processing (2)", not "Processing(2)".
export function HeadingCount({ count }: { count: number }) {
  return (
    <>
      {' '}
      <span className="font-normal text-muted-foreground">({count})</span>
    </>
  )
}
