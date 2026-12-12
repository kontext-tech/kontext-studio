import { AccountService } from "@kontext-tech/account";
import { useService } from "@kontext-tech/app-runtime/hooks";
import { useUiFeedback } from "@kontext-tech/ui";
import { useCallback, useState } from "react";
import { distributionSpecForModule } from "../utils/pythonMissingModule";

export interface MissingPythonPackageInstaller {
   install: (moduleName: string) => Promise<void>;
   installingModule: string | null;
}

/**
 * Install an optional package a Python block asked for but the managed
 * environment does not ship. The backend records it and extends the import
 * whitelist, so the same block can be re-run afterwards.
 */
export function useInstallMissingPythonPackage(): MissingPythonPackageInstaller {
   const accountService = useService(AccountService);
   const feedback = useUiFeedback();
   const [installingModule, setInstallingModule] = useState<string | null>(
      null
   );

   const install = useCallback(
      async (moduleName: string) => {
         const spec = distributionSpecForModule(moduleName);
         setInstallingModule(moduleName);
         try {
            const result = await accountService.installPythonPackages({
               specs: [spec]
            });

            if (!result.succeed) {
               feedback.error(
                  result.error?.title || `Could not install ${spec}.`
               );
               return;
            }

            feedback.success(`Installed ${spec}. Re-run the block to use it.`);
         } finally {
            setInstallingModule(null);
         }
      },
      [accountService, feedback]
   );

   return { install, installingModule };
}
