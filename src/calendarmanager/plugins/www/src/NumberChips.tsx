/*! SPDX-License-Identifier: Apache-2.0 */
import { Box, Button } from "@chakra-ui/react";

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
    <Box display="flex" flexWrap="wrap" gap={1} my={1.5} role="group" aria-label={label}>
      {Array.from({ length: to - from + 1 }, (_, i) => from + i).map((n) => (
        <Button
          key={n}
          type="button"
          size="xs"
          minW={9}
          colorPalette="brand"
          variant={selected.includes(n) ? "solid" : "outline"}
          aria-pressed={selected.includes(n)}
          disabled={disabled}
          onClick={() => toggle(n)}
        >
          {format(n)}
        </Button>
      ))}
    </Box>
  );
}
