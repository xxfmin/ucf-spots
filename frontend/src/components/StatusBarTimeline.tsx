"use client";

// Room schedule as a status-bar strip, one bar per 15-minute slot.

import { RoomScheduleBlock } from "@/types";
import { formatTime } from "@/utils/format";
import { useLayoutEffect, useMemo, useRef, useState, KeyboardEvent, RefObject } from "react";
import { createPortal } from "react-dom";

const SLOT_MINUTES = 15;

type SlotStatus = RoomScheduleBlock["status"];

interface Slot {
  start: number; // minutes since midnight
  end: number;
  status: SlotStatus;
  details: RoomScheduleBlock["details"];
}

interface StatusBarTimelineProps {
  schedule: RoomScheduleBlock[];
  buildingHours?: { open: string; close: string };
  now?: string; // HH:mm:ss, the selected time
}

const toMinutes = (t: string) => {
  const [h, m] = t.split(":");
  return parseInt(h, 10) * 60 + parseInt(m, 10);
};

const toTime = (min: number) =>
  `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}:00`;

const BAR_COLOR: Record<SlotStatus, string> = {
  available: "bg-status-available/75",
  class: "bg-status-occupied",
  event: "bg-status-limited",
};

const STATUS_LABEL: Record<SlotStatus, string> = {
  available: "Free",
  class: "Class",
  event: "Event",
};

export function buildSlots(schedule: RoomScheduleBlock[], close: string): Slot[] {
  if (schedule.length === 0) return [];
  const first = Math.floor(toMinutes(schedule[0].start) / SLOT_MINUTES) * SLOT_MINUTES;
  const end = toMinutes(close);
  const slots: Slot[] = [];
  for (let t = first; t < end; t += SLOT_MINUTES) {
    const slotEnd = t + SLOT_MINUTES;
    // A slot is busy if any class/event touches it at all.
    const busy = schedule.find(
      (b) => b.status !== "available" && toMinutes(b.start) < slotEnd && toMinutes(b.end) > t
    );
    slots.push({
      start: t,
      end: slotEnd,
      status: busy ? busy.status : "available",
      details: busy ? busy.details : null,
    });
  }
  return slots;
}

function Tooltip({
  slot,
  index,
  barRefs,
  stripRef,
}: {
  slot: Slot;
  index: number;
  barRefs: RefObject<(HTMLDivElement | null)[]>;
  stripRef: RefObject<HTMLDivElement | null>;
}) {
  const [pos, setPos] = useState({ top: 0, left: 0 });
  const ref = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const barEl = barRefs.current[index];
    const stripEl = stripRef.current;
    if (!ref.current || !barEl || !stripEl) return;
    const { width: w, height: h } = ref.current.getBoundingClientRect();
    const bar = barEl.getBoundingClientRect();
    const strip = stripEl.getBoundingClientRect();
    const centered = bar.left + bar.width / 2 - w / 2;
    // Stay inside the strip, like the original component.
    const left = Math.min(Math.max(centered, strip.left), strip.right - w);
    const top = bar.top - h - 8 < 8 ? bar.bottom + 8 : bar.top - h - 8;
    setPos({ top, left: Math.max(8, left) });
  }, [barRefs, stripRef, index]);

  return createPortal(
    <div
      ref={ref}
      role="status"
      className="fixed z-9999 pointer-events-none min-w-44 max-w-[min(280px,calc(100vw-16px))] rounded-lg border border-border-strong bg-surface px-3 py-2 text-xs shadow-xl transition-[left] duration-100"
      style={{ top: pos.top, left: pos.left }}
    >
      <p className="font-medium text-fg-strong tabular-nums">
        {formatTime(toTime(slot.start))} - {formatTime(toTime(slot.end))}
      </p>
      <p className="mt-1 flex items-center gap-1.5 text-secondary">
        <span className={`size-1.5 rounded-full ${BAR_COLOR[slot.status]}`} />
        {STATUS_LABEL[slot.status]}
      </p>
      {slot.details ? (
        <p className="mt-1 border-t border-border-muted pt-1 text-muted-foreground">
          {slot.details.course || slot.details.identifier}
          {slot.details.title ? `: ${slot.details.title}` : ""}
        </p>
      ) : (
        <p className="mt-1 border-t border-border-muted pt-1 text-muted-foreground">
          Nothing scheduled
        </p>
      )}
    </div>,
    document.body
  );
}

