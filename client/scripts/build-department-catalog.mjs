import { writeFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { resolve, dirname } from 'node:path';

// Only public reference data is published. A failed fetch fails the deployment;
// it must never ship fabricated departments or an older local generated file.
export async function buildDepartmentCatalog(origin, fetcher = fetch) {
  const apiBase = origin?.trim().replace(/\/+$/, '');
  if (!apiBase || !apiBase.startsWith('https://')) throw new Error('An HTTPS VITE_API_URL is required.');
  const base = apiBase.endsWith('/api') ? apiBase : `${apiBase}/api`;
  const first = new URL(`${base}/departments/`);
  if (first.username || first.password || first.search || first.hash) throw new Error('Invalid public API URL.');
  const visited = new Set();
  const departments = [];
  const ids = new Set();
  let url = first;
  let count;
  while (url) {
    if (visited.has(url.href) || visited.size >= 100) throw new Error('Invalid department pagination.');
    visited.add(url.href);
    const response = await fetcher(url.href, { redirect: 'error', signal: AbortSignal.timeout(90000), headers: { Accept: 'application/json' } });
    if (!response.ok) throw new Error(`Department catalog source returned HTTP ${response.status}.`);
    const data = await response.json();
    const rows = Array.isArray(data) ? data : data?.results;
    if (!Array.isArray(rows)) throw new Error('Invalid department source response.');
    if (!Array.isArray(data)) {
      if (!Number.isSafeInteger(data.count) || data.count < 0 || (count !== undefined && count !== data.count)) throw new Error('Inconsistent department count.');
      count = data.count;
    }
    for (const row of rows) {
      if (!Number.isSafeInteger(row?.department_id) || row.department_id <= 0 || typeof row.name !== 'string' || !row.name.trim() || ids.has(row.department_id)) throw new Error('Invalid or duplicate department.');
      ids.add(row.department_id);
      departments.push({ department_id: row.department_id, name: row.name });
    }
    const next = !Array.isArray(data) && data.next;
    url = next ? new URL(next, first) : null;
    if (url && (url.origin !== first.origin || url.pathname !== first.pathname || url.username || url.password || url.hash)) throw new Error('Department pagination changed its source.');
  }
  if (count !== undefined && count !== departments.length) throw new Error('Incomplete department catalog.');
  if (!departments.length) throw new Error('No departments are available to publish.');
  return { schema_version: 1, generated_at: new Date().toISOString(), api_base_url: base, departments };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const catalog = await buildDepartmentCatalog(process.env.VITE_API_URL);
  const output = fileURLToPath(new URL('../public/department-catalog.json', import.meta.url));
  await mkdir(dirname(output), { recursive: true });
  await writeFile(output, `${JSON.stringify(catalog)}\n`);
  console.log(`Published ${catalog.departments.length} departments from the live public API.`);
}
