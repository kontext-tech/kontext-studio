import { getLocale, i18n, setLocale } from "../i18n";
import {
   DEFAULT_LOCALE,
   LOCALE_OPTIONS,
   SUPPORTED_LOCALES,
   matchLocale,
   normalizeLocale
} from "../locales";
import { NAMESPACES, resources } from "../resources";
import { translate } from "../translate";

type Catalog = Record<string, unknown>;
type FlattenedCatalog = Map<string, string>;

function flattenCatalog(catalog: Catalog, prefix = ""): FlattenedCatalog {
   const flattened: FlattenedCatalog = new Map();

   for (const [key, value] of Object.entries(catalog)) {
      const path = prefix ? `${prefix}.${key}` : key;

      if (typeof value === "string") {
         flattened.set(path, value);
      } else if (value && typeof value === "object" && !Array.isArray(value)) {
         for (const [nestedKey, nestedValue] of flattenCatalog(
            value as Catalog,
            path
         )) {
            flattened.set(nestedKey, nestedValue);
         }
      } else {
         throw new Error(
            `Catalog value at "${path}" must be a string or object`
         );
      }
   }

   return flattened;
}

function placeholders(value: string): string[] {
   return [...value.matchAll(/\{\{\s*([\w.]+)\s*\}\}/g)]
      .map((match) => match[1])
      .sort();
}

describe("locale resolution", () => {
   it("recognizes supported locales and common variants", () => {
      expect(matchLocale("zh")).toBe("zh-CN");
      expect(matchLocale("zh-CN")).toBe("zh-CN");
      expect(matchLocale("zh_cn")).toBe("zh-CN");
      expect(matchLocale("zh-Hans")).toBe("zh-CN");
      expect(matchLocale("zh-TW")).toBe("zh-CN");
      expect(matchLocale("en")).toBe("en");
      expect(matchLocale("en-US")).toBe("en");
      expect(matchLocale("fr-FR")).toBeNull();
      expect(matchLocale(null)).toBeNull();
   });

   it("falls back to the default locale for unknown values", () => {
      expect(normalizeLocale("fr-FR")).toBe(DEFAULT_LOCALE);
      expect(normalizeLocale(undefined)).toBe(DEFAULT_LOCALE);
      expect(normalizeLocale("zh-tW")).toBe("zh-CN");
   });

   it("publishes native labels for every supported locale", () => {
      expect(LOCALE_OPTIONS.map((option) => option.value)).toEqual([
         ...SUPPORTED_LOCALES
      ]);
      for (const option of LOCALE_OPTIONS) {
         expect(option.label.trim().length).toBeGreaterThan(0);
      }
   });
});

describe("catalog integrity", () => {
   it.each([...NAMESPACES])(
      "keeps en and zh-CN keys and placeholders aligned for %s",
      (namespace) => {
         const enCatalog = flattenCatalog(resources.en[namespace] as Catalog);
         const zhCatalog = flattenCatalog(
            resources["zh-CN"][namespace] as Catalog
         );

         expect([...zhCatalog.keys()].sort()).toEqual(
            [...enCatalog.keys()].sort()
         );

         for (const [key, enValue] of enCatalog) {
            const zhValue = zhCatalog.get(key);
            expect(zhValue?.trim().length ?? 0).toBeGreaterThan(0);
            expect(placeholders(zhValue ?? "")).toEqual(placeholders(enValue));
         }
      }
   );
});

describe("runtime translation", () => {
   afterEach(async () => {
      await setLocale("en");
   });

   it("translates using the active locale and interpolates variables", async () => {
      await setLocale("zh-CN");
      expect(getLocale()).toBe("zh-CN");
      expect(i18n.language).toBe("zh-CN");
      expect(translate("common", "actions.edit")).toBe("编辑");
      expect(
         translate("common", "language.current", { language: "简体中文" })
      ).toBe("语言：简体中文");
   });

   it("falls back to English for missing keys", async () => {
      await setLocale("zh-CN");
      expect(translate("common", "this.key.does.not.exist")).toBe(
         "this.key.does.not.exist"
      );
   });

   it("renders intentionally empty translations as empty strings", async () => {
      await setLocale("en");
      expect(translate("chat", "newChat.headingTrail")).toBe("");
      await setLocale("zh-CN");
      expect(translate("chat", "newChat.headingTrail")).toBe("提问");
   });
});
