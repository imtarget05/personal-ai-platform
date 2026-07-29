import { PROVIDER_INFO, PROVIDER_MODELS, PROVIDER_DEFAULT_MODELS } from '../config/models';

/* ═══════════════════════════════════════════════════════════════
   ProviderBadge — Màu sắc riêng biệt cho từng AI provider
   ═══════════════════════════════════════════════════════════════ */

export default function ProviderBadge({ provider, model, size = 'sm' }) {
  const info = PROVIDER_INFO[provider] || { label: provider || 'unknown', colorClass: 'muted', icon: '❓' };
  const badgeClass = `badge-${info.colorClass}`;
  const sizeClass = size === 'xs' ? 'badge-xs' : '';

  const displayName = model
    ? `${info.label} · ${model.split('/').pop()}`
    : info.label;

  return (
    <span className={`badge ${badgeClass} ${sizeClass}`} title={`${info.label}${model ? ' · ' + model : ''}`}>
      <span>{info.icon}</span>
      <span>{displayName}</span>
    </span>
  );
}
