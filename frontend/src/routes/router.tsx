import { createBrowserRouter } from 'react-router'
import { AssistantPage } from '../features/assistant/Assistant'
import { Layout } from '../components/Layout'
import { AccountPage, CartPage, OrdersPage } from '../pages/AccountPages'
import { CatalogPage } from '../pages/CatalogPage'
import { ProductPage } from '../pages/ProductPage'
import { StatusPage } from '../pages/StatusPage'

export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <CatalogPage /> },
      { path: '/assistant', element: <AssistantPage /> },
      { path: '/account', element: <AccountPage /> },
      { path: '/cart', element: <CartPage /> },
      { path: '/orders', element: <OrdersPage /> },
      { path: '/products/:id', element: <ProductPage /> },
    ],
  },
  { path: '/status', element: <StatusPage /> },
])
