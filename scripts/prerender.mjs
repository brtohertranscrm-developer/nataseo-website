import { mkdir, readFile, rm, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { ROUTE_PATHS, SITE_ROUTES, SITE_URL } from '../src/siteRoutes.js'

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const distDir = path.join(projectRoot, 'dist')
const publicDir = path.join(projectRoot, 'public')
const serverDir = path.join(projectRoot, 'dist-server')
const template = await readFile(path.join(distDir, 'index.html'), 'utf8')
const { render } = await import(pathToFileURL(path.join(serverDir, 'entry-server.js')).href)
const marker = '<template data-prerender-body=""></template>'

function buildDocument(rendered) {
  const markerIndex = rendered.indexOf(marker)
  if (markerIndex < 0) throw new Error('Prerender marker was not found in the server output')

  const head = rendered.slice(0, markerIndex)
  // React uses these comments to identify the Suspense boundary during hydration.
  // Removing them leaves valid-looking HTML but forces a full client re-render.
  const body = rendered.slice(markerIndex + marker.length)

  return template
    .replace('<!--app-head-->', head)
    .replace('<div id="root"></div>', `<div id="root">${body}</div>`)
}

for (const routePath of ROUTE_PATHS) {
  const rendered = await render(routePath)
  const outputFile = routePath === '/'
    ? path.join(distDir, 'index.html')
    : path.join(distDir, routePath.slice(1), 'index.html')

  await mkdir(path.dirname(outputFile), { recursive: true })
  await writeFile(outputFile, buildDocument(rendered))
}

const notFoundHtml = buildDocument(await render('/__not-found__'))
await writeFile(path.join(distDir, '404.html'), notFoundHtml)

const sitemapUrls = SITE_ROUTES.map(({ path: routePath, priority, changefreq }) => `
  <url>
    <loc>${SITE_URL}${routePath}</loc>
    <changefreq>${changefreq}</changefreq>
    <priority>${priority}</priority>
  </url>`).join('')
const sitemap = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${sitemapUrls}
</urlset>
`
await writeFile(path.join(distDir, 'sitemap.xml'), sitemap)
await writeFile(path.join(publicDir, 'sitemap.xml'), sitemap)
await rm(serverDir, { recursive: true, force: true })

console.log(`✓ prerendered ${ROUTE_PATHS.length} routes plus 404.html`)
