import { createBrowserRouter } from 'react-router'
import { StatusPage } from '../pages/StatusPage'

export const router = createBrowserRouter([{ path: '/', element: <StatusPage /> }])