export default function StatusBarTimeline({
  schedule,
  buildingHours = { open: "07:00:00", close: "22:00:00" },
  now,
}: StatusBarTimelineProps) {
  const slots = useMemo(
    () => buildSlots(schedule, buildingHours.close),
    [schedule, buildingHours.close]
  );
  const [active, setActive] = useState<number | null>(null);
  const stripRef = useRef<HTMLDivElement>(null);
  const barRefs = useRef<(HTMLDivElement | null)[]>([]);

  const onKeyDown = (e: KeyboardEvent) => {
    const last = slots.length - 1;
    const cur = active ?? -1;
    const next: Record<string, number | null> = {
      ArrowRight: Math.min(cur + 1, last),
      ArrowLeft: Math.max(cur - 1, 0),
      Home: 0,
      End: last,
      Escape: null,
    };
    if (!(e.key in next)) return;
    e.preventDefault();
    setActive(next[e.key]);
  };

  if (slots.length === 0) {
    return <p className="text-xs text-secondary italic">No schedule data available</p>;
  }

  const nowMin = now ? toMinutes(now) : null;
  const current = slots.find((s) => nowMin !== null && s.start <= nowMin && nowMin < s.end);
  const freePct = Math.round(
    (slots.filter((s) => s.status === "available").length / slots.length) * 100
  );

  return (
    <div className="w-full">
      {current && (
        <div className="mb-1.5 flex items-center justify-end gap-1.5 text-[11px] text-secondary">
          <span className="relative flex size-1.5">
            {current.status !== "available" && (
              <span
                className={`absolute inset-0 rounded-full motion-safe:animate-ping ${BAR_COLOR[current.status]}`}
              />
            )}
            <span className={`relative size-1.5 rounded-full ${BAR_COLOR[current.status]}`} />
          </span>
          {current.status === "available" ? "Free now" : `${STATUS_LABEL[current.status]} now`}
        </div>
      )}

      <div
        ref={stripRef}
        tabIndex={0}
        role="group"
        aria-label="Room schedule. Use arrow keys to inspect time slots."
        className="flex h-8 gap-0.5 rounded-sm outline-none focus-visible:ring-2 focus-visible:ring-border-strong"
        onKeyDown={onKeyDown}
        onPointerLeave={(e) => e.pointerType === "mouse" && setActive(null)}
        onBlur={() => setActive(null)}
      >
        {slots.map((slot, i) => {
          const isNow = slot === current;
          return (
            <div
              key={slot.start}
              ref={(el) => {
                barRefs.current[i] = el;
              }}
              onPointerEnter={(e) => e.pointerType === "mouse" && setActive(i)}
              onClick={() => setActive(active === i ? null : i)}
              className={`relative min-w-0 flex-1 cursor-pointer rounded-[2px] transition-[opacity,transform] duration-150 ${BAR_COLOR[slot.status]} ${
                active === null || active === i ? "opacity-100" : "opacity-35"
              } ${active === i ? "scale-y-[1.08]" : ""}`}
            >
              {isNow && (
                <span className="absolute -bottom-1.5 left-1/2 size-1 -translate-x-1/2 rounded-full bg-fg-strong" />
              )}
            </div>
          );
        })}
      </div>

      <div className="mt-2.5 flex items-center gap-2 text-[10px] text-secondary tabular-nums">
        <span>{formatTime(toTime(slots[0].start))}</span>
        <span className="h-px flex-1 bg-border-muted" />
        <span>{freePct}% free</span>
        <span className="h-px flex-1 bg-border-muted" />
        <span>{formatTime(buildingHours.close)}</span>
      </div>

      {active !== null && (
        <Tooltip slot={slots[active]} index={active} barRefs={barRefs} stripRef={stripRef} />
      )}
    </div>
  );
}
