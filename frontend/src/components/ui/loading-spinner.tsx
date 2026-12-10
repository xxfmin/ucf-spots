const SIZES = {
  sm: { box: "w-6 h-6", ring: "border-2" },
  md: { box: "w-12 h-12", ring: "border-4" },
} as const;

/**
 * Shared loading spinner used in page/sidebar/map loading states.
 */
export function LoadingSpinner({
  label = "Loading...",
  size = "md",
}: {
  label?: string;
  size?: keyof typeof SIZES;
}) {
  const { box, ring } = SIZES[size];
  return (
    <div role="status" className="flex flex-col items-center gap-3">
      <div className={`relative ${box}`}>
        <div
          className={`absolute inset-0 ${ring} border-border-muted rounded-full`}
        ></div>
        <div
          className={`absolute inset-0 ${ring} border-brand border-t-transparent rounded-full animate-spin`}
        ></div>
      </div>
      <p className="text-sm text-muted-foreground">{label}</p>
    </div>
  );
}
