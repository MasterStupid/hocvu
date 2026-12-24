import type { ReactNode } from 'react';
import { safeHttpUrl } from '@/lib/format';

// Safe renderer: text nodes + validated http(s) links; recognises lists, pipe tables, **bold**, `code`, and URLs.
const INLINE_TOKEN_RE = /(\*\*[^*]+\*\*|`[^`]+`|\[[^\]\n]+\]\(https?:\/\/[^\s)]+\)|https?:\/\/[^\s<>()]+)/g;

function trimUrlTrailing(raw: string): { url: string; trailing: string } {
  let url = raw;
  let trailing = '';
  while (url.length > 0 && /[.,;:!?'"”’)\]]$/.test(url)) {
    trailing = url.slice(-1) + trailing;
    url = url.slice(0, -1);
  }
  return { url, trailing };
}

function inline(text: string, key: string): ReactNode[] {
  return text.split(INLINE_TOKEN_RE).filter(Boolean).map((part, i) => {
    const k = `${key}-${i}`;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={k}>{inline(part.slice(2, -2), `${k}b`)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return <code key={k} className="rounded bg-muted px-1 py-0.5 font-mono text-[.86em] text-foreground">{part.slice(1, -1)}</code>;
    }
    const mdLink = part.match(/^\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)$/);
    if (mdLink) {
      const href = safeHttpUrl(mdLink[2]);
      if (href) {
        return (
          <a key={k} href={href} target="_blank" rel="noopener noreferrer" className="text-seal underline underline-offset-2 break-all hover:opacity-80">
            {mdLink[1]}
          </a>
        );
      }
      return <span key={k}>{mdLink[1]}</span>;
    }
    if (/^https?:\/\//i.test(part)) {
      const { url, trailing } = trimUrlTrailing(part);
      const href = safeHttpUrl(url);
      if (href) {
        return (
          <span key={k}>
            <a href={href} target="_blank" rel="noopener noreferrer" className="text-seal underline underline-offset-2 break-all hover:opacity-80">
              {url}
            </a>
            {trailing}
          </span>
        );
      }
    }
    return <span key={k}>{part}</span>;
  });
}
const cells = (line: string) => line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim());
const isDivider = (line = '') => /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$/.test(line);
const ITEM = /^\s*(?:([-•*+])|(\d+)[.)])\s+(.*)$/;

export function RichText({ text, tail }: { text: string; tail?: ReactNode }) {
  const lines = String(text || '').split('\n');
  const blocks: { kind: 'p' | 'other'; node: ReactNode }[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (line.includes('|') && isDivider(lines[i + 1])) {
      const head = cells(line); const rows: string[][] = [];
      i += 2;
      while (i < lines.length && lines[i].includes('|') && lines[i].trim()) rows.push(cells(lines[i++]));
      const k = `t${i}`;
      blocks.push({ kind: 'other', node: (
        <div key={k} className="overflow-x-auto my-2 scroll-thin"><table>
          <thead><tr>{head.map((c, j) => <th key={j}>{inline(c, `${k}h${j}`)}</th>)}</tr></thead>
          <tbody>{rows.map((r, ri) => <tr key={ri}>{r.map((c, j) => <td key={j}>{inline(c, `${k}${ri}-${j}`)}</td>)}</tr>)}</tbody>
        </table></div>
      ) });
      continue;
    }
    const item = line.match(ITEM);
    if (item) {
      const ordered = Boolean(item[2]); const start = ordered ? Number(item[2]) : 1; const items: string[] = [];
      while (i < lines.length) {
        const m = lines[i].match(ITEM);
        if (!m || Boolean(m[2]) !== ordered) break;
        items.push(m[3]); i++;
      }
      const k = `l${i}`;
      const lis = items.map((t, j) => <li key={j}>{inline(t, `${k}-${j}`)}</li>);
      blocks.push({ kind: 'other', node: ordered ? <ol key={k} start={start}>{lis}</ol> : <ul key={k}>{lis}</ul> });
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !ITEM.test(lines[i]) && !(lines[i].includes('|') && isDivider(lines[i + 1]))) para.push(lines[i++]);
    const k = `p${i}`;
    blocks.push({ kind: 'p', node: para.map((p, j) => <span key={j}>{j > 0 && <br />}{inline(p, `${k}-${j}`)}</span>) });
  }
  if (!blocks.length) blocks.push({ kind: 'p', node: null });
  const last = blocks.length - 1;
  return (
    <div className="rich">
      {blocks.map((b, idx) => b.kind === 'p'
        ? <p key={idx}>{b.node}{idx === last && tail ? <> {tail}</> : null}</p>
        : <div key={idx}>{b.node}</div>)}
      {blocks[last].kind !== 'p' && tail ? <p>{tail}</p> : null}
    </div>
  );
}
