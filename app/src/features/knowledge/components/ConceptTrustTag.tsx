import {
   getTrustTierPresentation,
   isStale
} from "@/features/knowledge/utils/conceptPresentation";
import type { OkfConcept } from "@kontext-tech/schema";
import { Space, Tag, Tooltip } from "antd";

interface ConceptTrustTagProps {
   concept: OkfConcept;
}

/**
 * Trust tier (OKF v0.3 §5.3) computed from current verification events, plus a
 * stale marker when the review date has passed.
 */
const ConceptTrustTag = ({ concept }: ConceptTrustTagProps) => {
   const trust = getTrustTierPresentation(concept);
   const stale = isStale(concept);

   return (
      <Space size={[4, 4]} wrap>
         <Tooltip title="Trust tier from current verification events (OKF §5.3)">
            <Tag color={trust.color}>{trust.label}</Tag>
         </Tooltip>
         {stale && (
            <Tooltip title="The review date has passed; agents stop using this until it is re-verified">
               <Tag color="volcano">stale</Tag>
            </Tooltip>
         )}
      </Space>
   );
};

export default ConceptTrustTag;
