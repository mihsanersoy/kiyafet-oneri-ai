import { getLegalDocument } from "@/lib/legalContent";
import { LegalPageShell, LegalSectionsView } from "@/components/LegalPageShell";

export default function KosullarPage() {
  const doc = getLegalDocument("terms_of_use");
  return (
    <LegalPageShell title={doc.title}>
      <LegalSectionsView sections={doc.sections} />
    </LegalPageShell>
  );
}
