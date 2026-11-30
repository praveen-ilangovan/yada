import wordmarkBlack from './assets/brand/yada-wordmark-black.svg'
import wordmarkWhite from './assets/brand/yada-wordmark-white.svg'

function App() {
  return (
    <main className="stage">
      <h1 className="wordmark">
        <picture>
          <source srcSet={wordmarkWhite} media="(prefers-color-scheme: dark)" />
          <img src={wordmarkBlack} alt="γada" />
        </picture>
      </h1>
    </main>
  )
}

export default App
