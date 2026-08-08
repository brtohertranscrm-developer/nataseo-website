import { Helmet } from 'react-helmet-async'
import { Link } from 'react-router-dom'
import Navbar from '../components/Navbar'
import Footer from '../components/Footer'
import WhatsAppButton from '../components/WhatsAppButton'

const TITLE = 'Kebijakan Privasi | NataSEO'
const DESCRIPTION = 'Kebijakan privasi NataSEO mengenai data yang dikirim melalui formulir konsultasi dan permintaan audit SEO.'
const URL = 'https://nataseo.asia/kebijakan-privasi'

export default function PrivacyPolicy() {
  return (
    <div className="min-h-screen bg-white">
      <Helmet>
        <title>{TITLE}</title>
        <meta name="description" content={DESCRIPTION} />
        <meta name="robots" content="index, follow" />
        <link rel="canonical" href={URL} />
        <meta property="og:type" content="website" />
        <meta property="og:title" content={TITLE} />
        <meta property="og:description" content={DESCRIPTION} />
        <meta property="og:url" content={URL} />
        <meta property="og:image" content="https://nataseo.asia/og-image.webp" />
        <meta name="twitter:card" content="summary_large_image" />
      </Helmet>

      <Navbar />
      <main className="pt-28 pb-20">
        <article className="legal-content max-w-3xl mx-auto px-4 sm:px-6 lg:px-8">
          <Link to="/" className="text-teal-600 font-semibold no-underline">← Kembali ke Beranda</Link>
          <h1 className="mt-8 text-4xl font-extrabold text-dark-800">Kebijakan Privasi</h1>
          <p className="text-sm text-gray-500">Terakhir diperbarui: 8 Agustus 2026</p>

          <h2>Data yang kami kumpulkan</h2>
          <p>
            Saat Anda mengisi formulir konsultasi atau permintaan audit SEO, kami dapat menerima nama,
            alamat email, nomor telepon atau WhatsApp, alamat website, layanan yang diminati, dan pesan Anda.
          </p>

          <h2>Tujuan penggunaan data</h2>
          <p>
            Data tersebut hanya digunakan untuk menanggapi permintaan Anda, menyiapkan analisis atau proposal,
            dan berkomunikasi mengenai layanan NataSEO yang Anda minta. Kami tidak menjual data pribadi Anda.
          </p>

          <h2>Penyedia formulir</h2>
          <p>
            Pengiriman formulir diproses melalui Formspree sebagai penyedia layanan formulir pihak ketiga.
            Dengan mengirim formulir, data Anda akan diproses oleh layanan tersebut untuk diteruskan kepada NataSEO.
          </p>

          <h2>Penyimpanan dan penghapusan</h2>
          <p>
            Data disimpan hanya selama diperlukan untuk menindaklanjuti komunikasi dan kebutuhan administrasi yang sah.
            Anda dapat meminta akses, koreksi, atau penghapusan data dengan menghubungi
            {' '}<a href="mailto:hello@pandupradana.my.id">hello@pandupradana.my.id</a>.
          </p>

          <h2>Kontak</h2>
          <p>
            Pertanyaan mengenai kebijakan ini dapat dikirim ke
            {' '}<a href="mailto:hello@pandupradana.my.id">hello@pandupradana.my.id</a>
            {' '}atau WhatsApp <a href="https://wa.me/6285159966646">+62 851-5996-6646</a>.
          </p>
        </article>
      </main>
      <Footer />
      <WhatsAppButton />
    </div>
  )
}
