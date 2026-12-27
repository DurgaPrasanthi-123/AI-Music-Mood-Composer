export default function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="ocean-card flex flex-col items-center justify-center px-6 py-14 text-center">
      {Icon && (
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
          <Icon className="h-6 w-6" />
        </div>
      )}
      <h3 className="text-base font-semibold text-ink-primary">{title}</h3>
      {description && <p className="mt-1.5 max-w-md text-sm text-ink-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}
