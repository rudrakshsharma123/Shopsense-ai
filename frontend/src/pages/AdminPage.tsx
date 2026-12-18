import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { useToast } from '../components/Toast'
import { Notice } from '../features/products/parts'
import { getJson, send } from '../services/api'

const inr = (minor: number) => `₹${(minor / 100).toLocaleString('en-IN')}`
const CATEGORIES = ['laptops', 'smartphones', 'headphones', 'smartwatches', 'accessories']
const NEXT: Record<string, string[]> = { placed: ['shipped', 'cancelled'], shipped: ['delivered'] }
const TABS = ['Dashboard', 'Products', 'Orders'] as const
const btn = 'rounded-xl bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-40'

type Stats = {
  revenue_minor: number
  orders: number
  orders_by_status: Record<string, number>
  products_active: number
  products_inactive: number
  low_stock: number
  out_of_stock: number
  customers: number
  ai_conversations: number
}
type Item = {
  id: string
  name: string
  brand: string
  category: string
  price_minor: number
  stock_quantity: number
  active: boolean
}
type Order = {
  _id: string
  user_id: string
  status: string
  total_minor: number
  created_at: string
  items: { name: string; quantity: number }[]
}

function Pager({ page, pages, set }: { page: number; pages: number; set: (n: number) => void }) {
  return (
    <div className="mt-4 flex items-center justify-center gap-4">
      <button
        className="underline disabled:opacity-40"
        disabled={page <= 1}
        onClick={() => set(page - 1)}
      >
        Previous
      </button>
      Page {page} of {pages}
      <button
        className="underline disabled:opacity-40"
        disabled={page >= pages}
        onClick={() => set(page + 1)}
      >
        Next
      </button>
    </div>
  )
}

function useAdminAction(done: string) {
  const client = useQueryClient()
  const toast = useToast()
  return useMutation({
    mutationFn: ([method, path, body]: [string, string, unknown?]) => send(method, path, body),
    onSuccess: () => {
      client.invalidateQueries()
      toast(done)
    },
    onError: (e) => toast(e.message),
  })
}

function Dashboard() {
  const { data, isPending, isError } = useQuery({
    queryKey: ['admin-stats'],
    queryFn: () => getJson<Stats>('/admin/stats'),
  })
  if (isPending) return <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />
  if (isError) return <Notice text="Stats could not be loaded." />
  const cards: [string, string | number][] = [
    ['Revenue (excl. cancelled)', inr(data.revenue_minor)],
    ['Orders', data.orders],
    ['Customers', data.customers],
    ['Active products', data.products_active],
    ['Low stock (under 10)', data.low_stock],
    ['Out of stock', data.out_of_stock],
    ['Inactive products', data.products_inactive],
    ['AI conversations', data.ai_conversations],
  ]
  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map(([label, value]) => (
          <div
            key={label}
            className="rise rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200"
          >
            <p className="text-sm text-slate-500">{label}</p>
            <p className="text-3xl font-extrabold">{value}</p>
          </div>
        ))}
      </div>
      <p className="mt-4 text-sm">
        Orders by status:{' '}
        {Object.entries(data.orders_by_status)
          .map(([s, n]) => `${s} ${n}`)
          .join(', ') || 'none yet'}
      </p>
    </>
  )
}

function Row({ p }: { p: Item }) {
  const [price, setPrice] = useState(String(p.price_minor / 100))
  const [stock, setStock] = useState(String(p.stock_quantity))
  const save = useAdminAction('Product updated')
  const dirty = Number(price) * 100 !== p.price_minor || Number(stock) !== p.stock_quantity
  const valid = Number(price) > 0 && Number.isInteger(Number(stock)) && Number(stock) >= 0
  return (
    <tr className={`border-t border-slate-100 ${p.active ? '' : 'opacity-50'}`}>
      <td className="py-2 pr-2">
        <b>{p.name}</b>
        <br />
        <span className="text-xs text-slate-500">{p.category}</span>
      </td>
      <td>
        <input
          aria-label={`Price of ${p.name} in rupees`}
          type="number"
          min={1}
          className="w-28"
          value={price}
          onChange={(e) => setPrice(e.target.value)}
        />
      </td>
      <td>
        <input
          aria-label={`Stock of ${p.name}`}
          type="number"
          min={0}
          className="w-20"
          value={stock}
          onChange={(e) => setStock(e.target.value)}
        />
      </td>
      <td className="space-x-3 whitespace-nowrap">
        <button
          className="rounded-lg bg-indigo-600 px-3 py-1 text-sm text-white disabled:opacity-30"
          disabled={!dirty || !valid || save.isPending}
          onClick={() =>
            save.mutate([
              'PATCH',
              `/admin/products/${p.id}`,
              { price_minor: Math.round(Number(price) * 100), stock_quantity: Number(stock) },
            ])
          }
        >
          Save
        </button>
        <button
          className="text-sm underline"
          onClick={() => save.mutate(['PATCH', `/admin/products/${p.id}`, { active: !p.active }])}
        >
          {p.active ? 'Deactivate' : 'Activate'}
        </button>
      </td>
    </tr>
  )
}

const parseSpecs = (text: string) =>
  Object.fromEntries(
    text
      .split('\n')
      .map((l) => l.split('='))
      .filter(([k, v]) => k.trim() && v !== undefined)
      .map(([k, v]) => {
        const t = v.trim()
        const value =
          t === 'true'
            ? true
            : t === 'false'
              ? false
              : t === ''
                ? null
                : isNaN(Number(t))
                  ? t
                  : Number(t)
        return [k.trim().toLowerCase().replaceAll(' ', '_'), value]
      }),
  )

