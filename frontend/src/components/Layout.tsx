import { useQuery } from '@tanstack/react-query'
import { LayoutDashboard, Heart, Package, Search, ShoppingCart, Sparkles, User } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router'
import { getJson } from '../services/api'

const link = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium transition ${
    isActive ? 'bg-indigo-600 text-white' : 'text-slate-700 hover:bg-indigo-100'
  }`

export function Layout() {
  const cart = useQuery({
    queryKey: ['cart'],
    queryFn: () => getJson<{ items: { quantity: number }[] }>('/cart'),
    retry: false,
  })
  const me = useQuery({
    queryKey: ['me'],
    queryFn: () => getJson<{ role: string }>('/auth/me'),
    retry: false,
  })
  const count = cart.data?.items.reduce((n, i) => n + i.quantity, 0) ?? 0
  return (
    <>
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:m-2 focus:bg-white focus:p-2"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-20 border-b border-white/60 bg-white/70 backdrop-blur-lg">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-3 px-4 py-3">
          <Link
            to="/"
            className="mr-auto flex items-center gap-2 text-xl font-extrabold tracking-tight"
          >
            <span className="grid h-8 w-8 place-items-center rounded-xl bg-gradient-to-br from-indigo-600 to-fuchsia-500 text-white">
              <Sparkles size={18} aria-hidden />
            </span>
            ShopSense <span className="text-indigo-600">AI</span>
          </Link>
          <nav aria-label="Main" className="flex flex-wrap gap-1">
            <NavLink to="/smart-search" className={link}>
              <Search size={16} aria-hidden />
              Smart search
            </NavLink>
            <NavLink to="/assistant" className={link}>
              <Sparkles size={16} aria-hidden />
              Assistant
            </NavLink>
            <NavLink to="/orders" className={link}>
              <Package size={16} aria-hidden />
              Orders
            </NavLink>
            <NavLink to="/cart" className={link}>
              <ShoppingCart size={16} aria-hidden />
              Cart
              <Heart size={14} aria-hidden />
              {count > 0 && (
                <span
                  className="rounded-full bg-fuchsia-500 px-1.5 text-xs text-white"
                  aria-label={`${count} items`}
                >
                  {count}
                </span>
              )}
            </NavLink>
            {me.data?.role === 'admin' && (
              <NavLink to="/admin" className={link}>
                <LayoutDashboard size={16} aria-hidden />
                Admin
              </NavLink>
            )}
            <NavLink to="/account" className={link}>
              <User size={16} aria-hidden />
              Account
            </NavLink>
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
      <footer className="mx-auto max-w-6xl px-4 pb-10 text-sm text-slate-500">
        Portfolio demo. All products, prices and reviews are fictional.
      </footer>
    </>
  )
}
