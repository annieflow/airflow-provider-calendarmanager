/*! SPDX-License-Identifier: Apache-2.0 */
import { Box } from "@chakra-ui/react";

import type { Zone } from "./model";
import { Check, Field, Hint, InlineField, Select } from "./ui";

type Props = {
  zones: Zone[];
  value: string;
  observeDst: boolean;
  disabled?: boolean;
  onChange: (zone: string, observeDst: boolean) => void;
};

/** Time zone dropdown (grouped by region) and whether to observe daylight saving time. */
export function ZoneSelect({ zones, value, observeDst, disabled, onChange }: Props) {
  const groups = new Map<string, Zone[]>();
  for (const z of zones) {
    const region = z.name.includes("/") ? z.name.split("/")[0] : "UTC";
    groups.set(region, [...(groups.get(region) ?? []), z]);
  }
  const current = zones.find((z) => z.name === value);
  const hasDst = current?.observes_dst ?? true;
  return (
    <Box my={2}>
      <Field>
        Time zone
        <Select value={value} disabled={disabled} onChange={(e) => onChange(e.target.value, observeDst)}>
          {!current && <option value={value}>{value}</option>}
          {[...groups.entries()].map(([region, list]) => (
            <optgroup key={region} label={region}>
              {list.map((z) => (
                <option key={z.name} value={z.name}>
                  {z.name.replace(/_/g, " ")} ({z.offset}
                  {z.observes_dst ? ", DST" : ""})
                </option>
              ))}
            </optgroup>
          ))}
        </Select>
      </Field>
      <InlineField>
        <Check
          type="checkbox"
          checked={hasDst && observeDst}
          disabled={disabled || !hasDst}
          onChange={(e) => onChange(value, e.target.checked)}
        />
        Observe daylight saving time
      </InlineField>
      <Hint>
        {!hasDst
          ? `${value} has no daylight saving time: runs at ${current?.offset ?? "its offset"} all year.`
          : observeDst
            ? "Times follow the local clock, so the UTC time moves by an hour when the clocks change."
            : `Runs on standard time all year (${current?.offset}): the UTC time never moves.`}
      </Hint>
    </Box>
  );
}
