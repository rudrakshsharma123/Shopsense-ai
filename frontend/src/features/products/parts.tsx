import { Link } from 'react-router'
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

export function ProductCard({ product }: { product: Product }) {
  return (
    <Link
      to={`/products/${product.id}`}
      className="block rounded-lg bg-white p-4 hover:ring-2 hover:ring-blue-700"
    >
      <h2 className="font-semibold">{product.name}</h2>
      <p className="text-xs text-slate-500">{product.is_demo && 'Demo product'}</p>
      <ul className="my-3 text-sm text-slate-600">
        {Object.entries(product.specifications)
          .slice(0, 3)
          .map(([k, v]) => (
            <li key={k}>{spec(k, v)}</li>
          ))}
      </ul>
      <p className="text-xl font-bold">{price(product)}</p>
      <p className="text-sm">{stock(product)}</p>
    </Link>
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
