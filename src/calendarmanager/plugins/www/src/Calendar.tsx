/*! SPDX-License-Identifier: Apache-2.0 */
import {
  MONTH_NAMES,
  WEEKDAY_SHORT,
  addMonths,
  isWeekday,
  monthDays,
  monthGrid,
  monthOf,
  today,
  type Month,
} from "./dates";

export type CalendarProps = {
  month: Month;
  onMonth: (m: Month) => void;
  /** Days chosen by clicking (picked days, or holidays). */
  picked?: ReadonlySet<string>;
  /** Days the schedule runs, from the preview. */
  runs?: ReadonlySet<string>;
  /** Holidays, shown as a marker. */
  holidays?: ReadonlySet<string>;
  /** The names of the holidays on each day, shown as a tooltip and read out by screen readers. */
  holidayNames?: ReadonlyMap<string, string[]>;
  /** Clicking a day; without it the calendar is read-only. */
  onToggle?: (day: string) => void;
  /** Add or remove several days at once ("Mon-Fri of this month"); needs onToggle's mode. */
  onBulk?: (days: string[], on: boolean) => void;
};

export function Calendar({
  month,
  onMonth,
  picked,
  runs,
  holidays,
  holidayNames,
  onToggle,
  onBulk,
}: CalendarProps) {
  const now = today();
  const weeks = monthGrid(month);
  return (
    <div className="asc-calendar" role="group" aria-label={`${MONTH_NAMES[month.month - 1]} ${month.year}`}>
      <div className="asc-cal-head">
        <button type="button" aria-label="Previous month" onClick={() => onMonth(addMonths(month, -1))}>
          ‹
        </button>
        <strong>
          {MONTH_NAMES[month.month - 1]} {month.year}
        </strong>
        <button type="button" aria-label="Next month" onClick={() => onMonth(addMonths(month, 1))}>
          ›
        </button>
        <button type="button" className="asc-link" onClick={() => onMonth(monthOf(now))}>
          Today
        </button>
      </div>
      <div className={onToggle ? "asc-cal-grid" : "asc-cal-grid asc-readonly"} role="grid">
        {WEEKDAY_SHORT.map((w) => (
          <div key={w} className="asc-cal-dow" role="columnheader">
            {w}
          </div>
        ))}
        {weeks.flat().map(({ day, inMonth }) => {
          const classes = ["asc-day"];
          if (!inMonth) classes.push("asc-out");
          if (picked?.has(day)) classes.push("asc-picked");
          if (runs?.has(day)) classes.push("asc-run");
          if (holidays?.has(day)) classes.push("asc-holiday");
          if (day === now) classes.push("asc-today");
          if (!isWeekday(day)) classes.push("asc-weekend");
          const named = holidayNames?.get(day);
          const label = [
            day,
            picked?.has(day) && "picked",
            runs?.has(day) && "runs",
            holidays?.has(day) && (named ? `holiday: ${named.join(", ")}` : "holiday"),
          ]
            .filter(Boolean)
            .join(", ");
          return (
            <button
              key={day}
              type="button"
              role="gridcell"
              className={classes.join(" ")}
              aria-label={label}
              aria-selected={picked ? picked.has(day) : undefined}
              title={named?.join(", ")}
              aria-disabled={!onToggle}
              onClick={() => onToggle?.(day)}
              tabIndex={onToggle ? 0 : -1}
            >
              {Number(day.slice(8, 10))}
            </button>
          );
        })}
      </div>
      {onBulk && (
        <div className="asc-cal-bulk">
          <button
            type="button"
            className="asc-link"
            onClick={() => onBulk(monthDays(month).filter(isWeekday), true)}
          >
            Add Mon-Fri of this month
          </button>
          <button type="button" className="asc-link" onClick={() => onBulk(monthDays(month), false)}>
            Clear this month
          </button>
        </div>
      )}
      <div className="asc-legend" aria-hidden="true">
        {picked && (
          <span>
            <i className="asc-key asc-picked" /> picked
          </span>
        )}
        {runs && (
          <span>
            <i className="asc-key asc-run" /> runs
          </span>
        )}
        {holidays && (
          <span>
            <i className="asc-key asc-holiday" /> holiday
          </span>
        )}
      </div>
    </div>
  );
}
