import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Notice, price } from '../features/products/parts'
import { getJson } from '../services/api'
import type { Product } from '../types/catalog'

type Result = {
  mode: string
  note: string | null
  results: { product: Product; similarity: number }[]
  keyword_results: Product[]
  only_semantic: string[]
}

export function SmartSearchPage() {
  const [q, setQ] = useState('')
  const [asked, setAsked] = useState('')
  const result = useQuery({
    queryKey: ['smart', asked],
    queryFn: () => getJson<Result>(`/ai/semantic-search?q=${encodeURIComponent(asked)}`),
    enabled: asked.length >= 2,
    retry: false,
  })
  const list = (items: Product[], mark?: string[]) => (
    <ul>
      {items.length === 0 && <li>No matches.</li>}
      {items.map((p) => (
        <li key={p.id}>
          <Link to={`/products/${p.id}`} className="underline">
            {p.name}
          </Link>{' '}
          {price(p)} {mark?.includes(p.id) && <b>(only smart search)</b>}
        </li>
      ))}
    </ul>
  )
  return (
    <div>
      <form
        className="mb-4 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setAsked(q.trim())
        }}
      >
        <input
          className="flex-1"
          aria-label="Describe what you want"
          placeholder="Describe what you want, e.g. quiet for my commute"
          maxLength={200}
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <button className="rounded-md bg-blue-700 px-4 text-white">Search</button>
      </form>
      {result.isFetching && <Notice text="Searching…" />}
      {result.isError && <Link to="/account">Log in to use smart search</Link>}
      {result.data && (
        <>
          {result.data.note && <p role="status">{result.data.note}</p>}
          <div className="grid gap-6 sm:grid-cols-2">
            <section>
              <h2 className="font-bold">Smart search (meaning)</h2>
              {list(
                result.data.results.map((r) => r.product),
                result.data.only_semantic,
              )}
            </section>
            <section>
              <h2 className="font-bold">Keyword search (exact text)</h2>
              {list(result.data.keyword_results)}
            </section>
          </div>
        </>
      )}
    </div>
  )
}
