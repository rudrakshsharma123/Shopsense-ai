import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Cable,
  Headphones,
  Heart,
  Laptop,
  ShoppingCart,
  Smartphone,
  Star,
  Watch,
} from 'lucide-react'
import { useState, type MouseEvent } from 'react'
import { useToast } from '../../components/Toast'
import { Link } from 'react-router'
import { send } from '../../services/api'
import type { Product } from '../../types/catalog'

const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
})

export const price = (p: Product) => inr.format(p.price_minor / 100)

export const spec = (key: string, value: Product['specifications'][string]) =>
  `${key.replaceAll('_', ' ')}: ${value === null ? 'not specified' : value === true ? 'yes' : value === false ? 'no' : value}`

export const stock = (p: Product) =>
  p.stock_quantity === 0 ? 'Out of stock' : p.stock_quantity < 10 ? 'Low stock' : 'In stock'

export const VISUAL = {
  laptops: [Laptop, 'from-indigo-500 to-violet-600'],
  smartphones: [Smartphone, 'from-sky-500 to-blue-600'],
  headphones: [Headphones, 'from-rose-500 to-orange-500'],
  smartwatches: [Watch, 'from-emerald-500 to-teal-600'],
  accessories: [Cable, 'from-amber-500 to-orange-600'],
} as const

export const CATEGORY_ICON = Object.fromEntries(Object.entries(VISUAL).map(([k, v]) => [k, v[0]]))

export function Stars({ value }: { value: number | null }) {
  if (value === null) return <span className="text-xs text-slate-400">No ratings yet</span>
  return (
    <span
      className="flex items-center gap-0.5 text-amber-500"
      aria-label={`Rated ${value} out of 5`}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          size={14}
          fill={n <= Math.round(value) ? 'currentColor' : 'none'}
          aria-hidden
        />
      ))}
      <span className="ml-1 text-xs text-slate-600">{value}</span>
    </span>
  )
}

export function ProductCard({ product }: { product: Product }) {
  const client = useQueryClient()
  const toast = useToast()
  const [saved, setSaved] = useState(false)
  const [Icon, tone] = VISUAL[product.category as keyof typeof VISUAL] ?? VISUAL.accessories
  const act = useMutation({
    mutationFn: (kind: 'cart' | 'wishlist') =>
      kind === 'cart'
        ? send('PATCH', `/cart/${product.id}`, { quantity: 1 })
        : send('PUT', `/wishlist/${product.id}`),
    onSuccess: (_, kind) => {
      client.invalidateQueries({ queryKey: ['cart'] })
      if (kind === 'wishlist') setSaved(true)
      toast(kind === 'cart' ? `${product.name} added to cart` : `${product.name} saved to wishlist`)
    },
    onError: (e) => toast(e.message === 'Please log in' ? 'Log in first to do that' : e.message),
  })
  const tilt = (e: MouseEvent<HTMLElement>) => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const r = e.currentTarget.getBoundingClientRect()
    const x = (e.clientX - r.left) / r.width - 0.5
    const y = (e.clientY - r.top) / r.height - 0.5
    e.currentTarget.style.transform = `perspective(900px) rotateY(${x * 8}deg) rotateX(${-y * 8}deg) translateY(-4px)`
  }
  const out = product.stock_quantity === 0
  return (
    <article
      onMouseMove={tilt}
      onMouseLeave={(e) => (e.currentTarget.style.transform = '')}
      className="rise group flex flex-col overflow-hidden rounded-2xl bg-white shadow-sm ring-1 ring-slate-200 transition-[transform,box-shadow] duration-150 hover:shadow-2xl"
    >
      <Link to={`/products/${product.id}`} className="flex-1">
        <div
          className={`relative grid h-36 place-items-center overflow-hidden bg-gradient-to-br ${tone}`}
        >
          <div
            className="absolute -right-6 -top-6 h-24 w-24 rounded-full bg-white/20"
            aria-hidden
          />
          <Icon
            size={56}
            className="text-white/90 transition duration-300 group-hover:scale-125 group-hover:-rotate-6"
            aria-hidden
          />
          <span className="absolute left-3 top-3 rounded-full bg-white/25 px-2 py-0.5 text-xs text-white">
            Demo product
          </span>
        </div>
        <div className="p-4">
          <p className="text-xs uppercase tracking-wide text-slate-500">{product.brand}</p>
          <h2 className="font-semibold">{product.name}</h2>
          <Stars value={product.rating} />
          <ul className="my-2 text-sm text-slate-600">
            {Object.entries(product.specifications)
              .slice(0, 3)
              .map(([k, v]) => (
                <li key={k}>{spec(k, v)}</li>
              ))}
          </ul>
        </div>
      </Link>
      <div className="px-4 pb-4">
        <div className="flex items-center justify-between">
          <p className="text-xl font-bold">{price(product)}</p>
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${out ? 'bg-red-100 text-red-700' : product.stock_quantity < 10 ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'}`}
          >
            {stock(product)}
          </span>
        </div>
        <div className="mt-3 flex gap-2">
          <button
            disabled={out || act.isPending}
            onClick={() => act.mutate('cart')}
            className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-indigo-600 py-2 text-sm font-medium text-white transition hover:bg-indigo-700 active:scale-95 disabled:opacity-40"
          >
            <ShoppingCart size={16} aria-hidden /> Add to cart
          </button>
          <button
            aria-label={`Save ${product.name} to wishlist`}
            aria-pressed={saved}
            onClick={() => act.mutate('wishlist')}
            className={`rounded-xl border px-3 transition active:scale-90 ${saved ? 'border-rose-300 bg-rose-50 text-rose-600' : 'border-slate-300 hover:bg-rose-50 hover:text-rose-600'}`}
          >
            <Heart size={16} fill={saved ? 'currentColor' : 'none'} aria-hidden />
          </button>
        </div>
      </div>
    </article>
  )
}

export function Notice({ text, retry }: { text: string; retry?: () => void }) {
  return (
    <div role="status" className="py-16 text-center">
      <p>{text}</p>
      {retry && (
        <button onClick={retry} className="mt-3 font-medium text-blue-700 underline">
          Try again
        </button>
      )}
    </div>
  )
}
