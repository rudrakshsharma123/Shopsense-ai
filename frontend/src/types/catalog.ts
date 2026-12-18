export type Product = {
  id: string
  name: string
  brand: string
  category: string
  description: string
  price_minor: number
  stock_quantity: number
  specifications: Record<string, string | number | boolean | null>
  is_demo: boolean
  rating: number | null
}
export type ProductPage = { items: Product[]; total: number; page: number; pages: number }
export type Category = { id: string; name: string }
