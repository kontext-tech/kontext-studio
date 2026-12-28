import {
   getTrustTierPresentation,
   isStale
} from "@/features/knowledge/utils/conceptPresentation";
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
   const trust = getTrustTierPresentation(concept);
   const stale = isStale(concept);

   return (
      <Space size={[4, 4]} wrap>
         <Tooltip title="Based on the current verification events">
            <Tag color={trust.color}>{trust.label}</Tag>
         </Tooltip>
         {stale && (
            <Tooltip title="The review date has passed. Agents skip this concept until it is verified again.">
               <Tag color="volcano">stale</Tag>
            </Tooltip>
         )}
      </Space>
   );
};

export default ConceptTrustTag;
