import { useState } from "react";
import type { TableResponse } from "../types";
import "./ResultTable.css";

interface Props { data: TableResponse; }

const HIDDEN_COLUMNS = new Set(["category", "founded", "key_people"]);

function fmt(col: string) {
  return col.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

export function ResultTable({ data }: Props) {
  const { entities } = data;
  const columns = data.columns.filter((col) => !HIDDEN_COLUMNS.has(col));
  const [sortCol, setSortCol] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [hovSrc, setHovSrc] = useState<string | null>(null);

  function toggleSort(col: string) {
    if (sortCol === col) setSortDir(d => d === "asc" ? "desc" : "asc");
    else { setSortCol(col); setSortDir("asc"); }
  }

  const sorted = [...entities].sort((a, b) => {
    if (!sortCol) return 0;
    const av = a.attributes[sortCol]?.value ?? "";
    const bv = b.attributes[sortCol]?.value ?? "";
    return sortDir === "asc" ? av.localeCompare(bv) : bv.localeCompare(av);
  });

  return (
    <div className="table-wrap">
      <div className="table-scroll">
        <table className="rtable">
          <thead>
            <tr>
              <th className="col-num">#</th>
              {columns.map(col => (
                <th key={col} className="sortable" onClick={() => toggleSort(col)}>
                  {fmt(col)}
                  <span className="sort-icon">
                    {sortCol === col ? (sortDir === "asc" ? "↑" : "↓") : "↕"}
                  </span>
                </th>
              ))}
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((entity, i) => {
              const srcUrl =
                entity.attributes["name"]?.source_url ||
                Object.values(entity.attributes)[0]?.source_url || "#";
              const hostname = (() => {
                try { return new URL(srcUrl).hostname.replace("www.", ""); }
                catch { return srcUrl; }
              })();

              return (
                <tr key={i} className={hovSrc === srcUrl ? "hl" : ""}>
                  <td className="col-num">{i + 1}</td>
                  {columns.map(col => {
                    const cell = entity.attributes[col];
                    return (
                      <td key={col}
                        onMouseEnter={() => cell && setHovSrc(cell.source_url)}
                        onMouseLeave={() => setHovSrc(null)}>
                        {cell
                          ? <span className="cv">{cell.value}</span>
                          : <span className="ce">—</span>}
                      </td>
                    );
                  })}
                  <td>
                    <a href={srcUrl} target="_blank" rel="noopener noreferrer" className="src-link">
                      <span className="src-dot" />{hostname}
                    </a>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="table-hint">Hover a cell to highlight rows from the same source · Click headers to sort</p>
    </div>
  );
}
