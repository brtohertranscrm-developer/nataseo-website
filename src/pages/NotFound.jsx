import { Helmet } from 'react-helmet-async'
import { Link } from 'react-router-dom'
import Logo from '../components/Logo'

export default function NotFound() {
  return (
    <main className="min-h-screen bg-mesh flex items-center justify-center px-4 text-center">
      <Helmet>
        <title>Halaman Tidak Ditemukan | NataSEO</title>
        <meta name="description" content="Halaman yang Anda cari tidak tersedia." />
        <meta name="robots" content="noindex, nofollow" />
      </Helmet>
      <div className="max-w-lg">
        <div className="flex justify-center mb-8"><Logo size="lg" white /></div>
        <p className="text-teal-300 font-bold tracking-widest uppercase mb-3">404</p>
        <h1 className="text-4xl sm:text-5xl font-extrabold text-white mb-5">Halaman tidak ditemukan</h1>
        <p className="text-gray-300 text-lg mb-8">
          Alamat mungkin berubah atau halaman sudah tidak tersedia. Kembali ke beranda untuk melihat layanan NataSEO.
        </p>
        <Link
          to="/"
          className="inline-flex px-7 py-3.5 bg-teal-700 hover:bg-teal-800 text-white font-bold rounded-xl transition-colors"
        >
          Kembali ke Beranda
        </Link>
      </div>
    </main>
  )
}
