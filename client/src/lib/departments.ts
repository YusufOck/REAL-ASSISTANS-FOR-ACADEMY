import axios, { type AxiosRequestConfig } from 'axios';
import { api, getAll } from './api.ts';

export interface DepartmentOption { department_id: number; name: string }

function validateDepartments(value: unknown): DepartmentOption[] {
  if (!Array.isArray(value)) throw new Error('Invalid department catalog.');
  const ids = new Set<number>();
  return value.map(row => {
    if (!Number.isSafeInteger(row?.department_id) || row.department_id <= 0 || typeof row.name !== 'string' || !row.name.trim() || ids.has(row.department_id)) throw new Error('Invalid department catalog.');
    ids.add(row.department_id);
    return { department_id: row.department_id as number, name: row.name as string };
  });
}

// The deployment's database-derived catalog is available while Render wakes.
// Every visit also refreshes from Django; a live response always wins the race.
export async function loadRegistrationDepartments(
  onUpdate: (departments: DepartmentOption[]) => void,
  config: AxiosRequestConfig = {},
): Promise<void> {
  let delivered = false;
  let liveSucceeded = false;
  const deliver = (rows: DepartmentOption[]) => {
    if (config.signal?.aborted) return;
    delivered = true;
    onUpdate(rows);
  };
  const snapshot = axios.get('/department-catalog.json', {
    signal: config.signal, timeout: 4000, withCredentials: false,
  }).then(({ data }) => {
    const expected = new URL(api.defaults.baseURL || '/backend/api', window.location.origin).href.replace(/\/+$/, '');
    if (data?.schema_version !== 1 || data.api_base_url !== expected || !Number.isFinite(Date.parse(data.generated_at))) throw new Error('Invalid department catalog source.');
    const rows = validateDepartments(data.departments);
    if (!rows.length) throw new Error('Empty deployment catalog.');
    if (!liveSucceeded) deliver(rows);
  });
  const live = getAll<DepartmentOption>('/departments/', { timeout: 90000, ...config }).then(rows => {
    const valid = validateDepartments(rows);
    liveSucceeded = true;
    deliver(valid);
  });
  const outcomes = await Promise.allSettled([snapshot, live]);
  if (!delivered && !config.signal?.aborted && outcomes[1].status === 'rejected') throw outcomes[1].reason;
}
