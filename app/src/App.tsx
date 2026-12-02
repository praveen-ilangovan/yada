import { Navbar } from '@/components/composite/Navbar'
import { DataProvider } from '@/data/DataProvider'
import { HomePage } from '@/pages/HomePage'

function App() {
  return (
    // The data every view reads (the query cache and its processing refresh), then the shell: the navbar, then the
    // page, which fills the rest of the viewport (so a view can centre within it).
    <DataProvider>
      <div className="flex min-h-dvh flex-col">
        <Navbar />
        <HomePage />
      </div>
    </DataProvider>
  )
}

export default App
