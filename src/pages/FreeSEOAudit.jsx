import { useState, useEffect } from 'react'
import { Helmet } from 'react-helmet-async'
import { ArrowLeft, Search, CheckCircle2, ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useLanguage } from '../contexts/LanguageContext'
import id from '../translations/id'
import en from '../translations/en'
import Navbar from '../components/Navbar'
import Footer from '../components/Footer'
import WhatsAppButton from '../components/WhatsAppButton'

export default function FreeSEOAudit() {
  const { lang } = useLanguage()
  const t = lang === 'id' ? id : en
  
  const [url, setUrl] = useState('')
  const [name, setName] = useState('')
  const [whatsapp, setWhatsapp] = useState('')
  const [consent, setConsent] = useState(false)
  const [status, setStatus] = useState('idle')

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [])

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!url || !name || !whatsapp || !consent) return
    setStatus('submitting')

    try {
      const response = await fetch('https://formspree.io/f/maqvwvlz', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({
          name,
          phone: whatsapp,
          email: 'Tidak diisi (Lead dari SEO Audit)',
          website: url,
          service: 'Permintaan Audit SEO Gratis',
          consent: 'Setuju dihubungi terkait permintaan audit',
          message: `Meminta audit awal untuk website: ${url}`,
        }),
      })
      if (!response.ok) throw new Error('Form submission failed')
      setStatus('success')
    } catch {
      setStatus('error')
    }
  }

  const handleWhatsAppClick = () => {
    const text = encodeURIComponent(`Halo NataSEO, saya ${name}. Saya baru saja melakukan Free SEO Audit untuk website saya: ${url}. Saya ingin mendapatkan laporan detail dan rekomendasi perbaikannya.`)
    window.open(`https://wa.me/6285159966646?text=${text}`, '_blank', 'noopener,noreferrer')
  }

  return (
    <div className="min-h-screen bg-white">
      <Helmet>
        <title>{`${t.audit.title} | NataSEO`}</title>
        <meta name="description" content={t.audit.desc} />
        <meta name="robots" content="index, follow" />
        <link rel="canonical" href="https://nataseo.asia/free-seo-audit" />
        <meta property="og:type" content="website" />
        <meta property="og:title" content={`${t.audit.title} | NataSEO`} />
        <meta property="og:description" content={t.audit.desc} />
        <meta property="og:url" content="https://nataseo.asia/free-seo-audit" />
        <meta property="og:image" content="https://nataseo.asia/og-image.webp" />
        <meta name="twitter:card" content="summary_large_image" />
      </Helmet>

      <Navbar />

      <main className="pt-24 pb-20 lg:pt-32 lg:pb-32 relative overflow-hidden">
        {/* Background mesh */}
        <div className="absolute inset-0 bg-mesh opacity-5" />
        <div className="absolute top-0 right-0 w-96 h-96 bg-teal-500/5 rounded-full blur-3xl" />
        
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
          <Link
            to="/"
            className="inline-flex items-center gap-2 text-teal-600 hover:text-teal-700 font-medium mb-8 transition-colors"
          >
            <ArrowLeft size={20} />
            {t.article.backBtn}
          </Link>

          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-2 bg-teal-50 text-teal-700 px-4 py-1.5 rounded-full text-sm font-medium mb-6">
              <Search size={16} />
              {t.audit.subtitle}
            </div>
            <h1 className="text-4xl lg:text-5xl font-extrabold text-dark-800 tracking-tight mb-6">
              {t.audit.title}
            </h1>
            <p className="text-lg text-gray-600 max-w-2xl mx-auto">
              {t.audit.desc}
            </p>
          </div>

          <div className="bg-white rounded-3xl p-6 sm:p-10 shadow-[0_8px_30px_rgb(0,0,0,0.08)] border border-gray-100 relative overflow-hidden">
            {status !== 'success' && (
              <form onSubmit={handleSubmit} className="space-y-6">
                <div>
                  <label htmlFor="audit-url" className="block text-sm font-medium text-gray-700 mb-2">URL Website</label>
                  <input
                    id="audit-url"
                    name="website"
                    type="url"
                    required
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    placeholder={t.audit.urlPlaceholder}
                    className="w-full px-5 py-4 bg-gray-50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-teal-500 focus:border-transparent outline-none transition-all"
                  />
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div>
                    <label htmlFor="audit-name" className="block text-sm font-medium text-gray-700 mb-2">Nama</label>
                    <input
                      id="audit-name"
                      name="name"
                      type="text"
                      required
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder={t.audit.namePlaceholder}
                      className="w-full px-5 py-4 bg-gray-50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-teal-500 focus:border-transparent outline-none transition-all"
                    />
                  </div>
                  <div>
                    <label htmlFor="audit-whatsapp" className="block text-sm font-medium text-gray-700 mb-2">WhatsApp</label>
                    <input
                      id="audit-whatsapp"
                      name="whatsapp"
                      type="tel"
                      required
                      value={whatsapp}
                      onChange={(e) => setWhatsapp(e.target.value)}
                      placeholder={t.audit.whatsappPlaceholder}
                      className="w-full px-5 py-4 bg-gray-50 border border-gray-200 rounded-xl focus:ring-2 focus:ring-teal-500 focus:border-transparent outline-none transition-all"
                    />
                  </div>
                </div>
                <label className="flex items-start gap-3 text-sm text-gray-600">
                  <input
                    type="checkbox"
                    name="consent"
                    required
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-1 h-4 w-4 accent-teal-600"
                  />
                  <span>
                    {t.audit.consent}{' '}
                    <Link to="/kebijakan-privasi" className="text-teal-700 font-semibold hover:underline">
                      {t.audit.privacyLink}
                    </Link>.
                  </span>
                </label>
                {status === 'error' && (
                  <p role="alert" className="text-sm text-red-700 bg-red-50 border border-red-100 rounded-xl px-4 py-3">
                    {t.audit.error}
                  </p>
                )}
                <button
                  type="submit"
                  disabled={status === 'submitting'}
                  className="w-full py-4 bg-teal-700 hover:bg-teal-800 disabled:bg-teal-300 text-white font-bold rounded-xl shadow-lg shadow-teal-500/30 transition-all flex items-center justify-center gap-2 text-lg"
                >
                  <Search size={22} />
                  {status === 'submitting' ? t.audit.submitting : t.audit.submitBtn}
                </button>
              </form>
            )}

            {status === 'success' && (
              <div className="animate-fade-in">
                <div className="text-center mb-10">
                  <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
                    <CheckCircle2 size={40} className="text-green-500" />
                  </div>
                  <h3 className="text-2xl font-bold text-dark-800 mb-2">{t.audit.resultTitle}</h3>
                  <p className="text-gray-600">{t.audit.resultDesc}</p>
                </div>

                <div className="bg-teal-50 rounded-2xl p-8 border border-teal-100 text-center">
                  <h4 className="text-xl font-bold text-dark-800 mb-3">{t.audit.ctaTitle}</h4>
                  <p className="text-gray-600 mb-6">{t.audit.ctaDesc}</p>
                  <button
                    onClick={handleWhatsAppClick}
                    className="inline-flex items-center gap-2 px-8 py-4 bg-teal-700 hover:bg-teal-800 text-white font-bold rounded-xl shadow-lg shadow-teal-500/30 transition-all hover:scale-105"
                  >
                    {t.audit.ctaBtn}
                    <ChevronRight size={20} />
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* New Landing Page Content Below Form */}
          <div className="mt-24">
            <div className="text-center mb-12">
              <h2 className="text-3xl font-extrabold text-dark-800 mb-4">{t.auditLanding.problemTitle}</h2>
              <p className="text-gray-600 text-lg max-w-2xl mx-auto">{t.auditLanding.problemDesc}</p>
            </div>
            
            <div className="grid md:grid-cols-3 gap-8 mb-24">
              {t.auditLanding.problems.map((prob, i) => (
                <div key={i} className="bg-teal-50/50 rounded-2xl p-8 border border-teal-100/50 hover:bg-teal-50 transition-colors">
                  <div className="w-12 h-12 bg-teal-100 text-teal-600 rounded-xl flex items-center justify-center mb-6 font-bold text-xl">
                    {i + 1}
                  </div>
                  <h3 className="text-xl font-bold text-dark-800 mb-3">{prob.title}</h3>
                  <p className="text-gray-600 leading-relaxed">{prob.desc}</p>
                </div>
              ))}
            </div>

            <div className="max-w-3xl mx-auto mb-20">
              <div className="text-center mb-10">
                <h2 className="text-3xl font-extrabold text-dark-800">{t.auditLanding.faqTitle}</h2>
              </div>
              <div className="space-y-4">
                {t.auditLanding.faqs.map((faq, i) => (
                  <div key={i} className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm">
                    <h3 className="text-lg font-bold text-dark-800 mb-2">{faq.q}</h3>
                    <p className="text-gray-600">{faq.a}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </main>

      <Footer />
      <WhatsAppButton />
    </div>
  )
}
