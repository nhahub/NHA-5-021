import { useState } from 'react';
import { Button } from './primitives.jsx';

export default function DataTable({ caption, headers, rows, pageSize = 20,
  regionClass = 'dataset-table-scroll', tableClass = 'analytics-table' }) {
  const [page, setPage] = useState(0);
  const pages = Math.max(1, Math.ceil(rows.length / pageSize));
  const shown = Math.min(page, pages - 1);
  return (
    <>
      <div className={regionClass} role="region" aria-label={caption} tabIndex={0}>
        <table className={tableClass}>
          <caption>{caption}</caption>
          <thead><tr>{headers.map((header, i) => <th scope="col" key={i}>{header}</th>)}</tr></thead>
          <tbody>{rows.slice(shown * pageSize, (shown + 1) * pageSize).map((row, i) =>
            <tr key={i}>{row.map((cell, j) => j === 0 ? <th scope="row" key={j}>{cell}</th> : <td key={j}>{cell}</td>)}</tr>)}</tbody>
        </table>
      </div>
      {pages > 1 && <div className="actions dashboard-pagination">
        <Button variant="secondary" disabled={!shown} onClick={() => setPage(shown - 1)}>Previous</Button>
        <span role="status">Page {shown + 1} of {pages}</span>
        <Button variant="secondary" disabled={shown >= pages - 1} onClick={() => setPage(shown + 1)}>Next</Button>
      </div>}
    </>
  );
}