function NewProduct() {
  const create = useAdminAction('Product created')
  return (
    <form
      className="mb-6 grid gap-3 rounded-2xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:grid-cols-3"
      onSubmit={(e) => {
        e.preventDefault()
        const f = new FormData(e.currentTarget)
        const form = e.currentTarget
        create.mutate(
          [
            'POST',
            '/admin/products',
            {
              name: f.get('name'),
              brand: f.get('brand'),
              category: f.get('category'),
              description: f.get('description'),
              price_minor: Math.round(Number(f.get('price')) * 100),
              stock_quantity: Number(f.get('stock')),
              specifications: parseSpecs(String(f.get('specs'))),
              tags: [f.get('category')],
            },
          ],
          { onSuccess: () => form.reset() } as never,
        )
      }}
    >
      <h2 className="font-bold sm:col-span-3">Add a product</h2>
      <input name="name" required minLength={2} aria-label="Name" placeholder="Name" />
      <input name="brand" required aria-label="Brand" placeholder="Brand" />
      <select name="category" aria-label="Category">
        {CATEGORIES.map((c) => (
          <option key={c}>{c}</option>
        ))}
      </select>
      <input
        name="price"
        type="number"
        min={1}
        required
        aria-label="Price in rupees"
        placeholder="Price ₹"
      />
      <input
        name="stock"
        type="number"
        min={0}
        defaultValue={0}
        required
        aria-label="Stock"
        placeholder="Stock"
      />
      <input name="description" aria-label="Description" placeholder="Description" />
      <textarea
        name="specs"
        rows={3}
        aria-label="Specifications"
        placeholder={'Specifications, one per line:\nram_gb=16\nwireless=true'}
        className="rounded-xl border border-slate-300 p-3 sm:col-span-3"
      />
      <button className={btn} disabled={create.isPending}>
        Create product
      </button>
    </form>
  )
}

function Products() {
  const [page, setPage] = useState(1)
  const [q, setQ] = useState('')
  const list = useQuery({
    queryKey: ['admin-products', page, q],
    queryFn: () =>
      getJson<{ items: Item[]; pages: number }>(
        `/admin/products?page=${page}&q=${encodeURIComponent(q)}`,
      ),
  })
  return (
    <>
      <NewProduct />
      <input
        aria-label="Search products"
        placeholder="Search by name"
        className="mb-3 w-full max-w-sm"
        value={q}
        onChange={(e) => {
          setQ(e.target.value)
          setPage(1)
        }}
      />
      {list.isPending ? (
        <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />
      ) : list.isError ? (
        <Notice text="Products could not be loaded." />
      ) : (
        <div className="overflow-x-auto rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <th scope="col">Product</th>
                <th scope="col">Price ₹</th>
                <th scope="col">Stock</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {list.data.items.map((p) => (
                <Row key={`${p.id}-${p.price_minor}-${p.stock_quantity}`} p={p} />
              ))}
            </tbody>
          </table>
          <Pager page={page} pages={list.data.pages} set={setPage} />
        </div>
      )}
    </>
  )
}

function Orders() {
  const [page, setPage] = useState(1)
  const change = useAdminAction('Order updated')
  const list = useQuery({
    queryKey: ['admin-orders', page],
    queryFn: () => getJson<Order[]>(`/admin/orders?page=${page}`),
  })
  if (list.isPending) return <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />
  if (list.isError) return <Notice text="Orders could not be loaded." />
  if (!list.data.length && page === 1) return <Notice text="No orders yet." />
  return (
    <div className="overflow-x-auto rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-200">
      <table className="w-full text-left text-sm">
        <thead>
          <tr>
            <th scope="col">Customer</th>
            <th scope="col">Items</th>
            <th scope="col">Total</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {list.data.map((o) => (
            <tr key={o._id} className="border-t border-slate-100">
              <td className="py-2">
                {o.user_id}
                <br />
                <span className="text-xs text-slate-500">
                  {new Date(o.created_at).toLocaleString()}
                </span>
              </td>
              <td>{o.items.map((i) => `${i.quantity} × ${i.name}`).join(', ')}</td>
              <td>{inr(o.total_minor)}</td>
              <td>
                <b className="mr-2 capitalize">{o.status}</b>
                {NEXT[o.status] && (
                  <select
                    aria-label={`Change status of order from ${o.user_id}`}
                    value=""
                    onChange={(e) =>
                      change.mutate(['PATCH', `/admin/orders/${o._id}`, { status: e.target.value }])
                    }
                  >
                    <option value="">Change…</option>
                    {NEXT[o.status].map((s) => (
                      <option key={s}>{s}</option>
                    ))}
                  </select>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <Pager page={page} pages={list.data.length < 20 ? page : page + 1} set={setPage} />
    </div>
  )
}

export function AdminPage() {
  const [tab, setTab] = useState<(typeof TABS)[number]>('Dashboard')
  const me = useQuery({
    queryKey: ['me'],
    queryFn: () => getJson<{ role: string }>('/auth/me'),
    retry: false,
  })
  if (me.isPending) return <Notice text="Checking access…" />
  if (me.isError)
    return (
      <Link to="/account" className="underline">
        Log in as an admin
      </Link>
    )
  if (me.data.role !== 'admin') return <Notice text="Admin access required." />
  return (
    <div>
      <h1 className="mb-4 text-3xl font-extrabold">Admin</h1>
      <div role="tablist" className="mb-6 flex gap-2">
        {TABS.map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`rounded-full px-4 py-2 text-sm font-medium ${tab === t ? 'bg-indigo-600 text-white' : 'bg-white ring-1 ring-slate-200'}`}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 'Dashboard' ? <Dashboard /> : tab === 'Products' ? <Products /> : <Orders />}
    </div>
  )
}
