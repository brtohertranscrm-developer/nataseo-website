import { lazy, Suspense } from 'react'
import { Routes, Route } from 'react-router-dom'
import { Helmet } from 'react-helmet-async'
import './index.css'
import Navbar from './components/Navbar'
import Hero from './components/Hero'
import FreeAuditBanner from './components/FreeAuditBanner'
import Services from './components/Services'
import About from './components/About'
import Portfolio from './components/Portfolio'
import Process from './components/Process'
import Testimonials from './components/Testimonials'
import Contact from './components/Contact'
import Footer from './components/Footer'
import Blog from './components/Blog'
import TechStack from './components/TechStack'
import Pricing from './components/Pricing'
import FAQ from './components/FAQ'
import WhatsAppButton from './components/WhatsAppButton'

const ArticleSEO = lazy(() => import('./pages/ArticleSEO'))
const ArticleWeb = lazy(() => import('./pages/ArticleWeb'))
const ArticleContent = lazy(() => import('./pages/ArticleContent'))
const ArticleSoftware = lazy(() => import('./pages/ArticleSoftware'))
const ArticleGBP = lazy(() => import('./pages/ArticleGBP'))
const ArticleSEOvsAds = lazy(() => import('./pages/ArticleSEOvsAds'))
const ArticleHargaSEO = lazy(() => import('./pages/ArticleHargaSEO'))

const FreeSEOAudit = lazy(() => import('./pages/FreeSEOAudit'))
const JasaSEOYogyakarta = lazy(() => import('./pages/JasaSEOYogyakarta'))
const JasaSEOSleman = lazy(() => import('./pages/JasaSEOSleman'))
const JasaSEOBantul = lazy(() => import('./pages/JasaSEOBantul'))
const JasaSEOTravelAgent = lazy(() => import('./pages/JasaSEOTravelAgent'))
const JasaSEORentalKendaraan = lazy(() => import('./pages/JasaSEORentalKendaraan'))
const JasaSEOHotel = lazy(() => import('./pages/JasaSEOHotel'))
const JasaWebsiteTravelAgent = lazy(() => import('./pages/JasaWebsiteTravelAgent'))
const PrivacyPolicy = lazy(() => import('./pages/PrivacyPolicy'))
const NotFound = lazy(() => import('./pages/NotFound'))

const HOME_TITLE = 'NataSEO® — Web Engine · SEO · Content Writing · Software Solution'
const HOME_DESC = 'NataSEO adalah digital agency berbasis di Yogyakarta, Indonesia. Kami membantu bisnis berkembang secara online melalui web development, SEO, content writing, dan software solution.'
const HOME_URL = 'https://nataseo.asia'
const HOME_SCHEMA = {
  '@context': 'https://schema.org',
  '@type': 'ProfessionalService',
  name: 'NataSEO',
  url: HOME_URL,
  logo: `${HOME_URL}/favicon.svg`,
  image: `${HOME_URL}/og-image.webp`,
  description: HOME_DESC,
  address: {
    '@type': 'PostalAddress',
    addressLocality: 'Yogyakarta',
    addressRegion: 'DI Yogyakarta',
    addressCountry: 'ID',
  },
  contactPoint: {
    '@type': 'ContactPoint',
    telephone: '+62-851-5996-6646',
    contactType: 'customer service',
    email: 'hello@pandupradana.my.id',
    availableLanguage: ['Indonesian', 'English'],
  },
  founder: { '@type': 'Person', name: 'Pandu Pradana' },
  sameAs: ['https://www.instagram.com/nataseo.asia'],
  priceRange: '$$',
  areaServed: { '@type': 'Country', name: 'Indonesia' },
}

function HomePage() {
  return (
    <div className="min-h-screen">
      <Helmet>
        <title>{HOME_TITLE}</title>
        <meta name="description" content={HOME_DESC} />
        <meta name="robots" content="index, follow" />
        <link rel="canonical" href={HOME_URL} />
        <meta property="og:type" content="website" />
        <meta property="og:title" content={HOME_TITLE} />
        <meta property="og:description" content={HOME_DESC} />
        <meta property="og:url" content={HOME_URL} />
        <meta property="og:image" content="https://nataseo.asia/og-image.webp" />
        <meta property="og:locale" content="id_ID" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content={HOME_TITLE} />
        <meta name="twitter:description" content={HOME_DESC} />
        <meta name="twitter:image" content="https://nataseo.asia/og-image.webp" />
        <script type="application/ld+json">{JSON.stringify(HOME_SCHEMA)}</script>
      </Helmet>
      <Navbar />
      <main>
        <Hero />
        <FreeAuditBanner />
        <Services />
        <TechStack />
        <About />
        <Portfolio />
        <Process />
        <Testimonials />
        <Pricing />
        <Blog />
        <FAQ />
        <Contact />
      </main>
      <Footer />
      <WhatsAppButton />
    </div>
  )
}

function ArticleFallback() {
  return (
    <div className="min-h-screen bg-white flex items-center justify-center">
      <div className="w-8 h-8 border-2 border-teal-500 border-t-transparent rounded-full animate-spin" />
    </div>
  )
}

export default function App() {
  return (
    <Suspense fallback={<ArticleFallback />}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/free-seo-audit" element={<FreeSEOAudit />} />
        <Route path="/jasa-seo-yogyakarta" element={<JasaSEOYogyakarta />} />
        <Route path="/jasa-seo-sleman" element={<JasaSEOSleman />} />
        <Route path="/jasa-seo-bantul" element={<JasaSEOBantul />} />
        <Route path="/jasa-seo-travel-agent" element={<JasaSEOTravelAgent />} />
        <Route path="/jasa-website-travel-agent" element={<JasaWebsiteTravelAgent />} />
        <Route path="/jasa-seo-rental-kendaraan" element={<JasaSEORentalKendaraan />} />
        <Route path="/jasa-seo-hotel" element={<JasaSEOHotel />} />
        <Route path="/artikel/jasa-seo-yogyakarta" element={<ArticleSEO />} />
        <Route path="/artikel/jasa-pembuatan-website-yogyakarta" element={<ArticleWeb />} />
        <Route path="/artikel/strategi-content-marketing-bisnis-indonesia" element={<ArticleContent />} />
        <Route path="/artikel/jasa-software-development-yogyakarta" element={<ArticleSoftware />} />
        <Route path="/artikel/cara-daftar-google-business-profile" element={<ArticleGBP />} />
        <Route path="/artikel/seo-vs-google-ads" element={<ArticleSEOvsAds />} />
        <Route path="/artikel/biaya-jasa-seo-indonesia" element={<ArticleHargaSEO />} />
        <Route path="/kebijakan-privasi" element={<PrivacyPolicy />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
    </Suspense>
  )
}
