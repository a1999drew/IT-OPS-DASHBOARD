const TONE_MAP = {
  // tickets
  open: "info",
  in_progress: "warn",
  resolved: "good",
  closed: "neutral",
  // priority
  low: "neutral",
  medium: "info",
  high: "warn",
  critical: "critical",
  // devices
  online: "good",
  offline: "critical",
  degraded: "warn",
  // backups
  pending: "neutral",
  running: "warn",
  success: "good",
  failed: "critical",
  // alerts
  info: "info",
  warning: "warn",
};

export default function StatusBadge({ value, prefix }) {
  if (!value) return null;
  const tone = TONE_MAP[value] || "neutral";
  const label = String(value).replace(/_/g, " ");
  return <span className={`badge badge-${tone}`}>{prefix ? `${prefix} ${label}` : label}</span>;
}
