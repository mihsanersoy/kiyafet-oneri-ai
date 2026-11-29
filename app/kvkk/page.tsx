import { getLegalDocument } from "@/lib/legalContent";
import { LegalPageShell, LegalSectionsView } from "@/components/LegalPageShell";

export default function KvkkPage() {
  const doc = getLegalDocument("kvkk_notice");
  return (
    <LegalPageShell title={doc.title}>
      <LegalSectionsView sections={doc.sections} />
    </LegalPageShell>
  );
}
