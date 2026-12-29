import LanguageSelector from "@/components/layout/LanguageSelector";
import { useRoute } from "@/hooks/useRoute";
import { AppFooter, AuthCardLayout } from "@kontext-tech/layout";

const AuthLayout: React.FC = () => {
   const { currentRoute } = useRoute();

   const isFullWidth = currentRoute?.fullWidth === true;

   return (
      <div style={{ position: "relative" }}>
         <div style={{ position: "absolute", top: 12, right: 16, zIndex: 10 }}>
            <LanguageSelector showText />
         </div>
         <AuthCardLayout
            isFullWidth={isFullWidth}
            logoAlt="Kontext"
            footer={<AppFooter showDetails={true} />}
         />
      </div>
   );
};

export default AuthLayout;
