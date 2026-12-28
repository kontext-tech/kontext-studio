/**
 * Screen: model providers and the add-provider form.
 *
 * Capture seeds one connection (Ollama Cloud) with a placeholder key. The form
 * is opened but not submitted, so the screenshot never needs a real credential.
 */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "model-providers": {
               caption:
                  "**设置 → AI 模型**会按提供商类型对连接进行分组。选择提供商标签页即可查看其连接；每张卡片都会显示模型、是否为默认连接以及已配置的凭据。"
            },
            "add-provider": {
               caption:
                  "**添加提供商**用于选择提供商、精选模型、显示名称以及所需的凭据或端点。对话框中的**添加提供商**按钮会在保存前检查必填字段。"
            },
            "edit-provider": {
               caption:
                  "**编辑**会重新打开已保存的连接，显示其模型、端点和可用性。已存储的凭据不会显示；若需保留凭据，请将字段留空。"
            },
            "provider-validation": {
               caption:
                  "如果未填写必填字段就保存，系统会在表单中提示，因此在表单有效之前不会存储任何内容。"
            }
         }
      }
   },
   id: "screen:model-providers",
   page: "10-connect-a-model-provider",
   stage: "configured",
   order: 100,
   goto: "/settings/ai-models",
   steps: [
      {
         id: "model-providers",
         caption:
            "**Settings → AI Models** groups connections by provider type. Select a provider tab to see its connections; each card shows the model, whether it is the default, and which credentials are configured.",
         before: async (page) => {
            await page.getByRole("tab", { name: /Ollama Cloud/ }).click();
            await page
               .getByText("DeepSeek V4.1 Flash (Ollama Cloud)")
               .first()
               .waitFor();
         },
         target: (page) => page.locator(".ant-card").first()
      },
      {
         id: "add-provider",
         caption:
            "**Add Provider** chooses a provider, a curated model, a display name, and the credentials or endpoint it needs. **Add Provider** in the dialog checks the required fields before saving.",
         before: async (page) => {
            await page.getByRole("button", { name: "Add Provider" }).click();
            await page.getByRole("dialog").waitFor({ state: "visible" });
            await page.waitForTimeout(800);
         }
      },
      {
         id: "edit-provider",
         caption:
            "**Edit** reopens a saved connection with its model, endpoint, and availability. Stored credentials are not shown; leave the field blank to keep them.",
         before: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
            await page.getByRole("button", { name: "Edit" }).first().click();
            await page
               .getByRole("dialog")
               .getByText("Edit Provider", { exact: true })
               .waitFor();
         },
         after: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
         }
      },
      {
         id: "provider-validation",
         caption:
            "Saving without a required field reports it in place, so nothing is stored until the form is valid.",
         before: async (page) => {
            await page.getByRole("button", { name: "Add Provider" }).click();
            const dialog = page.getByRole("dialog");
            await dialog.waitFor({ state: "visible" });
            await dialog
               .getByRole("button", { name: "Add Provider" })
               .click();
            await dialog.getByText("Please enter or select a model").waitFor();
         },
         after: async (page) => {
            await page.getByRole("button", { name: "Cancel" }).click();
         }
      }
   ]
};
