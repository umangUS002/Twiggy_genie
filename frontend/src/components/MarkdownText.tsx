import React from 'react'

/** Safe, lightweight Markdown renderer (no raw HTML injection, zero extra deps). */
export function MarkdownText({ text }: { text: string }) {
  if (!text) return null

  const renderInline = (line: string, keyPrefix: string): React.ReactNode[] => {
    const nodes: React.ReactNode[] = []
    // Matches **bold**, `code`, or *italic*
    const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)/g
    let lastIndex = 0
    let match: RegExpExecArray | null
    let i = 0

    while ((match = pattern.exec(line)) !== null) {
      if (match.index > lastIndex) {
        nodes.push(line.slice(lastIndex, match.index))
      }
      const token = match[0]
      if (token.startsWith('**') && token.endsWith('**')) {
        nodes.push(
          <strong key={`${keyPrefix}-b-${i++}`} className="font-bold text-slate-900">
            {token.slice(2, -2)}
          </strong>
        )
      } else if (token.startsWith('`') && token.endsWith('`')) {
        nodes.push(
          <code
            key={`${keyPrefix}-c-${i++}`}
            className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[0.9em] text-slate-800"
          >
            {token.slice(1, -1)}
          </code>
        )
      } else if (token.startsWith('*') && token.endsWith('*')) {
        nodes.push(
          <em key={`${keyPrefix}-i-${i++}`} className="italic">
            {token.slice(1, -1)}
          </em>
        )
      }
      lastIndex = pattern.lastIndex
    }
    if (lastIndex < line.length) {
      nodes.push(line.slice(lastIndex))
    }
    return nodes
  }

  const lines = text.split('\n')
  const elements: React.ReactNode[] = []
  let listItems: React.ReactNode[] = []
  let listType: 'ul' | 'ol' | null = null

  const flushList = (key: string) => {
    if (!listType || listItems.length === 0) return
    if (listType === 'ul') {
      elements.push(
        <ul key={key} className="my-1.5 list-disc space-y-1 pl-5">
          {listItems}
        </ul>
      )
    } else {
      elements.push(
        <ol key={key} className="my-1.5 list-decimal space-y-1 pl-5">
          {listItems}
        </ol>
      )
    }
    listItems = []
    listType = null
  }

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim()
    if (!trimmed) {
      flushList(`list-${idx}`)
      return
    }

    const heading = trimmed.match(/^(#{1,3})\s+(.+)$/)
    if (heading) {
      flushList(`list-${idx}`)
      elements.push(
        <p key={`h-${idx}`} className="mt-2 font-extrabold text-slate-900">
          {renderInline(heading[2], `h-${idx}`)}
        </p>
      )
      return
    }

    const bullet = trimmed.match(/^[-*•]\s+(.+)$/)
    if (bullet) {
      if (listType && listType !== 'ul') flushList(`list-${idx}`)
      listType = 'ul'
      listItems.push(<li key={`li-${idx}`}>{renderInline(bullet[1], `li-${idx}`)}</li>)
      return
    }

    const numbered = trimmed.match(/^\d+\.\s+(.+)$/)
    if (numbered) {
      if (listType && listType !== 'ol') flushList(`list-${idx}`)
      listType = 'ol'
      listItems.push(<li key={`li-${idx}`}>{renderInline(numbered[1], `li-${idx}`)}</li>)
      return
    }

    flushList(`list-${idx}`)
    elements.push(
      <p key={`p-${idx}`} className={idx > 0 ? 'mt-1.5' : ''}>
        {renderInline(rawLine, `p-${idx}`)}
      </p>
    )
  })
  flushList('list-end')

  return <div className="space-y-0.5">{elements}</div>
}
