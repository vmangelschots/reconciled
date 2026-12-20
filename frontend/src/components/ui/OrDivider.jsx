/** A thin rule with "or" in it, between two ways to do the same thing. */
export function OrDivider() {
  return (
    <div className="flex items-center gap-3 text-xs text-ink-secondary" aria-hidden="true">
      <span className="h-px flex-1 bg-border" />
      or
      <span className="h-px flex-1 bg-border" />
    </div>
  );
}
