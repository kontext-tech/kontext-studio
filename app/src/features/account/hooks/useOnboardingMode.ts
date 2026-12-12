import { LOCAL_STORAGE_KEYS } from "@kontext-tech/common";
import { useCallback, useEffect, useState } from "react";

export type OnboardingMode = "guided" | "expert";

const DEFAULT_MODE: OnboardingMode = "guided";

const readStoredMode = (): OnboardingMode => {
   if (typeof window === "undefined") {
      return DEFAULT_MODE;
   }

   const stored = window.localStorage.getItem(
      LOCAL_STORAGE_KEYS.ONBOARDING_MODE
   );
   return stored === "expert" || stored === "guided" ? stored : DEFAULT_MODE;
};

/**
 * Presentation preference for local users: guided keeps advanced setup
 * surfaces out of the way until they are needed; expert restores the full UI.
 */
export function useOnboardingMode() {
   const [mode, setModeState] = useState<OnboardingMode>(readStoredMode);

   useEffect(() => {
      const handleStorage = (event: StorageEvent) => {
         if (event.key === LOCAL_STORAGE_KEYS.ONBOARDING_MODE) {
            setModeState(readStoredMode());
         }
      };

      window.addEventListener("storage", handleStorage);
      return () => window.removeEventListener("storage", handleStorage);
   }, []);

   const setMode = useCallback((nextMode: OnboardingMode) => {
      window.localStorage.setItem(LOCAL_STORAGE_KEYS.ONBOARDING_MODE, nextMode);
      setModeState(nextMode);
   }, []);

   return { mode, setMode, isGuided: mode === "guided" };
}
