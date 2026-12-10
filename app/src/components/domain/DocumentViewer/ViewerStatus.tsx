// What a renderer shows while it loads its document, or instead of it when it cannot.

export function ViewerLoading() {
  return <p className="p-4 type-ui text-muted-foreground">Loading…</p>
}

export function ViewerError({ message }: { message: string }) {
  return (
    <p role="alert" className="p-4 type-ui">
      The document cannot be shown: {message}
    </p>
  )
}
