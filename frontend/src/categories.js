// Category groups: the eight category buttons. Which category belongs to which group comes from the
// backend (GET /api/campus -> category_groups, built from backend/services/categories.py), so the mapping
// lives in one place; this file only knows the groups' order, icons and label keys.
import { pickText, t } from './i18n.js';

export const GROUPS = [
  { key: 'academic', icon: 'graduation-cap' },
  { key: 'administration', icon: 'briefcase' },
  { key: 'library', icon: 'book' },
  { key: 'accommodation', icon: 'bed' },
  { key: 'food_beverage', icon: 'utensils' },
  { key: 'facilities', icon: 'building' },
  { key: 'transport', icon: 'bus' },
  { key: 'other', icon: 'ellipsis' },
];

export const groupLabel = (key) => t(`group.${key}`);
export const groupIcon = (key) => GROUPS.find((g) => g.key === key)?.icon || 'location-dot';

// Group of a node: its own category, else its building's category; unknown categories are "other".
export function nodeGroup(campusData, node) {
  const map = campusData?.category_groups || {};
  const building = node.building ? campusData.buildings.find((b) => b.id === node.building) : null;
  const category = node.category || building?.category;
  if (!category) return null;
  return map[category] || 'other';
}

// Named places of the campus, grouped: {groupKey: [node, ...]} (only groups that have places).
export function placesByGroup(campusData) {
  const result = {};
  for (const node of campusData?.nodes || []) {
    if (!pickText(node.name) || !['room', 'facility', 'toilet'].includes(node.type)) continue;
    const group = nodeGroup(campusData, node);
    if (!group) continue;
    (result[group] ||= []).push(node);
  }
  return result;
}
