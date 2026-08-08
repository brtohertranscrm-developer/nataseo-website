export const SITE_URL = 'https://nataseo.asia'

export const SITE_ROUTES = [
  { path: '/', priority: '1.0', changefreq: 'weekly' },
  { path: '/jasa-seo-yogyakarta', priority: '1.0', changefreq: 'weekly' },
  { path: '/jasa-seo-sleman', priority: '0.9', changefreq: 'weekly' },
  { path: '/jasa-seo-bantul', priority: '0.9', changefreq: 'weekly' },
  { path: '/jasa-seo-travel-agent', priority: '0.9', changefreq: 'weekly' },
  { path: '/jasa-website-travel-agent', priority: '0.9', changefreq: 'weekly' },
  { path: '/jasa-seo-rental-kendaraan', priority: '0.9', changefreq: 'weekly' },
  { path: '/jasa-seo-hotel', priority: '0.9', changefreq: 'weekly' },
  { path: '/free-seo-audit', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/jasa-seo-yogyakarta', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/jasa-pembuatan-website-yogyakarta', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/jasa-software-development-yogyakarta', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/biaya-jasa-seo-indonesia', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/strategi-content-marketing-bisnis-indonesia', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/cara-daftar-google-business-profile', priority: '0.8', changefreq: 'monthly' },
  { path: '/artikel/seo-vs-google-ads', priority: '0.8', changefreq: 'monthly' },
  { path: '/kebijakan-privasi', priority: '0.3', changefreq: 'yearly' },
]

export const ROUTE_PATHS = SITE_ROUTES.map(({ path }) => path)
