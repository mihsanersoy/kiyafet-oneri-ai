"use client";

import React, { useState } from "react";
import { LEGAL_CONFIG } from "@/lib/legalContent";
import { LegalPageShell } from "@/components/LegalPageShell";

export default function DestekPage() {
  const defaultSubject = `OptiWear v${LEGAL_CONFIG.APP_VERSION}+${LEGAL_CONFIG.APP_BUILD_NUMBER} - Destek / Hata Bildirimi`;
  const buildTemplate = (withDiag: boolean) => {
    const ua =
      typeof navigator !== "undefined" ? navigator.userAgent : "Web Tarayıcı";
    const diag = withDiag
      ? `\n\n--- Teknik Tanılama Özeti (Düzenleyebilirsiniz) ---\n• Uygulama Sürümü: v${LEGAL_CONFIG.APP_VERSION} (Derleme ${LEGAL_CONFIG.APP_BUILD_NUMBER})\n• Platform / Tarayıcı: ${ua}\n*(Not: Kişisel veriler otomatik gönderilmez)*`
      : "";
    return `Merhaba OptiWear Destek Ekibi,\n\nYaşadığım durumu veya önerimi aşağıda paylaşıyorum:\n- [Lütfen buraya mesajınızı yazın]${diag}`;
  };

  const [includeDiag, setIncludeDiag] = useState(true);
  const [subject, setSubject] = useState(defaultSubject);
  const [body, setBody] = useState(() => buildTemplate(true));

  const mailtoHref = `mailto:${encodeURIComponent(
    LEGAL_CONFIG.DESTEK_EPOSTA
  )}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;

  return (
    <LegalPageShell
      title="Bize Ulaşın / Destek & Hata Bildir"
      subtitle={`Destek E-postası: ${LEGAL_CONFIG.DESTEK_EPOSTA}`}
    >
      <div className="space-y-5">
        <div className="rounded-xl bg-sky-500/10 border border-sky-400/25 p-4 text-xs sm:text-sm text-slate-200 space-y-1.5">
          <p className="font-semibold text-sky-300">
            İletişim & Tahmini Yanıt Süresi
          </p>
          <p>
            Sorularınız, KVKK başvurularınız veya hata bildirimleriniz için{" "}
            <strong className="text-white">{LEGAL_CONFIG.DESTEK_EPOSTA}</strong>{" "}
            adresine e-posta gönderebilirsiniz. Test aşamasında taleplere
            genellikle 2-5 iş günü içerisinde dönüş yapılmaktadır{" "}
            <span className="text-amber-300">
              [DOLDURULACAK: Resmi Yanıt Süresi]
            </span>
            .
          </p>
        </div>

        <div className="space-y-4">
          <div className="flex items-center justify-between gap-3 rounded-xl border border-white/15 bg-white/5 px-4 py-3">
            <div>
              <p className="text-sm font-medium text-white">
                Sürüm ve işletim sistemi / tarayıcı bilgisini mesaja ekle
              </p>
              <p className="text-xs text-slate-400">
                Göndermeden önce aşağıdaki önizleme kutusundan istediğiniz gibi
                düzenleyebilirsiniz; hiçbir kişisel veri otomatik gönderilmez.
              </p>
            </div>
            <input
              type="checkbox"
              checked={includeDiag}
              onChange={(e) => {
                const next = e.target.checked;
                setIncludeDiag(next);
                setBody(buildTemplate(next));
              }}
              className="h-5 w-5 accent-sky-500 cursor-pointer"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              E-posta Konusu (Sürüm Otomatik Eklendi)
            </label>
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full rounded-xl border border-white/20 bg-white/10 px-3.5 py-2.5 text-sm text-white focus:border-sky-400 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Mesajınız & Düzenlenebilir Önizleme
            </label>
            <textarea
              rows={9}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              className="w-full rounded-xl border border-white/20 bg-white/10 p-3.5 text-sm text-white focus:border-sky-400 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap gap-3">
            <a
              href={mailtoHref}
              className="inline-flex items-center justify-center rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-sm px-5 py-2.5 transition shadow-md"
            >
              ✉️ E-posta Uygulamasında Aç ({LEGAL_CONFIG.DESTEK_EPOSTA})
            </a>
            <a
              href={LEGAL_CONFIG.GITHUB_ISSUES_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center justify-center rounded-xl border border-white/20 bg-white/10 hover:bg-white/15 text-slate-100 font-medium text-sm px-5 py-2.5 transition"
            >
              🐞 GitHub Issues Üzerinden Bildir
            </a>
          </div>
        </div>
      </div>
    </LegalPageShell>
  );
}
