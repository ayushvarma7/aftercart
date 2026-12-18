import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Cart } from './pages/Cart'
import { Checkout } from './pages/Checkout'
import { Confirmation } from './pages/Confirmation'
import { Experiments } from './pages/Experiments'
import { Home } from './pages/Home'
import { Insights } from './pages/Insights'
import { OrderStatus } from './pages/OrderStatus'
import { Partner } from './pages/Partner'
import { Studio } from './pages/Studio'
import { Journey } from './pages/Journey'
import { Store } from './pages/Store'
import { SessionProvider } from './stores/session'

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 2000, refetchOnWindowFocus: false, retry: 1 } },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route index element={<Home />} />
              <Route path="s/:storeId" element={<Store />} />
              <Route path="s/:storeId/cart" element={<Cart />} />
              <Route path="s/:storeId/checkout" element={<Checkout />} />
              <Route path="s/:storeId/confirmation/:orderId" element={<Confirmation />} />
              <Route path="s/:storeId/orders/:orderId" element={<OrderStatus />} />
              <Route path="studio" element={<Studio />} />
              <Route path="partner" element={<Partner />} />
              <Route path="partner/:retailerId" element={<Partner />} />
              <Route path="journey" element={<Journey />} />
              <Route path="experiments" element={<Experiments />} />
              <Route path="insights" element={<Insights />} />
              <Route
                path="*"
                element={<div className="p-16 text-center text-slate-500">Page not found.</div>}
              />
            </Route>
          </Routes>
        </BrowserRouter>
      </SessionProvider>
    </QueryClientProvider>
  )
}
