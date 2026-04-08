import type { ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  keyField: string;
  emptyMessage?: string;
  maxHeight?: number;
}

export function DataTable<T extends Record<string, unknown>>({
  columns,
  data,
  keyField,
  emptyMessage = "No data available.",
  maxHeight,
}: DataTableProps<T>) {
  if (data.length === 0) {
    return <p className="empty">{emptyMessage}</p>;
  }

  const table = (
    <table className="mini-table">
      <thead>
        <tr>
          {columns.map((col) => (
            <th key={col.key}>{col.header}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {data.map((row) => (
          <tr key={String(row[keyField])}>
            {columns.map((col) => (
              <td key={col.key}>
                {col.render ? col.render(row) : (String(row[col.key] ?? "-"))}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );

  if (maxHeight) {
    return (
      <div className="table-scroll-wrap" style={{ maxHeight }}>
        {table}
      </div>
    );
  }
  return <div className="table-scroll-wrap">{table}</div>;
}
