// What opens a turn's analysis details, as the conversation marks it: so the panel can tell a click on one (which
// switches it to that turn) from any other click outside it (which closes it), and so focus can return to a turn's
// details button when its details close.

/** The attribute marking what opens a turn's details. */
export const DETAILS_OPENER = 'data-details-opener'

/** The ID of turn `number`'s details button. */
export function detailsButtonId(number: number): string {
  return `turn-${number}-details`
}
