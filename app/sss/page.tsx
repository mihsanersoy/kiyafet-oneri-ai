import { getFaqItems } from "@/lib/legalContent";
import { LegalPageShell } from "@/components/LegalPageShell";

export default function SssPage() {
  const faqs = getFaqItems();
  return (
    <LegalPageShell
      title="Sıkça Sorulan Sorular (SSS)"
      subtitle="OptiWear özelliklerinin çalışma mantığı, terleme eğilimi, seyahat valizi, gece modu ve veri güvenliği hakkında merak edilenler"
    >
      <div className="space-y-3">
        {faqs.map((item, idx) => (
          <details
            key={idx}
            open={idx === 0}
            className="group rounded-xl border border-white/15 bg-white/5 px-4 py-3.5 transition hover:border-sky-400/40"
          >
            <summary className="cursor-pointer list-none flex items-center justify-between gap-3 text-sm sm:text-base font-semibold text-white">
              <span>{item.question}</span>
              <span className="text-sky-300 transition-transform group-open:rotate-180">
                ▼
              </span>
            </summary>
            <p className="mt-3 text-xs sm:text-sm leading-relaxed text-slate-300 border-t border-white/10 pt-3">
              {item.answer}
            </p>
          </details>
        ))}
      </div>
    </LegalPageShell>
  );
}
