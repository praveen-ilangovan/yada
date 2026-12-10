// A model as people see it wherever it is named: what serves it, then the model in the Technical face. What serves it
// is who provides it only when the model's profile names a provider ("OpenRouter · qwen/qwen3"); otherwise only the
// protocol YADA speaks to it with, named as an API ("Ollama API · gemma4:31b"), never presented as who provides it;
// nothing when neither is recorded (servedBy in @yada/core; ADR 0013, amended 2026-12-10). The same in the composer's
// selectors and the analysis details. `name` is what the caller shows: a profile's display name where one is known,
// else the model's identifier. `nowrap` keeps it on one line (a selector truncates it).
import { servedBy } from '@yada/core'
import { cn } from 'cn'

interface Props {
  /** The integration protocol, as recorded (`null` when it is not). */
  provider: string | null
  /** Who provides it, as its profile names it (`null`: not configured, or not recorded). */
  providerName?: string | null
  name: string
  nowrap?: boolean
}

export function ModelLabel({ provider, providerName, name, nowrap = false }: Props) {
  const served = servedBy(provider, providerName)
  return (
    <span className={cn(nowrap && 'whitespace-nowrap')}>
      {served && (
        <span data-provider data-served-by={served.kind} className="type-ui text-muted-foreground">
          {served.name}
          {' · '}
        </span>
      )}
      <span className={cn('type-technical', !nowrap && 'wrap-anywhere')}>{name}</span>
    </span>
  )
}
