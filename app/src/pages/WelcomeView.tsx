// The empty library: a welcome and a way to add the first documents, centred in the space below the navbar, a little
// above its true middle (where the eye places the centre), as one compact group: the γ, the title and what YADA does,
// and a drop zone (DocumentDropzone) with the formats it takes. It is given the upload (onUpload), and its words where
// the view has its own (New session's); it fetches nothing and decides nothing about when it is shown.
import { DocumentDropzone } from '@/components/domain/DocumentDropzone'
import { BrandSymbol } from '@/components/ui/wordmark'

interface Props {
  /** Uploads one file; resolves once its document is created, rejects with the reason it was not. */
  onUpload: (file: File) => Promise<unknown>
  title?: string
  description?: string
}

export function WelcomeView({
  onUpload,
  title = "Discover what's in your documents.",
  description = 'Add your documents, ask questions and explore the evidence within.',
}: Props) {
  return (
    // The bottom padding is larger than the top: the group sits about a tenth of the height above the middle.
    <main className="flex flex-1 items-center justify-center px-4 pt-8 pb-[20svh]">
      <div className="flex w-full max-w-2xl flex-col items-center gap-10 text-center">
        <div className="flex flex-col items-center gap-4">
          <BrandSymbol className="h-12 opacity-80" />
          <div className="flex flex-col gap-2">
            <h1 className="font-display text-3xl font-semibold text-balance">{title}</h1>
            <p className="text-balance text-muted-foreground">{description}</p>
          </div>
        </div>
        {/* Narrower than the words above it, as a target in their middle. */}
        <div className="w-full max-w-120">
          <DocumentDropzone onUpload={onUpload} />
        </div>
      </div>
    </main>
  )
}
