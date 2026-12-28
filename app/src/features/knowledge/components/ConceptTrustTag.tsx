import {
   getTrustTierPresentation,
   isStale
} from "@/features/knowledge/utils/conceptPresentation";
import { useTranslation } from "@kontext-tech/i18n";
import type { OkfConceptView } from "@kontext-tech/schema";
import { Space, Tag, Tooltip } from "antd";

interface ConceptTrustTagProps {
   concept: OkfConceptView;
}

/**
 * Server-computed trust tier plus a stale marker when the review date has
 * passed.
 */
const ConceptTrustTag = ({ concept }: ConceptTrustTagProps) => {
   const { t } = useTranslation("knowledge");
   const trust = getTrustTierPresentation(concept);
   const stale = isStale(concept);

   return (
      <Space size={[4, 4]} wrap>
         <Tooltip title={t("trust.tooltip")}>
            <Tag color={trust.color}>{trust.label}</Tag>
         </Tooltip>
         {stale && (
            <Tooltip title={t("trust.staleTooltip")}>
               <Tag color="volcano">{t("trust.stale")}</Tag>
            </Tooltip>
         )}
      </Space>
   );
};

export default ConceptTrustTag;
