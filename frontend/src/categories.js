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

export function splitCategories(raw) {
  if (!raw || typeof raw !== 'string') return [];
  return raw
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

const GROUP_KEYS = new Set(GROUPS.map((g) => g.key));

export function categoryGroupsFor(campusData, rawCategory) {
  const map = campusData?.category_groups || {};
  const cats = splitCategories(rawCategory);
  const groups = [];
  for (const cat of cats) {
    const g = map[cat] || (GROUP_KEYS.has(cat) ? cat : 'other');
    if (!groups.includes(g)) groups.push(g);
  }
  return groups;
}

// Group of a node: its own category, else its building's category; unknown categories are "other".
export function nodeGroup(campusData, node) {
  const building = node.building ? campusData.buildings.find((b) => b.id === node.building) : null;
  const groups = categoryGroupsFor(campusData, node.category || building?.category);
  return groups[0] || null;
}

// Named buildings and places of the campus, grouped: {groupKey: [item, ...]}.
// Buildings appear in every category group they belong to (multi-category support).
export function placesByGroup(campusData) {
  const result = {};
  for (const b of campusData?.buildings || []) {
    if (!pickText(b.name)) continue;
    const groups = categoryGroupsFor(campusData, b.category);
    for (const group of groups) {
      (result[group] ||= []).push({
        kind: 'building',
        id: b.id,
        building: b.id,
        name: b.name,
        category: b.category,
      });
    }
  }
  for (const node of campusData?.nodes || []) {
    if (!pickText(node.name) || !['room', 'facility', 'toilet'].includes(node.type)) continue;
    const building = node.building ? campusData.buildings.find((b) => b.id === node.building) : null;
    const groups = categoryGroupsFor(campusData, node.category || building?.category);
    for (const group of groups) {
      (result[group] ||= []).push({ ...node, kind: 'node' });
    }
  }
  return result;
}
