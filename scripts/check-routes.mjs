import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { ROUTE_PATHS, SITE_URL } from '../src/siteRoutes.js'

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const distDir = path.join(projectRoot, 'dist')
const failures = []

function count(html, pattern) {
  return [...html.matchAll(pattern)].length
}

for (const routePath of ROUTE_PATHS) {
  const outputFile = routePath === '/'
    ? path.join(distDir, 'index.html')
    : path.join(distDir, routePath.slice(1), 'index.html')
  const html = await readFile(outputFile, 'utf8')
  const expectedCanonical = routePath === '/' ? SITE_URL : `${SITE_URL}${routePath}`

  if (!html.includes('<div id="root">') || !/<h1[\s>]/.test(html)) failures.push(`${routePath}: missing prerendered content or h1`)
  if (count(html, /<title>/g) !== 1) failures.push(`${routePath}: expected exactly one title`)
  if (count(html, /<meta name="description"/g) !== 1) failures.push(`${routePath}: expected exactly one description`)
  if (count(html, /<link rel="canonical"/g) !== 1) failures.push(`${routePath}: expected exactly one canonical`)
  if (!html.includes(`href="${expectedCanonical}"`)) failures.push(`${routePath}: canonical does not match route`)
  if (html.includes('<!--app-head-->')) failures.push(`${routePath}: head placeholder was not replaced`)
}

const notFound = await readFile(path.join(distDir, '404.html'), 'utf8')
if (!notFound.includes('name="robots" content="noindex, nofollow"')) failures.push('404.html: missing noindex')
if (!notFound.includes('Halaman tidak ditemukan')) failures.push('404.html: missing user-facing message')

const sitemap = await readFile(path.join(distDir, 'sitemap.xml'), 'utf8')
for (const routePath of ROUTE_PATHS) {
  if (!sitemap.includes(`<loc>${SITE_URL}${routePath}</loc>`)) failures.push(`${routePath}: missing from sitemap`)
}
if (count(sitemap, /<url>/g) !== ROUTE_PATHS.length) failures.push('sitemap.xml: URL count differs from route registry')

if (failures.length) {
  console.error(failures.map((failure) => `✗ ${failure}`).join('\n'))
  process.exitCode = 1
} else {
  console.log(`✓ verified ${ROUTE_PATHS.length} prerendered routes, sitemap, and 404.html`)
}
