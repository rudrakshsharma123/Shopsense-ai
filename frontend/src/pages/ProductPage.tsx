import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { Notice, price, spec, stock } from '../features/products/parts'
import { getJson, send } from '../services/api'
import type { Product } from '../types/catalog'

export function ProductPage() {
  const { id = '' } = useParams()
  const { data, isPending, error, refetch } = useQuery({
    queryKey: ['product', id],
    queryFn: () => getJson<Product>(`/products/${encodeURIComponent(id)}`),
    retry: false,
  })
  const add = useMutation({
    mutationFn: (list: 'cart' | 'wishlist') =>
      list === 'cart'
        ? send('PATCH', `/cart/${id}`, { quantity: 1 })
        : send('PUT', `/wishlist/${id}`),
  })
  if (isPending) return <Notice text="Loading product…" />
  if (error)
    return error.message === '404' ? (
      <Notice text="This product does not exist. Go to the store to browse others." />
    ) : (
      <Notice text="The product could not be loaded." retry={() => refetch()} />
    )
  return (
    <article className="max-w-xl">
      <Link to="/" className="text-blue-700 underline">
        All products
      </Link>
      <h1 className="mt-4 text-3xl font-bold">{data.name}</h1>
      <p className="text-sm text-slate-500">{data.is_demo && 'Demo product'}</p>
      <p className="mt-3 text-2xl font-bold">{price(data)}</p>
      <p>{stock(data)}</p>
      <div className="mt-3 flex gap-3">
        <button
          className="rounded-md bg-blue-700 px-4 py-2 text-white disabled:opacity-40"
          disabled={!data.stock_quantity || add.isPending}
          onClick={() => add.mutate('cart')}
        >
          Add to cart
        </button>
        <button className="underline" onClick={() => add.mutate('wishlist')}>
          Save to wishlist
        </button>
      </div>
      <p role="status">{add.isSuccess ? 'Saved.' : add.error?.message}</p>
      <p className="my-4">{data.description}</p>
      <h2 className="font-semibold">Specifications</h2>
      <ul>
        {Object.entries(data.specifications).map(([k, v]) => (
          <li key={k} className="border-b border-slate-300 py-1">
            {spec(k, v)}
          </li>
        ))}
      </ul>
    </article>
  )
}
