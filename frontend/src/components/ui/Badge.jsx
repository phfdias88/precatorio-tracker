import { STATUS_COLORS, STATUS_LABELS } from "../../utils/constants";

const VARIANT_STYLES = {
  default:
    "bg-gray-100 text-gray-700 dark:bg-gray-700 dark:text-gray-300",
  info:
    "bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300",
  success:
    "bg-green-100 text-green-700 dark:bg-green-900/40 dark:text-green-300",
  warning:
    "bg-yellow-100 text-yellow-700 dark:bg-yellow-900/40 dark:text-yellow-300",
  danger:
    "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300",
};

export default function Badge({ status, variant, className = "", children }) {
  // Se recebeu status, usa o comportamento original (para status de precatório)
  if (status) {
    const colors = STATUS_COLORS[status] || STATUS_COLORS.PENDENTE;
    const label = STATUS_LABELS[status] || status;
    return (
      <span
        className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium ${colors.bg} ${colors.text} ${className}`}
      >
        {children || label}
      </span>
    );
  }

  // Se recebeu variant, usa o estilo genérico
  const variantStyle = VARIANT_STYLES[variant] || VARIANT_STYLES.default;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium ${variantStyle} ${className}`}
    >
      {children}
    </span>
  );
}
