import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router'
import { Notice, ProductCard } from '../features/products/parts'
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
      <form
        className="mb-6 flex flex-wrap gap-2"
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
        <Notice text="Loading products…" />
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
