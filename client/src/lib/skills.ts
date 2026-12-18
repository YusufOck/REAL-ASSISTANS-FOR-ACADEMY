export function normalizeSkills(value: unknown): Record<string, number> {
  const candidate = Array.isArray(value) ? value.find(item => item && typeof item === 'object' && !Array.isArray(item)) : value;
  if (!candidate || typeof candidate !== 'object') return {};
  return Object.fromEntries(Object.entries(candidate).filter((entry): entry is [string, number] => typeof entry[1] === 'number' && Number.isFinite(entry[1]) && entry[1] >= 0 && entry[1] <= 100));
}
