// A session (`/sessions/$sessionId`): its title, with the collection it investigates, in the navbar's context; then its
// conversation, followed while it is being analysed, and the analysis panel: one turn's analysis in detail, opened
// from that turn, for any turn but the one being analysed now. The panel and the analysis are independent: opening,
// closing or switching it leaves the analysis running and its activity updating inline, and the analysis ending
// leaves the panel as it is. Below the conversation, floating at the bottom of the view, the question composer: asking,
// stopping and resuming. It never dismisses the panel; beside an open panel (from xl up) it narrows with the view, and
// on narrower screens the panel slides over it. The view follows the conversation's end while the reader is there,
// and goes to it on asking. It reads the session (useSession), its conversation (useConversation) and the turn's
// details (useTurnDetails), and acts through the session mutations; renaming and deleting are in Recents. A
// conversation recorded by an earlier version of YADA cannot be shown (409): the session is, and says so, with no
// composer.
import {
  ApiError,
  askSelection,
  errorMessage,
  isInvestigating,
  keptModels,
  resumeSubstitution,
  shownModels,
  type ModelRole,
} from '@yada/core'
import { useParams } from '@tanstack/react-router'
import { useRef, useState } from 'react'

import { AnalysisPanel } from '@/components/composite/AnalysisPanel'
import { Conversation } from '@/components/composite/Conversation'
import { NavbarContext } from '@/components/composite/NavbarContext'
import { CollectionPill } from '@/components/domain/CollectionPill'
import { detailsButtonId, KEEPS_PANEL_OPEN } from '@/components/domain/analysisPanelTargets'
import { QuestionComposer } from '@/components/domain/QuestionComposer'
import { Page, PageLoading } from '@/components/ui/page'
import { CollectionPanel } from '@/pages/CollectionPanel'
import { useConversation } from '@/hooks/useConversation'
import { useDraft } from '@/hooks/useDraft'
import { usePreview } from '@/hooks/usePreview'
import { useFollowEnd } from '@/hooks/useFollowEnd'
import { useChooseModel, useModelPreferences, useModels } from '@/hooks/useModels'
import { useAskQuestion, useResumeSession, useStopSession } from '@/hooks/useSessionMutations'
import { useCollection } from '@/hooks/useCollections'
import { useSession } from '@/hooks/useSessions'
import { useTurnDetails } from '@/hooks/useTurnDetails'

export function SessionPage() {
  const { sessionId } = useParams({ from: '/sessions/$sessionId' })
  const { data: session, error } = useSession(sessionId)
  // The session's collection, opened in the right panel from the navbar's pill (the analysis details close for it).
  const [collectionOpen, setCollectionOpen] = useState(false)
  const pill = useRef<HTMLButtonElement>(null)

  if (error instanceof ApiError && error.status === 404) {
    return (
      <Page className="gap-2">
        <h1 className="type-title-lg">Session not found</h1>
        <p className="type-ui">It may have been deleted.</p>
      </Page>
    )
  }
  if (session === undefined) {
    return error ? (
      <Page>
        <p role="alert" className="type-ui">Cannot read the session: {errorMessage(error)}</p>
      </Page>
    ) : (
      <PageLoading />
    )
  }
  return (
    // As tall as the view at least, so the composer is at its bottom however short the conversation; no padding
    // below, so the composer rests where it floats.
    <Page className="flex-1 pb-0">
      {/* In the navbar's context, so both stay in view as the conversation scrolls: the title on the left; the
          collection it investigates on the right, secondary to it: its pill, which opens it in the right panel. Each
          gives way (truncates) when the row is short. */}
      <NavbarContext>
        <h1 className="min-w-0 flex-1 truncate type-title-nav" title={session.title}>
          {session.title}
        </h1>
        <CollectionPill
          ref={pill}
          id={session.collection_id}
          name={session.collection_name}
          open={collectionOpen}
          onToggle={() => setCollectionOpen((open) => !open)}
        />
      </NavbarContext>
      <SessionCollection
        id={session.collection_id}
        open={collectionOpen}
        onClose={() => setCollectionOpen(false)}
        onReturnFocus={() => pill.current?.focus()}
      />
      <SessionConversation
        key={sessionId}
        sessionId={sessionId}
        collectionOpen={collectionOpen}
        onCloseCollection={() => setCollectionOpen(false)}
      />
    </Page>
  )
}

/** The session's collection in the right panel, once it is read; closed otherwise. */
function SessionCollection({
  id,
  open,
  onClose,
  onReturnFocus,
}: {
  id: string
  open: boolean
  onClose: () => void
  onReturnFocus: () => void
}) {
  const { data: collection } = useCollection(id)
  return (
    <CollectionPanel
      collection={open ? (collection ?? null) : null}
      onClose={onClose}
      onReturnFocus={onReturnFocus}
      readOnly
    />
  )
}

