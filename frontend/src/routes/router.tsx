import { createBrowserRouter } from 'react-router'
import { AssistantPage } from '../features/assistant/Assistant'
import { Layout } from '../components/Layout'
import { AdminPage } from '../pages/AdminPage'
import { AccountPage, CartPage, OrdersPage } from '../pages/AccountPages'
import { CatalogPage } from '../pages/CatalogPage'
import { ProductPage } from '../pages/ProductPage'
import { SmartSearchPage } from '../pages/SmartSearchPage'
import { StatusPage } from '../pages/StatusPage'

export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <CatalogPage /> },
      { path: '/assistant', element: <AssistantPage /> },
      { path: '/smart-search', element: <SmartSearchPage /> },
      { path: '/admin', element: <AdminPage /> },
      { path: '/account', element: <AccountPage /> },
      { path: '/cart', element: <CartPage /> },
      { path: '/orders', element: <OrdersPage /> },
      { path: '/products/:id', element: <ProductPage /> },
    ],
  },
  { path: '/status', element: <StatusPage /> },
])
