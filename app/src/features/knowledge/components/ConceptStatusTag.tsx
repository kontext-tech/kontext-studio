import { getConceptStatus } from "@/features/knowledge/utils/conceptPresentation";
import { useTranslation } from "@kontext-tech/i18n";
import type { OkfConcept } from "@kontext-tech/schema";
import { Tag } from "antd";

interface ConceptStatusTagProps {
   concept: OkfConcept;
}

const ConceptStatusTag = ({ concept }: ConceptStatusTagProps) => {
   useTranslation("knowledge");
   const status = getConceptStatus(concept);
   return <Tag color={status.color}>{status.label}</Tag>;
};

export default ConceptStatusTag;
