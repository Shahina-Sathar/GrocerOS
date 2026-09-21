import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  subtitle?: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, subtitle, action }: EmptyStateProps) {
  return (
    <div className="flex animate-fade-in flex-col items-center gap-3 py-16 text-center">
      <div className="flex h-20 w-20 items-center justify-center rounded-full bg-brand-100 text-brand-700">
        {icon}
      </div>
      <h3 className="font-display text-xl font-semibold">{title}</h3>
      {subtitle && <p className="max-w-xs text-sm text-slate-600">{subtitle}</p>}
      {action}
    </div>
  );
}
