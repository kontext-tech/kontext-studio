# Connect an AI model

Chat needs a model. An **AI model** connection pairs a provider with the model
to use, where the endpoint lives, and the credentials that authorize it. A
local workspace starts with the curated model catalog but no connections, so
the first chat asks you to add one.

Model connections are user-level, not project-level. A connection you add is
available to every project you can open.

## What a model receives

The workspace, SQL queries, and Python execution stay on your machine. A model
with a local endpoint also processes prompts locally. A cloud or other external
endpoint receives the prompt and the context needed to answer it, which can
include table and column names, attachment metadata, code, tool results, and
query-result previews containing data rows. The provider or endpoint operator's
terms govern its handling of those payloads.

The connection card and chat model picker mark each model **Local** or
**External** from its resolved endpoint. Check the endpoint when self-hosting:
choosing Ollama, LM Studio, or OpenAI-compatible does not by itself prove that
the server is on your machine.

## Supported providers

| Provider | Connection type | Credentials | Notes |
| --- | --- | --- | --- |
| LM Studio | Local, OpenAI-compatible | Optional API key | Default endpoint `http://localhost:1234/v1` |
| Ollama | Local, OpenAI-compatible | Optional API key | Default endpoint `http://localhost:11434/v1` |
| Ollama Cloud | Cloud, native | API key | Default endpoint `https://ollama.com` |
| OpenAI | Cloud, native | API key | Endpoint can be overridden |
| Anthropic | Cloud, native | API key | Claude models |
| Google Gemini | Cloud, native | API key | Gemini models |
| Google Vertex AI | Cloud, native | Application Default Credentials or API key | Also needs a Google Cloud project and location |
| DeepSeek | Cloud, OpenAI-compatible | API key | Default endpoint `https://api.deepseek.com/v1` |
| Mistral | Cloud, OpenAI-compatible | API key | Default endpoint `https://api.mistral.ai/v1` |
| OpenRouter | Cloud, OpenAI-compatible | API key | Default endpoint `https://openrouter.ai/api/v1` |
| Azure OpenAI | Cloud, native | API key | Needs the resource endpoint and deployment name; API version optional |
| AWS Bedrock | Cloud, native | AWS access key and secret | Needs a region; optional session token |
| OpenAI-Compatible | Any endpoint | Optional API key | Use for a gateway or a provider without a dedicated type |

For each provider you choose a curated model from the catalog, or type any model
id the provider supports. The connection also gets a display name, so a project
can tell two connections to the same provider apart.

## Add or edit a provider

Open **Settings → AI Models** from the sidebar, the account menu, or the
**Connect** action in the Home setup checklist, and select **Add Provider**. Choose
the provider, pick or type the model, give the connection a name, then fill in
the endpoint or credentials that provider requires. **Enabled** makes the
connection usable; **Default Provider** makes it the first choice for new chats.
**Add Provider** checks the required fields before saving; use **Test
connection** on a saved card to verify credentials and reachability. **Edit**
reopens the same form for a saved connection, and missing required fields are
reported in place instead of saving a partial connection.

<!-- docs:capture 10-connect-a-model-provider hash=cfa5d1785309 -->
1. **Settings → AI Models** groups connections by provider type. Select a provider tab to see its connections; each card shows the model, whether it is the default, and which credentials are configured.
   ![Settings → AI Models groups connections by provider type. Select a provider tab to see its connections; each card shows the model, whether it is the default, and which credentials are configured.](assets/10-connect-a-model-provider/model-providers.png)
2. **Add Provider** chooses a provider, a curated model, a display name, and the credentials or endpoint it needs. **Add Provider** in the dialog checks the required fields before saving.
   ![Add Provider chooses a provider, a curated model, a display name, and the credentials or endpoint it needs. Add Provider in the dialog checks the required fields before saving.](assets/10-connect-a-model-provider/add-provider.png)
3. **Edit** reopens a saved connection with its model, endpoint, and availability. Stored credentials are not shown; leave the field blank to keep them.
   ![Edit reopens a saved connection with its model, endpoint, and availability. Stored credentials are not shown; leave the field blank to keep them.](assets/10-connect-a-model-provider/edit-provider.png)
4. Saving without a required field reports it in place, so nothing is stored until the form is valid.
   ![Saving without a required field reports it in place, so nothing is stored until the form is valid.](assets/10-connect-a-model-provider/provider-validation.png)
<!-- /docs:capture -->

## Manage connections

Each provider tab groups its connections and shows how many exist. A card reports
the model, the provider type, the runtime model name, which credentials are
configured, and a readiness state:

- **Ready** means the required settings and credentials are present, and the
  last connection test did not fail.
- **Pending** means a required field or credential is missing.
- **Needs attention** means the model or provider settings are invalid, or the
  connection test failed; open **Edit** and check the credentials or endpoint.
- **Unknown** means the connection has not been checked yet.

**Test connection** checks credentials and reachability for a saved connection
and reports the result in a message.
**Edit** changes the model, name, endpoint, or credentials. Leaving a credential
field blank while editing keeps the stored value. **Delete** removes the
connection without deleting the model catalog.

Credentials are stored by the local server and are never returned to the browser;
the card only reports which fields are set.
