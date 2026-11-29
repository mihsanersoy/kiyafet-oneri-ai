// [HUKUKİ İNCELEME GEREKLİ]
// Geliştirici Notu: Bu modül, mobil uygulama ile web arayüzünün aynı metinleri
// tek bir kaynaktan (`mobile/assets/legal/legal_content.json`) okumasını sağlar.

import rawLegalJson from "../mobile/assets/legal/legal_content.json";

export interface LegalSection {
  heading: string;
  body: string;
}

export interface LegalDocumentData {
  title: string;
  sections: LegalSection[];
}

export interface FaqItemData {
  question: string;
  answer: string;
}

const rawConfig = rawLegalJson.config || {};

function valueOrPlaceholder(raw: string | undefined, key: string): string {
  const trimmed = (raw || "").trim();
  if (!trimmed) {
    return `[DOLDURULACAK: ${key}]`;
  }
  return trimmed;
}

export const LEGAL_CONFIG = {
  DESTEK_EPOSTA: valueOrPlaceholder(rawConfig.DESTEK_EPOSTA, "DESTEK_EPOSTA"),
  VERI_SORUMLUSU_ADI: valueOrPlaceholder(
    rawConfig.VERI_SORUMLUSU_ADI,
    "VERI_SORUMLUSU_ADI"
  ),
  VERI_SORUMLUSU_ILETISIM: valueOrPlaceholder(
    rawConfig.VERI_SORUMLUSU_ILETISIM,
    "VERI_SORUMLUSU_ILETISIM"
  ),
  SUNUCU_BOLGESI: valueOrPlaceholder(
    rawConfig.SUNUCU_BOLGESI,
    "SUNUCU_BOLGESI"
  ),
  SAKLAMA_SURESI: valueOrPlaceholder(
    rawConfig.SAKLAMA_SURESI,
    "SAKLAMA_SURESI"
  ),
  SON_GUNCELLEME_TARIHI: valueOrPlaceholder(
    rawConfig.SON_GUNCELLEME_TARIHI,
    "SON_GUNCELLEME_TARIHI"
  ),
  METIN_SURUMU: valueOrPlaceholder(rawConfig.METIN_SURUMU, "METIN_SURUMU"),
  GITHUB_ISSUES_URL:
    rawConfig.GITHUB_ISSUES_URL ||
    "https://github.com/mihsanersoy/kiyafet-oneri-ai/issues",
  APP_VERSION: rawConfig.APP_VERSION || "1.7.0",
  APP_BUILD_NUMBER: rawConfig.APP_BUILD_NUMBER || "7",
  BRAND_STATUS_NOTE:
    rawConfig.BRAND_STATUS_NOTE ||
    "OptiWear proje ve test aşamasında kullanılan tescilsiz uygulama adıdır; ileride değiştirilebilir.",
};

export function interpolateLegalText(template: string): string {
  return template
    .replaceAll("{{DESTEK_EPOSTA}}", LEGAL_CONFIG.DESTEK_EPOSTA)
    .replaceAll("{{VERI_SORUMLUSU_ADI}}", LEGAL_CONFIG.VERI_SORUMLUSU_ADI)
    .replaceAll(
      "{{VERI_SORUMLUSU_ILETISIM}}",
      LEGAL_CONFIG.VERI_SORUMLUSU_ILETISIM
    )
    .replaceAll("{{SUNUCU_BOLGESI}}", LEGAL_CONFIG.SUNUCU_BOLGESI)
    .replaceAll("{{SAKLAMA_SURESI}}", LEGAL_CONFIG.SAKLAMA_SURESI)
    .replaceAll("{{SON_GUNCELLEME_TARIHI}}", LEGAL_CONFIG.SON_GUNCELLEME_TARIHI)
    .replaceAll("{{METIN_SURUMU}}", LEGAL_CONFIG.METIN_SURUMU)
    .replaceAll("{{BRAND_STATUS_NOTE}}", LEGAL_CONFIG.BRAND_STATUS_NOTE);
}

export function getLegalDocument(
  key: "privacy_policy" | "kvkk_notice" | "terms_of_use"
): LegalDocumentData {
  const doc = rawLegalJson[key];
  return {
    title: doc.title,
    sections: doc.sections.map((s) => ({
      heading: s.heading,
      body: interpolateLegalText(s.body),
    })),
  };
}

export function getFaqItems(): FaqItemData[] {
  return (rawLegalJson.faqs || []).map((item) => ({
    question: item.question,
    answer: interpolateLegalText(item.answer),
  }));
}

export const CONSENT_TEXTS = {
  kvkkCheckboxLabel: rawLegalJson.consent_texts.kvkk_checkbox_label,
  aiCheckboxLabel: rawLegalJson.consent_texts.ai_checkbox_label,
  withdrawalEffectNotice: rawLegalJson.consent_texts.withdrawal_effect_notice,
};
