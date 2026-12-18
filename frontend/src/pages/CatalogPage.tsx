import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Headphones, Laptop, Search, Smartphone, Sparkles } from 'lucide-react'
import { Link, useSearchParams } from 'react-router'
import { Recommended } from '../features/products/Extras'
import { Notice, ProductCard, CATEGORY_ICON } from '../features/products/parts'
import { getJson } from '../services/api'
import type { Category, ProductPage } from '../types/catalog'

const field = 'rounded-md border border-slate-300 bg-white px-3 py-2'

export function CatalogPage() {
  const [params, setParams] = useSearchParams()
  const query = params.toString()
  const products = useQuery({
    queryKey: ['products', query],
    queryFn: () => getJson<ProductPage>(`/products?${query}`),
    placeholderData: keepPreviousData,
  })
  const categories = useQuery({
    queryKey: ['categories'],
    queryFn: () => getJson<Category[]>('/categories'),
  })
  const brands = useQuery({ queryKey: ['brands'], queryFn: () => getJson<string[]>('/brands') })

  function update(changes: Record<string, string>) {
    const next = new URLSearchParams(params)
    next.delete('page')
    for (const [k, v] of Object.entries(changes)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    setParams(next)
  }
  const value = (k: string) => params.get(k) ?? ''
  const select = (name: string, label: string, options: [string, string][]) => (
    <select
      aria-label={label}
      className={field}
      value={value(name)}
      onChange={(e) => update({ [name]: e.target.value })}
    >
      {options.map(([v, text]) => (
        <option key={v} value={v}>
          {text}
        </option>
      ))}
    </select>
  )
  const input = (name: string, label: string, type: string) => (
    <input
      key={`${name}-${value(name)}`}
      name={name}
      type={type}
      min={0}
      maxLength={80}
      aria-label={label}
      placeholder={label}
      defaultValue={value(name)}
      className={field}
    />
  )
  const data = products.data
  const page = Number(value('page') || 1)

  return (
    <>
      {!query && (
        <section className="rise relative isolate mb-8 overflow-hidden rounded-3xl bg-gradient-to-br from-indigo-600 via-violet-600 to-fuchsia-500 p-8 text-white shadow-xl sm:p-12">
          <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
            <div className="blob absolute -right-10 -top-10 h-72 w-72 rounded-full bg-fuchsia-300/50 blur-3xl" />
            <div className="blob absolute bottom-0 left-1/3 h-56 w-56 rounded-full bg-sky-300/40 blur-3xl [animation-delay:-5s]" />
            <Laptop
              size={110}
              className="float absolute right-12 top-6 hidden text-white/20 sm:block"
            />
            <Headphones
              size={80}
              className="float absolute bottom-6 right-56 hidden text-white/20 [animation-delay:-2s] md:block"
            />
            <Smartphone
              size={70}
              className="float absolute right-6 bottom-8 hidden text-white/20 [animation-delay:-4s] sm:block"
            />
          </div>
          <h1 className="max-w-xl text-3xl font-extrabold tracking-tight sm:text-5xl">
            Tell us what you need. We’ll find the gadget.
          </h1>
          <p className="mt-3 max-w-lg text-white/85">
            Chat with the AI shopping assistant, compare products side by side, or search by
            meaning.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/assistant"
              className="flex items-center gap-2 rounded-full bg-white px-5 py-2.5 font-semibold text-indigo-700 transition hover:scale-105"
            >
              <Sparkles size={18} aria-hidden /> Ask the assistant
            </Link>
            <Link
              to="/smart-search"
              className="flex items-center gap-2 rounded-full bg-white/20 px-5 py-2.5 font-semibold transition hover:bg-white/30"
            >
              <Search size={18} aria-hidden /> Smart search
            </Link>
          </div>
        </section>
      )}
      <nav aria-label="Categories" className="mb-6 flex gap-2 overflow-x-auto pb-1">
        {[{ id: '', name: 'All' }, ...(categories.data ?? [])].map((c) => {
          const Icon = CATEGORY_ICON[c.id]
          const on = value('category') === c.id
          return (
            <button
              key={c.id}
              aria-pressed={on}
              onClick={() => update({ category: c.id })}
              className={`flex shrink-0 items-center gap-2 rounded-full px-4 py-2 text-sm font-medium ring-1 transition ${
                on
                  ? 'bg-indigo-600 text-white ring-indigo-600'
                  : 'bg-white ring-slate-200 hover:bg-indigo-50'
              }`}
            >
              {Icon && <Icon size={16} aria-hidden />}
              {c.name}
            </button>
          )
        })}
      </nav>
      <Recommended />
      <form
        className="mb-6 flex flex-wrap items-center gap-2 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200"
        onSubmit={(e) => {
          e.preventDefault()
          const form = new FormData(e.currentTarget)
          update(
            Object.fromEntries(
              ['q', 'min_price', 'max_price'].map((k) => [k, String(form.get(k))]),
            ),
          )
        }}
      >
        {input('q', 'Search products', 'search')}
        {input('min_price', 'Min price ₹', 'number')}
        {input('max_price', 'Max price ₹', 'number')}
        <button className="rounded-md bg-blue-700 px-4 py-2 font-medium text-white">Search</button>
        {select('category', 'Category', [
          ['', 'All categories'],
          ...(categories.data ?? []).map((c): [string, string] => [c.id, c.name]),
        ])}
        {select('brand', 'Brand', [
          ['', 'All brands'],
          ...(brands.data ?? []).map((b): [string, string] => [b, b]),
        ])}
        {select('sort', 'Sort by', [
          ['', 'Newest'],
          ['price_asc', 'Price: low to high'],
          ['price_desc', 'Price: high to low'],
        ])}
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={value('in_stock') === 'true'}
            onChange={(e) => update({ in_stock: e.target.checked ? 'true' : '' })}
          />
          In stock only
        </label>
        <button type="button" className="underline" onClick={() => setParams({})}>
          Clear
        </button>
      </form>
      {products.isPending ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true">
          {Array.from({ length: 8 }, (_, i) => (
            <div key={i} className="h-72 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : products.isError ? (
        <Notice
          text={
            products.error.message === '422'
              ? 'Check your filters. Minimum price cannot exceed maximum.'
              : 'Products could not be loaded.'
          }
          retry={() => products.refetch()}
        />
      ) : data?.items.length === 0 ? (
        <Notice text="No products match. Change or clear your filters." />
      ) : (
        <>
          <p className="mb-3 text-sm">{data?.total} products</p>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {data?.items.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
          <nav aria-label="Pages" className="mt-6 flex justify-center gap-4">
            <button
              className="underline disabled:opacity-40"
              disabled={page <= 1}
              onClick={() => update({ page: String(page - 1) })}
            >
              Previous
            </button>
            <span>
              Page {page} of {data?.pages}
            </span>
            <button
              className="underline disabled:opacity-40"
              disabled={page >= (data?.pages ?? 1)}
              onClick={() => update({ page: String(page + 1) })}
            >
              Next
            </button>
          </nav>
        </>
      )}
    </>
  )
}
