const ROW_COUNT = 6;

// Transparent text inside muted bars reproduces the real row's line boxes,
// so skeleton rows are exactly as tall as building rows at every breakpoint.
const BAR = "rounded bg-muted text-transparent select-none";

/**
 * Placeholder for the building accordion while facility data has never loaded.
 * Mirrors the markup/padding of the real AccordionItem rows in Sidebar.
 */
export function BuildingListSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading buildings"
      className="space-y-2 w-full motion-safe:animate-pulse"
    >
      {Array.from({ length: ROW_COUNT }, (_, i) => (
        <div
          key={i}
          aria-hidden
          className="bg-surface rounded-lg overflow-hidden border border-border-subtle"
        >
          <div className="flex items-center justify-between py-3 px-4 text-sm font-medium">
            <div className="flex justify-between items-center w-full mr-1 sm:mr-2">
              <div className="font-normal flex flex-col items-start sm:block min-w-0">
                <span className={`font-mono font-semibold text-[13px] ${BAR}`}>
                  XXX
                </span>
                <span className={`text-sm sm:hidden ${BAR}`}>
                  Building name here
                </span>
                <span className={`hidden sm:inline text-sm ml-3 ${BAR}`}>
                  Building name placeholder
                </span>
              </div>
              <span
                className={`inline-flex items-center rounded-md border border-transparent px-2 sm:px-2.5 py-0.5 text-[11px] sm:text-xs font-semibold ${BAR}`}
              >
                00/00
              </span>
            </div>
            <div className="h-4 w-4 shrink-0" />
          </div>
        </div>
      ))}
    </div>
  );
}
