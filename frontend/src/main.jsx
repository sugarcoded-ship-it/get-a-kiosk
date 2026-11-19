import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import StaffApp from './StaffApp.jsx'

// Tiny router (no extra library): addresses starting with /staff show the staff pages,
// everything else shows the customer menu.
const isStaff = window.location.pathname.startsWith('/staff')

createRoot(document.getElementById('root')).render(
  <StrictMode>{isStaff ? <StaffApp /> : <App />}</StrictMode>,
)
