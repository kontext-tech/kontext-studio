/// <reference types="jest" />

import { getModelProcessingMeta } from "@kontext-tech/common";
import type {
   CuratedModel,
   ModelProviderDefinition
} from "@kontext-tech/schema";
import {
   filterCuratedModelsForProvider,
   pruneCredentialRefs,
   pruneProviderConfig
} from "../modelProviderFormConfig";

const providerDefinitions: ModelProviderDefinition[] = [
   {
      connectionKind: "openai_compatible",
      displayName: "OpenAI-Compatible",
      adapterType: "openai_compatible",
      requiredConfigFields: ["endpointBaseUrl"],
      optionalConfigFields: [],
      requiredCredentialFields: [],
      optionalCredentialFields: ["apiKeyRef"],
      supportsCustomEndpoint: true
   },
   {
      connectionKind: "bedrock",
      displayName: "AWS Bedrock",
      adapterType: "bedrock_native",
      requiredConfigFields: ["region"],
      optionalConfigFields: [],
      requiredCredentialFields: ["accessKeyIdRef", "secretAccessKeyRef"],
      optionalCredentialFields: ["sessionTokenRef"],
      supportsCustomEndpoint: false
   }
];

const curatedModels: CuratedModel[] = [
   {
      canonicalModelId: "google/gemma-4-26b-a4b",
      name: "Google Gemma 4 26B A4B",
      reasoningSupported: false,
      supportedConnectionKinds: ["lm_studio", "ollama"],
      providerModelAliases: {}
   },
   {
      canonicalModelId: "deepseek/deepseek-chat",
      name: "DeepSeek Chat",
      reasoningSupported: true,
      supportedConnectionKinds: ["deepseek"],
      providerModelAliases: {
         deepseek: "deepseek-chat"
      }
   },
   {
      canonicalModelId: "openai/gpt-4o-mini",
      name: "OpenAI GPT-4o Mini",
      reasoningSupported: true,
      supportedConnectionKinds: ["openai", "openrouter"],
      providerModelAliases: { openai: "gpt-4o-mini" }
   }
];

describe("modelProviderFormConfig", () => {
   it("filters curated models by provider kind", () => {
      const filtered = filterCuratedModelsForProvider(
         curatedModels,
         "deepseek"
      );

      expect(filtered.map((model) => model.canonicalModelId)).toEqual([
         "deepseek/deepseek-chat"
      ]);
   });

   it("requires exact supportedConnectionKinds membership", () => {
      const uncategorized: CuratedModel[] = [
         {
            canonicalModelId: "custom/model",
            name: "Custom Model",
            reasoningSupported: false,
            supportedConnectionKinds: [],
            providerModelAliases: {}
         }
      ];

      expect(filterCuratedModelsForProvider(uncategorized, "deepseek")).toEqual(
         []
      );
      expect(filterCuratedModelsForProvider(uncategorized, null)).toEqual(
         uncategorized
      );
   });

   it("keeps only the credential refs supported by the selected provider", () => {
      const bedrockDefinition = providerDefinitions[1];
      const refs = pruneCredentialRefs(
         {
            apiKeyRef: "sk-test",
            accessKeyIdRef: "AKIA123",
            secretAccessKeyRef: "secret",
            sessionTokenRef: "token"
         },
         bedrockDefinition
      );

      expect(refs).toEqual({
         accessKeyIdRef: "AKIA123",
         secretAccessKeyRef: "secret",
         sessionTokenRef: "token"
      });
   });

   it("retains the vertex project and location config fields", () => {
      const vertexDefinition: ModelProviderDefinition = {
         connectionKind: "google_vertex",
         displayName: "Google Vertex AI",
         adapterType: "google_vertex_native",
         requiredConfigFields: ["projectId"],
         optionalConfigFields: ["location"],
         requiredCredentialFields: [],
         optionalCredentialFields: ["apiKeyRef"],
         supportsCustomEndpoint: false
      };

      const config = pruneProviderConfig(
         {
            projectId: "my-project",
            location: "us-central1",
            endpointBaseUrl: "https://should-be-dropped"
         },
         vertexDefinition
      );

      expect(config).toEqual({
         projectId: "my-project",
         location: "us-central1"
      });
   });
});

describe("getModelProcessingMeta", () => {
   it("treats the default Ollama and LM Studio endpoints as local", () => {
      expect(getModelProcessingMeta("ollama").label).toBe("Local");
      expect(
         getModelProcessingMeta("lm_studio", "http://localhost:1234/v1").label
      ).toBe("Local");
   });

   it("does not assume a self-hosted provider is local", () => {
      expect(
         getModelProcessingMeta("ollama", "https://models.example.com/v1").label
      ).toBe("External");
   });

   it("uses the resolved endpoint for OpenAI-compatible connections", () => {
      expect(
         getModelProcessingMeta("openai_compatible", "http://127.0.0.1:8000/v1")
            .label
      ).toBe("Local");
      expect(
         getModelProcessingMeta(
            "openai_compatible",
            "https://gateway.example.com/v1"
         ).label
      ).toBe("External");
   });

   it("keeps dedicated cloud providers external", () => {
      expect(getModelProcessingMeta("openai").label).toBe("External");
      expect(getModelProcessingMeta("ollama_cloud").label).toBe("External");
   });

   it("fails closed for missing or invalid custom endpoints", () => {
      expect(getModelProcessingMeta("openai_compatible").label).toBe(
         "External"
      );
      expect(getModelProcessingMeta("ollama", "not a URL").label).toBe(
         "External"
      );
   });
});
