import { renderToReadableStream } from 'react-dom/server'
import { StaticRouter } from 'react-router'
import { HelmetProvider } from 'react-helmet-async'
import { LanguageProvider } from './contexts/LanguageContext'
import App from './App.jsx'

export async function render(url) {
  const stream = await renderToReadableStream(
    <HelmetProvider>
      <StaticRouter location={url}>
        <LanguageProvider>
          <template data-prerender-body="" />
          <App />
        </LanguageProvider>
      </StaticRouter>
    </HelmetProvider>,
  )

  await stream.allReady
  return new Response(stream).text()
}
