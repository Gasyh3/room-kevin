const SAISIE = [
  "input",
  "textarea",
  "select",
  "[contenteditable]:not([contenteditable='false'])",
  ...[
    "textbox",
    "combobox",
    "listbox",
    "slider",
    "spinbutton",
    "tablist",
    "menu",
    "radiogroup",
    "grid",
    "tree",
  ].map((role) => `[role='${role}']`),
].join(", ");

/** Vrai si l'élément se sert lui-même des flèches : champ, liste ou zone modifiable. */
export function utiliseLesFleches(element: EventTarget | null): boolean {
  return element instanceof Element && element.closest(SAISIE) !== null;
}
