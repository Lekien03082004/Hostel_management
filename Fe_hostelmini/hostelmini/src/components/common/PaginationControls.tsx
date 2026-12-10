import React from 'react';

interface PaginationControlsProps {
  currentPage: number;
  totalItems: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

export const PaginationControls: React.FC<PaginationControlsProps> = ({
  currentPage,
  totalItems,
  pageSize,
  onPageChange,
}) => {
  const totalPages = Math.ceil(totalItems / pageSize);
  React.useEffect(() => {
    if (totalPages > 0 && currentPage > totalPages) onPageChange(totalPages);
  }, [currentPage, onPageChange, totalPages]);
  if (totalPages <= 1) return null;

  const start = (currentPage - 1) * pageSize + 1;
  const end = Math.min(currentPage * pageSize, totalItems);

  return (
    <nav aria-label="Phân trang danh sách" className="flex flex-col gap-3 rounded-2xl border border-[#E3DDD2] bg-white px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-xs text-stone-500">Hiển thị <span className="font-semibold text-stone-800">{start}–{end}</span> trên <span className="font-semibold text-stone-800">{totalItems}</span> mục</p>
      <div className="flex items-center justify-center gap-1.5">
        <button type="button" onClick={() => onPageChange(currentPage - 1)} disabled={currentPage === 1} aria-label="Trang trước" className="rounded-lg border border-stone-200 px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-50 disabled:cursor-not-allowed disabled:opacity-40">Trước</button>
        {Array.from(
          new Set([1, ...Array.from({ length: 5 }, (_, index) => currentPage - 2 + index).filter((page) => page > 1 && page < totalPages), totalPages]),
        ).map((page) => (
          <button key={page} type="button" onClick={() => onPageChange(page)} aria-current={page === currentPage ? 'page' : undefined} aria-label={`Trang ${page}`} className={`h-8 min-w-8 rounded-lg px-2 text-xs font-semibold ${page === currentPage ? 'bg-stone-950 text-white' : 'border border-stone-200 text-stone-700 hover:bg-stone-50'}`}>{page}</button>
        ))}
        <button type="button" onClick={() => onPageChange(currentPage + 1)} disabled={currentPage === totalPages} aria-label="Trang sau" className="rounded-lg border border-stone-200 px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-50 disabled:cursor-not-allowed disabled:opacity-40">Sau</button>
      </div>
    </nav>
  );
};
