import { LoadingSpinner } from "@/components/ui/loading-spinner";

/**
 * Covers the map panel from chunk load until Mapbox fires `load`.
 * Rendered both as the next/dynamic fallback and inside Map, so the
 * handoff between the two is seamless; `hidden` cross-fades it out.
 */
export function MapPlaceholder({ hidden = false }: { hidden?: boolean }) {
  return (
    <div
      aria-hidden={hidden}
      className={`absolute inset-0 z-10 flex items-center justify-center bg-surface-raised transition-[opacity,visibility] duration-200 ease-out motion-reduce:transition-none ${
        hidden ? "invisible opacity-0 pointer-events-none" : "opacity-100"
      }`}
    >
      <div className="absolute inset-0 bg-white/[0.03] motion-safe:animate-pulse" />
      <div className="relative">
        <LoadingSpinner size="sm" label="Loading map..." />
      </div>
    </div>
  );
}
