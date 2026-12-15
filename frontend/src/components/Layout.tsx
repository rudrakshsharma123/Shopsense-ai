import { Link, Outlet } from 'react-router'

export function Layout() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-6">
      <header className="mb-6">
        <Link to="/" className="text-2xl font-bold tracking-tight">
          ShopSense AI
        </Link>
        <p className="text-sm text-slate-600">Demo store. All products are fictional.</p>
        <nav className="mt-2 flex gap-4 underline">
          <Link to="/assistant">Ask the assistant</Link>
          <Link to="/cart">Cart and wishlist</Link>
          <Link to="/orders">Orders</Link>
          <Link to="/account">Account</Link>
        </nav>
      </header>
      <main>
        <Outlet />
      </main>
    </div>
  )
}
