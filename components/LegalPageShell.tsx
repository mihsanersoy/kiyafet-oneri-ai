import React from "react";
import Link from "next/link";
import { LEGAL_CONFIG, LegalSection } from "@/lib/legalContent";

export function LegalPageShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-950 via-slate-900 to-indigo-950 text-slate-100 py-10 px-4 sm:px-6">
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-slate-950/70 border border-white/15 px-5 py-3.5 backdrop-blur-xl shadow-lg">
          <Link
            href="/"
            className="inline-flex items-center gap-2.5 text-sm font-semibold text-sky-300 hover:text-sky-200 transition"
          >
            <img
              src="/logo.png"
              alt="OptiWear"
              className="h-7 w-7 rounded-lg bg-white p-0.5 object-contain"
            />
            <span>← OptiWear Ana Sayfaya Dön</span>
          </Link>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-300">
            <Link href="/gizlilik" className="hover:text-sky-300 transition">
              Gizlilik
            </Link>
            <span>•</span>
            <Link href="/kvkk" className="hover:text-sky-300 transition">
              KVKK
            </Link>
            <span>•</span>
            <Link href="/kosullar" className="hover:text-sky-300 transition">
              Koşullar
            </Link>
            <span>•</span>
            <Link href="/sss" className="hover:text-sky-300 transition">
              SSS
            </Link>
            <span>•</span>
            <Link href="/destek" className="hover:text-sky-300 transition">
              Destek
            </Link>
          </div>
        </div>

        <div className="rounded-2xl bg-slate-950/75 border border-white/15 p-6 sm:p-8 backdrop-blur-xl shadow-2xl space-y-6">
          <div className="border-b border-white/15 pb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="text-xl sm:text-2xl font-bold text-white">
                {title}
              </h1>
              <p className="text-xs sm:text-sm text-slate-400 mt-1">
                {subtitle ||
                  `Son Güncelleme: ${LEGAL_CONFIG.SON_GUNCELLEME_TARIHI} • Metin Sürümü: v${LEGAL_CONFIG.METIN_SURUMU}`}
              </p>
            </div>
            <span className="rounded-full bg-sky-500/20 border border-sky-400/30 px-3 py-1 text-xs font-semibold text-sky-200">
              OptiWear v{LEGAL_CONFIG.APP_VERSION}
            </span>
          </div>

          {children}
        </div>
      </div>
    </main>
  );
}

export function LegalSectionsView({ sections }: { sections: LegalSection[] }) {
  return (
    <div className="space-y-6">
      {sections.map((sec, idx) => (
        <section key={idx} className="space-y-2">
          <h2 className="text-base sm:text-lg font-semibold text-sky-300">
            {sec.heading}
          </h2>
          <div className="text-sm leading-relaxed text-slate-200 whitespace-pre-line">
            {sec.body}
          </div>
        </section>
      ))}
    </div>
  );
}
