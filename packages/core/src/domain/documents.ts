// Documents and their processing, as the API reports them, and the logic every frontend needs about them.
import type { components } from '../types/api.generated.ts'

type Schemas = components['schemas']

export type Document = Schemas['DocumentOut']
export type Processing = Schemas['Processing']
export type ProcessingStatus = Schemas['ProcessingStatus']
export type Progress = Schemas['Progress']
export type Stage = Schemas['Stage']
export type FileType = Schemas['FileType']

/** The file types the API accepts, as file-input `accept` extensions. */
export const SUPPORTED_EXTENSIONS = ['.pdf', '.docx', '.md'] as const

/** The same formats, named for people, in the same order. */
export const SUPPORTED_FORMAT_NAMES = ['PDF', 'DOCX', 'Markdown'] as const

export function isSupportedFile(name: string): boolean {
  const lower = name.toLowerCase()
  return SUPPORTED_EXTENSIONS.some((extension) => lower.endsWith(extension))
}

/** Whether the document's ingestion is still to finish (queued or running). */
export function isProcessing(document: Document): boolean {
  return document.processing.status === 'queued' || document.processing.status === 'running'
}

export function canRetry(document: Document): boolean {
  return document.processing.status === 'failed'
}

/** Only a ready document can be in a collection, so only its collections can be managed (the API refuses others). */
export function canManageCollections(document: Document): boolean {
  return document.processing.status === 'ready'
}

/** A document can be deleted unless its ingestion is running (a queued one is cancelled with it). */
export function canDelete(document: Document): boolean {
  return document.processing.status !== 'running'
}

const STAGE_LABELS: Record<Stage, string> = {
  store: 'Storing',
  load_parser: 'Loading the parser',
  extract_text: 'Extracting text',
  analyse_layout: 'Analysing layout',
  parse: 'Parsing',
  build_units: 'Building passages',
  embed: 'Embedding',
  persist: 'Saving embeddings',
  reuse: 'Reusing embeddings',
}

const UNITS: Partial<Record<Stage, string>> = {
  extract_text: 'pages',
  analyse_layout: 'pages',
  embed: 'passages',
}

export function stageLabel(stage: Stage): string {
  return STAGE_LABELS[stage]
}

/** How far the stage is, 0–1, when it is counted; otherwise null. */
export function progressFraction(progress: Progress): number | null {
  if (progress.total === null || progress.total === undefined || progress.total <= 0) return null
  return Math.min(1, progress.done / progress.total)
}

/** The extension a document's file is shown with, e.g. "PDF": from its file type, not a list of formats. */
export function extensionLabel(document: Document): string {
  return document.file_type.toUpperCase()
}

/**
 * Where a document's processing is, as short parts to show side by side, e.g. ["Analysing layout", "12 of 40
 * pages"]. A stage's count is its own (no overall progress is estimated). Ready gives none: it is the normal state.
 */
export function processingDetails(processing: Processing): string[] {
  switch (processing.status) {
    case 'ready':
      return []
    case 'queued':
      return ['Waiting to be processed']
    case 'failed':
      return [sentence(processing.error ?? 'unable to process the document')]
    case 'running': {
      const progress = processing.progress
      if (!progress) return ['Starting']
      const unit = UNITS[progress.stage]
      if (progress.total !== null && progress.total !== undefined && unit) {
        return [stageLabel(progress.stage), `${progress.done} of ${progress.total} ${unit}`]
      }
      return [stageLabel(progress.stage)]
    }
  }
}

function sentence(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1)
}
