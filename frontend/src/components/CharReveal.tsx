interface CharRevealProps {
  text: string
  className?: string
  as?: 'h1' | 'h2'
}

export function CharReveal({
  text,
  className = '',
  as: Tag = 'h1',
}: CharRevealProps) {
  return (
    <Tag className={`char-reveal-heading ${className}`.trim()} aria-label={text}>
      {Array.from(text).map((char, idx) => (
        <span
          key={`${idx}-${char}`}
          className="char-reveal"
          aria-hidden="true"
          style={{ animationDelay: `${idx * 13}ms` }}
        >
          {char === ' ' ? '\u00A0' : char}
        </span>
      ))}
    </Tag>
  )
}
