// Apply a campus's branding: theme colours as CSS variables, page title, logo.
import { pickText } from '../i18n.js';
import { el, icon } from './dom.js';

const HEX = /^#([0-9a-f]{6})$/i;
const DEFAULT_BRAND = '#22d3ee';
const DEFAULT_ACCENT = '#3b82f6';

function hexToRgb(hex, fallback) {
  const m = HEX.exec(hex || '') || HEX.exec(fallback);
  const n = parseInt(m[1], 16);
  return `${(n >> 16) & 255} ${(n >> 8) & 255} ${n & 255}`;
}

// Theme colours from branding (validated, so a bad value can never inject CSS).
export function applyTheme(branding) {
  const root = document.documentElement.style;
  root.setProperty('--brand-rgb', hexToRgb(branding?.primary_color, DEFAULT_BRAND));
  root.setProperty('--accent-rgb', hexToRgb(branding?.accent_color, DEFAULT_ACCENT));
}

export function campusName(summaryOrBranding) {
  return pickText(summaryOrBranding?.name) || summaryOrBranding?.short_name || 'UniVector';
}

// Logo <img> from logo_url, or a graduation-cap tile when the campus has no logo.
export function logoNode(logoUrl, alt, sizeClass = 'w-8 h-8') {
  if (logoUrl) {
    return el('img', { src: logoUrl, alt, class: `${sizeClass} rounded-lg object-contain bg-white/10` });
  }
  return el('div', {
    class: `${sizeClass} rounded-lg bg-gradient-to-br from-brand to-accent flex items-center justify-center shadow-lg shadow-brand/20`,
  }, [icon('graduation-cap', 'text-white text-sm')]);
}
