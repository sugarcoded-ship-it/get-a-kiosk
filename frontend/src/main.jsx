import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import OrderPage from './customer/OrderPage.jsx'
import OrderStatus from './customer/OrderStatus.jsx'
import OrdersPage from './customer/OrdersPage.jsx'
import StaffApp from './staff/StaffApp.jsx'

// Tiny router (no extra library): /staff... shows the staff pages, /order/<token> shows one
// customer's order status, /orders lists the customer's active orders, everything else shows the
// customer menu and ordering page.
const path = window.location.pathname
const orderMatch = path.match(/^\/order\/([^/]+)\/?$/)

let page = <OrderPage />
if (path.startsWith('/staff')) page = <StaffApp />
else if (orderMatch) page = <OrderStatus token={decodeURIComponent(orderMatch[1])} />
else if (/^\/orders\/?$/.test(path)) page = <OrdersPage />

createRoot(document.getElementById('root')).render(<StrictMode>{page}</StrictMode>)
