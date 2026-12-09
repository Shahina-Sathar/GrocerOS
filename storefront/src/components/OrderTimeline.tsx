import { Check, Loader2, PackageX } from "lucide-react";

import type { OrderTimelineStep } from "../types";
import { formatStageTime } from "../utils/format";

/**
 * How far along the order is, as a vertical list of stages.
 *
 * The shape is deliberately a list and not a horizontal stepper. Stage labels
 * are sentences ("Collecting your items"), four or five of them will not read
 * on a phone laid side by side, and the page this sits on is read on a phone
 * almost without exception.
 *
 * The backend decides which stages are done, including ones the shop skipped
 * past without tapping — so nothing here infers progress from the timestamps
 * it is given. A step can legitimately be done with no time against it.
 */
export function OrderTimeline({ steps }: { steps: OrderTimelineStep[] }) {
  if (!steps.length) return null;

  return (
    <ol className="relative space-y-0">
      {steps.map((step, index) => {
        const last = index === steps.length - 1;
        const cancelled = step.status === "cancelled";
        return (
          <li key={step.status} className="relative flex gap-3 pb-5 last:pb-0">
            {/* The rail, drawn behind the markers. Stops at the last one so the
                list does not trail off into a line that goes nowhere. */}
            {!last && (
              <span
                aria-hidden
                className={`absolute left-[11px] top-6 h-[calc(100%-1.5rem)] w-0.5 rounded ${
                  steps[index + 1].done ? "bg-brand-500" : "bg-slate-200"
                }`}
              />
            )}

            <span
              aria-hidden
              className={`relative z-10 mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full ring-4 ring-white ${
                cancelled
                  ? "bg-red-100 text-red-600"
                  : step.done
                    ? "bg-brand-500 text-white"
                    : "bg-slate-200 text-slate-400"
              }`}
            >
              {cancelled ? (
                <PackageX className="h-3.5 w-3.5" />
              ) : step.current && !last ? (
                // The stage being worked on right now, rather than one that is
                // simply finished.
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : step.done ? (
                <Check className="h-3.5 w-3.5" strokeWidth={3} />
              ) : (
                <span className="h-1.5 w-1.5 rounded-full bg-current" />
              )}
            </span>

            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex items-baseline justify-between gap-2">
                <p
                  className={`text-sm font-semibold ${
                    cancelled
                      ? "text-red-700"
                      : step.done
                        ? "text-slate-900"
                        : "text-slate-400"
                  }`}
                >
                  {step.label}
                </p>
                {step.at && (
                  <time
                    dateTime={step.at}
                    className="shrink-0 text-xs tabular-nums text-slate-400"
                  >
                    {formatStageTime(step.at)}
                  </time>
                )}
              </div>
              {/* Only the stage in progress explains itself. Spelling out all
                  five turns a glanceable list into a wall of text. */}
              {(step.current || cancelled) && (
                <p className="mt-0.5 text-xs leading-relaxed text-slate-500">
                  {step.description}
                </p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
