import { Navbar } from '@/components/composite/Navbar'
import { HomePage } from '@/pages/HomePage'

function App() {
  return (
    // The shell: the navbar, then the page, which fills the rest of the viewport (so a view can centre within it).
    <div className="flex min-h-dvh flex-col">
      <Navbar />
      <HomePage />
    </div>
  )
}

export default App
