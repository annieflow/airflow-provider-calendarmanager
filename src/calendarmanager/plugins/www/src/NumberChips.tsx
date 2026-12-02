/*! SPDX-License-Identifier: Apache-2.0 */
type Props = {
  label: string;
  from: number;
  to: number;
  selected: number[];
  onChange: (next: number[]) => void;
  format?: (n: number) => string;
  disabled?: boolean;
};

/** A row of toggle buttons for choosing several whole numbers (days of the month, business day numbers, months). */
export function NumberChips({ label, from, to, selected, onChange, format = String, disabled }: Props) {
  const toggle = (n: number) =>
    onChange(selected.includes(n) ? selected.filter((x) => x !== n) : [...selected, n].sort((a, b) => a - b));
  return (
    <div className="asc-chips" role="group" aria-label={label}>
      {Array.from({ length: to - from + 1 }, (_, i) => from + i).map((n) => (
        <button
          key={n}
          type="button"
          className={selected.includes(n) ? "asc-chip asc-on" : "asc-chip"}
          aria-pressed={selected.includes(n)}
          disabled={disabled}
          onClick={() => toggle(n)}
        >
          {format(n)}
        </button>
      ))}
    </div>
  );
}
