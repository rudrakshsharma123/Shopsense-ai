import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { send } from '../../services/api'
import type { Product } from '../../types/catalog'
import { price } from './parts'

export function Recommended() {
  const { data } = useQuery({
    queryKey: ['recommended'],
    queryFn: () =>
      send<{
        items: { product: Product; score: number; reasons: string[] }[]
        note: string | null
      }>('POST', '/ai/recommendations', { limit: 4 }),
    retry: false,
  })
  if (!data?.items.length) return null
  return (
    <section className="mb-6" aria-label="Recommended for you">
      <h2 className="font-bold">Recommended for you</h2>
      {data.note && <p className="text-sm">{data.note}</p>}
      <div className="grid gap-3 sm:grid-cols-4">
        {data.items.map(({ product, score, reasons }) => (
          <Link key={product.id} to={`/products/${product.id}`} className="rounded-lg bg-white p-3">
            <b>{product.name}</b> {price(product)}
            <p className="text-xs">
              Score {score}: {reasons.join(', ')}
            </p>
          </Link>
        ))}
      </div>
    </section>
  )
}
