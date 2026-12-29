const contentClip = async (page) => {
   // The card ends well above the fold, so a viewport shot is mostly
   // whitespace. The header carries Refresh and Prepare Environment, so crop to
   // the header plus the Runtime Details card rather than the whole page.
   const container = await page.locator(".ant-layout-content").boundingBox();
   const heading = await page
      .getByRole("heading", { name: "Python Environment" })
      .boundingBox();
   const card = await page
      .locator(".ant-layout-content .ant-card")
      .first()
      .boundingBox();
   if (!container || !heading || !card) {
      throw new Error("Python environment layout is not measurable.");
   }
   const top = heading.y - 12;
   const bottom = Math.min(
      card.y + card.height + 24,
      container.y + container.height
   );
   return {
      x: container.x + 1,
      y: top,
      width: container.width - 2,
      height: bottom - top
   };
};

/** Screen: the Python runtime inspector. */
export default {
   translations: {
      "zh-CN": {
         steps: {
            "python-environment": {
               caption:
                  "**Python 环境**会显示运行时标识、后端、Python 版本、配置、包数量和准备状态，并提供准备或刷新运行时以及安装额外包的操作。"
            }
         }
      }
   },
   id: "screen:python-environment",
   page: "12-python-environment",
   stage: "configured",
   order: 120,
   slot: 1,
   goto: "/settings/python-environment",
   steps: [
      {
         id: "python-environment",
         caption:
            "**Python Environment** reports the runtime identity, backend, Python version, profile, package count, and preparation status, with actions to prepare or refresh the runtime and install extra packages.",
         before: async (page) => {
            await page.getByText("Runtime Details").first().waitFor();
         },
         screenshotClip: contentClip
      }
   ]
};
