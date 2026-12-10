export interface PaginatedResponse<T> {
  results: T[];
  next: string | null;
}

export async function fetchAllPages<T>(
  fetchPage: (page: number) => Promise<{ data: T[] | PaginatedResponse<T> }>,
): Promise<T[]> {
  const records: T[] = [];
  let page = 1;

  while (true) {
    const { data } = await fetchPage(page);
    if (Array.isArray(data)) {
      records.push(...data);
      break;
    }

    records.push(...(data.results || []));
    if (!data.next) break;
    page += 1;
  }

  return records;
}
