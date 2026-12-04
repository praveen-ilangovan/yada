// What the analysis panel treats specially in the page around it: what opens a turn's details (a click on one switches
// the panel to that turn, rather than closing it), what keeps it open (the question composer: using it never dismisses
// the panel), and each turn's details button (where focus returns when its details close).

/** The attribute marking what opens a turn's details. */
export const DETAILS_OPENER = 'data-details-opener'

/** The attribute marking what a click in leaves the panel open. */
export const KEEPS_PANEL_OPEN = 'data-keeps-panel-open'

/** The ID of turn `number`'s details button. */
export function detailsButtonId(number: number): string {
  return `turn-${number}-details`
}
