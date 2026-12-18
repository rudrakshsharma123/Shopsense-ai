import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronRight, Heart, Minus, Plus, ShoppingCart, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { useToast } from '../components/Toast'
import { Notice, ProductCard, Stars, VISUAL, price, stock } from '../features/products/parts'
import { getJson, send } from '../services/api'
import type { Product } from '../types/catalog'

type Reviews = {
  count: number
  average: number | null
  items: { id: string; rating: number; text: string; author: string }[]
}
const TABS = ['Overview', 'Specifications', 'Reviews'] as const

export function ProductPage() {
  const { id = '' } = useParams()
  const client = useQueryClient()
  const toast = useToast()
  const [qty, setQty] = useState(1)
  const [saved, setSaved] = useState(false)
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview')
  const product = useQuery({
    queryKey: ['product', id],
    queryFn: () => getJson<Product>(`/products/${encodeURIComponent(id)}`),
    retry: false,
  })
  const reviews = useQuery({
    queryKey: ['reviews', id],
    queryFn: () => getJson<Reviews>(`/products/${encodeURIComponent(id)}/reviews`),
  })
  const similar = useQuery({
    queryKey: ['similar', id],
    queryFn: () => getJson<{ basis: string; items: Product[] }>(`/products/${id}/similar`),
  })
  const act = useMutation({
    mutationFn: (kind: 'cart' | 'wishlist') =>
      kind === 'cart'
        ? send('PATCH', `/cart/${id}`, { quantity: qty })
        : send('PUT', `/wishlist/${id}`),
    onSuccess: (_, kind) => {
      client.invalidateQueries({ queryKey: ['cart'] })
      if (kind === 'wishlist') setSaved(true)
      toast(kind === 'cart' ? `${qty} × ${product.data?.name} added to cart` : 'Saved to wishlist')
    },
    onError: (e) => toast(e.message === 'Please log in' ? 'Log in first to do that' : e.message),
  })
  if (product.isPending) return <div className="h-96 animate-pulse rounded-3xl bg-slate-200" />
  if (product.error)
    return product.error.message === '404' ? (
      <Notice text="This product does not exist. Go to the store to browse others." />
    ) : (
      <Notice text="The product could not be loaded." retry={() => product.refetch()} />
    )
  const p = product.data
  const [Icon, tone] = VISUAL[p.category as keyof typeof VISUAL] ?? VISUAL.accessories
  const max = Math.min(10, p.stock_quantity)
  const specs = Object.entries(p.specifications)
  const r = reviews.data

  return (
    <article>
      <nav aria-label="Breadcrumb" className="mb-4 flex items-center gap-1 text-sm text-slate-500">
        <Link to="/" className="hover:underline">
          Store
        </Link>
        <ChevronRight size={14} aria-hidden />
        <Link to={`/?category=${p.category}`} className="capitalize hover:underline">
          {p.category}
        </Link>
        <ChevronRight size={14} aria-hidden />
        <span className="text-slate-900">{p.name}</span>
      </nav>

      <div className="rise grid gap-8 lg:grid-cols-2">
        <div
          className={`relative grid min-h-80 place-items-center overflow-hidden rounded-3xl bg-gradient-to-br ${tone}`}
        >
          <div
            className="blob absolute -left-10 -top-10 h-64 w-64 rounded-full bg-white/25 blur-2xl"
            aria-hidden
          />
          <div
            className="blob absolute -bottom-16 right-0 h-64 w-64 rounded-full bg-black/10 blur-2xl"
            aria-hidden
          />
          <Icon size={160} className="float relative text-white drop-shadow-2xl" aria-hidden />
          <span className="absolute left-4 top-4 rounded-full bg-white/25 px-3 py-1 text-xs font-medium text-white">
            Demo product · illustrative
          </span>
        </div>

        <div className="flex flex-col gap-4">
          <p className="text-sm font-medium uppercase tracking-widest text-indigo-600">{p.brand}</p>
          <h1 className="text-4xl font-extrabold tracking-tight">{p.name}</h1>
          <div className="flex items-center gap-3">
            <Stars value={r?.average ?? null} />
            {r && r.count > 0 && (
              <button className="text-sm underline" onClick={() => setTab('Reviews')}>
                {r.count} demo reviews
              </button>
            )}
          </div>
          <p className="text-4xl font-bold">{price(p)}</p>
          <p
            className={`w-fit rounded-full px-3 py-1 text-sm font-medium ${p.stock_quantity === 0 ? 'bg-red-100 text-red-700' : p.stock_quantity < 10 ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'}`}
          >
            {p.stock_quantity > 0 && p.stock_quantity < 10
              ? `Only ${p.stock_quantity} left`
              : stock(p)}
          </p>

          <div className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
            <div className="flex flex-wrap items-center gap-3">
              <div
                className="flex items-center rounded-xl border border-slate-300"
                role="group"
                aria-label="Quantity"
              >
                <button
                  aria-label="Decrease quantity"
                  className="p-3 disabled:opacity-30"
                  disabled={qty <= 1}
                  onClick={() => setQty(qty - 1)}
                >
                  <Minus size={16} aria-hidden />
                </button>
                <span className="w-8 text-center font-semibold" aria-live="polite">
                  {qty}
                </span>
                <button
                  aria-label="Increase quantity"
                  className="p-3 disabled:opacity-30"
                  disabled={qty >= max}
                  onClick={() => setQty(qty + 1)}
                >
                  <Plus size={16} aria-hidden />
                </button>
              </div>
              <button
                disabled={max === 0 || act.isPending}
                onClick={() => act.mutate('cart')}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-fuchsia-600 px-6 py-3 font-semibold text-white transition hover:shadow-lg hover:brightness-110 active:scale-95 disabled:opacity-40"
              >
                <ShoppingCart size={18} aria-hidden /> Add to cart
              </button>
              <button
                aria-label="Save to wishlist"
                aria-pressed={saved}
                onClick={() => act.mutate('wishlist')}
                className={`rounded-xl border p-3 transition active:scale-90 ${saved ? 'border-rose-300 bg-rose-50 text-rose-600' : 'border-slate-300 hover:bg-rose-50 hover:text-rose-600'}`}
              >
                <Heart size={20} fill={saved ? 'currentColor' : 'none'} aria-hidden />
              </button>
            </div>
            <p className="mt-3 text-xs text-slate-500">
              Demo store: checkout uses a mock payment and no real order is placed.
            </p>
          </div>
          <Link
            to="/assistant"
            className="flex w-fit items-center gap-2 text-sm font-medium text-indigo-700 hover:underline"
          >
            <Sparkles size={16} aria-hidden /> Ask the assistant to compare this
          </Link>
        </div>
      </div>

      <section className="mt-10 rounded-3xl bg-white p-6 shadow-sm ring-1 ring-slate-200">
        <div
          role="tablist"
          aria-label="Product information"
          className="mb-5 flex gap-2 border-b border-slate-200"
        >
          {TABS.map((t) => (
            <button
              key={t}
              role="tab"
              aria-selected={tab === t}
              onClick={() => setTab(t)}
              className={`-mb-px border-b-2 px-4 py-2 font-medium transition ${tab === t ? 'border-indigo-600 text-indigo-700' : 'border-transparent text-slate-500 hover:text-slate-900'}`}
            >
              {t}
            </button>
          ))}
        </div>
        <div role="tabpanel" className="rise" key={tab}>
          {tab === 'Overview' && (
            <>
              <p className="max-w-2xl text-lg text-slate-700">{p.description}</p>
              <div className="mt-5 grid gap-3 sm:grid-cols-3">
                {specs
                  .filter(([, v]) => v !== null)
                  .slice(0, 3)
                  .map(([k, v]) => (
                    <div key={k} className="rounded-2xl bg-indigo-50 p-4">
                      <p className="text-xs uppercase tracking-wide text-slate-500">
                        {k.replaceAll('_', ' ')}
                      </p>
                      <p className="text-xl font-bold">
                        {v === true ? 'Yes' : v === false ? 'No' : String(v)}
                      </p>
                    </div>
                  ))}
              </div>
            </>
          )}
          {tab === 'Specifications' && (
            <dl className="grid max-w-2xl gap-x-8 sm:grid-cols-2">
              {specs.map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-100 py-2">
                  <dt className="capitalize text-slate-500">{k.replaceAll('_', ' ')}</dt>
                  <dd className={v === null ? 'italic text-slate-400' : 'font-medium'}>
                    {v === null
                      ? 'Not specified'
                      : v === true
                        ? 'Yes'
                        : v === false
                          ? 'No'
                          : String(v)}
                  </dd>
                </div>
              ))}
            </dl>
          )}
          {tab === 'Reviews' &&
            (!r || r.count === 0 ? (
              <p>No reviews for this product yet.</p>
            ) : (
              <div className="grid gap-8 md:grid-cols-[220px_1fr]">
                <div>
                  <p className="text-5xl font-extrabold">{r.average}</p>
                  <Stars value={r.average} />
                  {[5, 4, 3, 2, 1].map((n) => {
                    const c = r.items.filter((i) => i.rating === n).length
                    return (
                      <div key={n} className="mt-1 flex items-center gap-2 text-xs">
                        {n}★
                        <div className="h-2 flex-1 rounded-full bg-slate-100">
                          <div
                            className="h-2 rounded-full bg-amber-400 transition-all"
                            style={{ width: `${(c / r.count) * 100}%` }}
                          />
                        </div>
                        {c}
                      </div>
                    )
                  })}
                </div>
                <ul className="space-y-3">
                  {r.items.map((i) => (
                    <li key={i.id} className="rounded-2xl bg-slate-50 p-4">
                      <Stars value={i.rating} />
                      <p className="mt-1">{i.text}</p>
                      <p className="mt-1 text-xs text-slate-500">
                        {i.author} · fictional demo review
                      </p>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
        </div>
      </section>

      {similar.data && similar.data.items.length > 0 && (
        <section className="mt-10">
          <h2 className="mb-4 text-2xl font-bold">You might also like</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {similar.data.items.map((s) => (
              <ProductCard key={s.id} product={s} />
            ))}
          </div>
        </section>
      )}
    </article>
  )
}
