export function ProductGridSkeleton({ count = 10 }: { count?: number }) {
  return (
    <div
      aria-busy="true"
      aria-label="Loading products"
      className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4 xl:grid-cols-5"
    >
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="animate-pulse overflow-hidden rounded-card bg-white shadow-card ring-1 ring-brand-900/5">
          <div className="aspect-square bg-brand-50" />
          <div className="space-y-2 p-4">
            <div className="h-2.5 w-1/3 rounded bg-brand-50" />
            <div className="h-3 w-4/5 rounded bg-slate-100" />
            <div className="h-5 w-1/3 rounded bg-slate-100" />
          </div>
        </div>
      ))}
    </div>
  );
}
