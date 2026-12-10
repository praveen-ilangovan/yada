import { RouterProvider } from '@tanstack/react-router'

import { DataProvider } from '@/data/DataProvider'
import { createAppRouter } from '@/router'

const router = createAppRouter()

function App() {
  return (
    // The query cache outside the router, so what has been read is kept across every navigation; the routes, with
    // the shell every view shares, inside it.
    <DataProvider>
      <RouterProvider router={router} />
    </DataProvider>
  )
}

export default App
