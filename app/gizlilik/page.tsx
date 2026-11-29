import { getLegalDocument } from "@/lib/legalContent";
import { LegalPageShell, LegalSectionsView } from "@/components/LegalPageShell";

export default function GizlilikPage() {
  const doc = getLegalDocument("privacy_policy");
  return (
    <LegalPageShell title={doc.title}>
      <LegalSectionsView sections={doc.sections} />
    </LegalPageShell>
  );
}