function SessionConversation({
  sessionId,
  collectionOpen,
  onCloseCollection,
}: {
  sessionId: string
  /** Whether the session's collection is open in the right panel: a turn's details close for it, and close it. */
  collectionOpen: boolean
  onCloseCollection: () => void
}) {
  const { data: conversation, error } = useConversation(sessionId)
  const [selected, setSelected] = useState<number | null>(null)
  // The right panel shows one thing: the collection, opened, closes a turn's details.
  if (collectionOpen && selected !== null) setSelected(null)
  // Where focus returns as the panel closes (asked once it has closed, when no turn is selected any more): what had
  // focus when it was last opened (a turn's details button or warning), or else that turn's details button.
  const opener = useRef<{ turn: number; focused: HTMLElement | null } | null>(null)

  // The turn whose details show: never the one being analysed now (it has none yet).
  const investigation = conversation?.session.investigation
  const shown = conversation?.turns.find((turn) => turn.number === selected && !isInvestigating(turn, investigation))
  // A turn that is being analysed again (resumed) closes its details, rather than reopening them when it ends.
  if (selected !== null && conversation && shown === undefined) setSelected(null)
  const details = useTurnDetails(sessionId, shown)

  const preview = usePreview()
  const [draft, setDraft] = useDraft(sessionId)
  const ask = useAskQuestion()
  const stop = useStopSession()
  const resume = useResumeSession()
  const [failure, setFailure] = useState<unknown>(null)
  const models = useModels()
  const remembered = useModelPreferences()
  const chooseModel = useChooseModel()
  // The models chosen in this view since its last ask or resume: they are remembered at once, and, for a resume,
  // substitute the models its turn keeps.
  const [chosen, setChosen] = useState<Partial<Record<ModelRole, string>>>({})
  const kept = conversation ? keptModels(conversation) : null
  const modelsShown = shownModels(kept, remembered.data, chosen)
  const last = conversation?.turns.at(-1)
  const follow = useFollowEnd(
    `${conversation?.turns.length}/${last?.activity.length}/${last?.answer?.length}/${investigation?.unstarted_question}`,
  )
  const pending = ask.isPending ? 'ask' : stop.isPending ? 'stop' : resume.isPending ? 'resume' : null

  if (conversation) {
    return (
      <>
        <Conversation
          conversation={conversation}
          selectedTurn={shown?.number ?? null}
          onOpenDetails={(turn) => {
            const focused = globalThis.document.activeElement
            opener.current = { turn, focused: focused instanceof HTMLButtonElement ? focused : null }
            onCloseCollection()
            setSelected(turn)
          }}
        />
        <AnalysisPanel
          turn={shown ?? null}
          details={details.data}
          error={details.error}
          onClose={() => setSelected(null)}
          onReturnFocus={() => {
            if (opener.current === null) return
            const { turn, focused } = opener.current
            const target = focused?.isConnected ? focused : globalThis.document.getElementById(detailsButtonId(turn))
            target?.focus()
          }}
          onOpenSource={preview.openSource}
        />
        {/* Floating at the bottom of the view, below the conversation (at the end, it rests there, so it never covers
            it); as wide as the view, which narrows beside an open panel. */}
        <div {...{ [KEEPS_PANEL_OPEN]: '' }} className="sticky bottom-0 z-10 -mx-4 mt-auto bg-background md:-mx-12">
          <div className="px-4 pt-2 pb-4 md:px-12 md:pb-6">
            <QuestionComposer
              session={conversation.session}
              turns={conversation.turns}
              draft={draft}
              onDraftChange={(next) => {
                setDraft(next)
                setFailure(null)
              }}
              pending={pending}
              error={failure}
              autoFocus={conversation.turns.length === 0 && !investigation?.unstarted_question}
              onAsk={(question) => {
                setFailure(null)
                const selection = askSelection(modelsShown, remembered.data)
                if (selection === null) {
                  setFailure(new Error('There is no model to ask with: choose an investigator and a curator.'))
                  return
                }
                ask.mutate(
                  { id: sessionId, question, selection },
                  {
                    onSuccess: () => {
                      setDraft('')
                      setChosen({})
                      follow()
                    },
                    onError: setFailure,
                  },
                )
              }}
              onStop={() => {
                setFailure(null)
                stop.mutate(sessionId, { onError: setFailure })
              }}
              onResume={() => {
                setFailure(null)
                const substitution = resumeSubstitution(kept, modelsShown, chosen)
                if (substitution === null) {
                  setFailure(new Error('Choose an investigator and a curator to resume with.'))
                  return
                }
                resume.mutate(
                  { id: sessionId, substitution: Object.keys(substitution).length > 0 ? substitution : undefined },
                  {
                    onSuccess: () => {
                      setChosen({})
                      follow()
                    },
                    onError: setFailure,
                  },
                )
              }}
              models={models.data}
              shown={modelsShown}
              kept={kept}
              onChooseModel={(role, id) => {
                setFailure(null)
                setChosen((before) => ({ ...before, [role]: id }))
                chooseModel.mutate({ role, id }, { onError: setFailure })
              }}
              onCheckModels={() => void models.refetch()}
            />
          </div>
        </div>
      </>
    )
  }
  if (error instanceof ApiError && error.status === 409) {
    return (
      <p className="type-ui text-muted-foreground">
        This session was recorded by an earlier version of YADA, and its conversation cannot be shown. It is kept as it
        was.
      </p>
    )
  }
  if (error) {
    return <p role="alert" className="type-ui">Cannot read the conversation: {errorMessage(error)}</p>
  }
  return null
}
