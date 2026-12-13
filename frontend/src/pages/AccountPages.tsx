import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { Notice } from '../features/products/parts'
import { getJson, send } from '../services/api'

const inr = (minor: number) => `₹${(minor / 100).toLocaleString('en-IN')}`
const button = 'rounded-md bg-blue-700 px-4 py-2 text-white disabled:opacity-40'

type Me = { email: string; role: string }
type Cart = {
  total_minor: number
  items: { product_id: string; name: string; quantity: number; available: boolean }[]
}
type Order = { _id: string; status: string; total_minor: number; items: { name: string }[] }

export function AccountPage() {
  const client = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: () => getJson<Me>('/auth/me'), retry: false })
  const auth = useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) =>
      send('POST', `/auth/${path}`, body),
    // Drop everything cached so one account never sees another's data.
    onSuccess: () => client.resetQueries(),
  })
  if (me.isPending) return <Notice text="Loading account…" />
  if (me.data && !me.isError)
    return (
      <div>
        <p className="mb-3">Signed in as {me.data.email}</p>
        <button className={button} onClick={() => auth.mutate({ path: 'logout' })}>
          Log out
        </button>
      </div>
    )
  return (
    <form
      className="flex max-w-sm flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        const path = (e.nativeEvent as SubmitEvent).submitter?.getAttribute('value') ?? 'login'
        auth.mutate({ path, body: Object.fromEntries(new FormData(e.currentTarget)) })
      }}
    >
      <input name="email" type="email" required aria-label="Email" placeholder="Email" />
      <input
        name="password"
        type="password"
        required
        minLength={8}
        aria-label="Password"
        placeholder="Password (8 or more characters)"
      />
      <button className={button} value="login" disabled={auth.isPending}>
        Log in
      </button>
      <button className="underline" value="register" disabled={auth.isPending}>
        Create account
      </button>
      <p role="alert">{auth.error?.message}</p>
    </form>
  )
}

export function CartPage() {
  const client = useQueryClient()
  const [key, setKey] = useState(() => crypto.randomUUID())
  const cart = useQuery({ queryKey: ['cart'], queryFn: () => getJson<Cart>('/cart'), retry: false })
  const saved = useQuery({
    queryKey: ['wishlist'],
    queryFn: () => getJson<{ product_id: string; name: string }[]>('/wishlist'),
    retry: false,
  })
  const change = useMutation({
    mutationFn: ([method, path, body]: [string, string, unknown?]) => send(method, path, body),
    onSettled: () => {
      setKey(crypto.randomUUID())
      return client.invalidateQueries()
    },
  })
  const checkout = useMutation({
    mutationFn: () => send<Order>('POST', '/orders', undefined, key),
    onSuccess: () => client.invalidateQueries(),
  })
  if (cart.isPending) return <Notice text="Loading cart…" />
  if (cart.isError) return <Link to="/account">Log in to see your cart</Link>
  return (
    <div className="max-w-xl">
      <h1 className="text-2xl font-bold">Cart</h1>
      {checkout.isSuccess && <p role="status">Order placed. Payment was simulated.</p>}
      {cart.data.items.length === 0 && <p>Your cart is empty.</p>}
      {cart.data.items.map((i) => (
        <div key={i.product_id} className="flex gap-3 py-2">
          <span className="flex-1">
            {i.name} {!i.available && '(unavailable)'}
          </span>
          <input
            type="number"
            min={1}
            max={10}
            aria-label={`Quantity of ${i.name}`}
            value={i.quantity}
            onChange={(e) =>
              change.mutate(['PATCH', `/cart/${i.product_id}`, { quantity: +e.target.value }])
            }
          />
          <button onClick={() => change.mutate(['DELETE', `/cart/${i.product_id}`])}>Remove</button>
        </div>
      ))}
      <p className="my-3 font-bold">Total {inr(cart.data.total_minor)}</p>
      <button
        className={button}
        disabled={!cart.data.items.length || checkout.isPending || change.isPending}
        onClick={() => checkout.mutate()}
      >
        Place order (mock payment)
      </button>
      <p role="alert">{checkout.error?.message ?? change.error?.message}</p>
      <h2 className="mt-8 font-bold">Wishlist</h2>
      {saved.data?.map((p) => (
        <p key={p.product_id}>
          <Link to={`/products/${p.product_id}`}>{p.name}</Link>{' '}
          <button
            className="underline"
            onClick={() => change.mutate(['DELETE', `/wishlist/${p.product_id}`])}
          >
            Remove
          </button>
        </p>
      ))}
    </div>
  )
}

export function OrdersPage() {
  const orders = useQuery({
    queryKey: ['orders'],
    queryFn: () => getJson<Order[]>('/orders'),
    retry: false,
  })
  if (orders.isPending) return <Notice text="Loading orders…" />
  if (orders.isError) return <Link to="/account">Log in to see your orders</Link>
  if (!orders.data.length) return <Notice text="No orders yet." />
  return (
    <ul>
      {orders.data.map((o) => (
        <li key={o._id} className="py-2">
          {o.items.map((i) => i.name).join(', ')}: {inr(o.total_minor)}, {o.status}
        </li>
      ))}
    </ul>
  )
}
