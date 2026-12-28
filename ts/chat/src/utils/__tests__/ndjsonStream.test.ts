/// <reference types="jest" />

import { ReadableStream } from "stream/web";
import { TextDecoder, TextEncoder } from "util";
import { RunEvent, SimpleRunEventStreamSchema } from "@kontext-tech/schema";
import { consumeNdjsonStream } from "../ndjsonStream";

const encoder = new TextEncoder();
(
   globalThis as typeof globalThis & { TextDecoder: typeof TextDecoder }
).TextDecoder = TextDecoder;

function streamFromChunks(chunks: string[]): ReadableStream<Uint8Array> {
   return new ReadableStream<Uint8Array>({
      start(controller) {
         chunks.forEach((chunk) => controller.enqueue(encoder.encode(chunk)));
         controller.close();
      }
   });
}

describe("consumeNdjsonStream", () => {
   it("parses and validates NDJSON across chunk boundaries", async () => {
      const events: string[] = [];

      await consumeNdjsonStream({
         stream: streamFromChunks([
            '{"eventType":"content_delta","content":"hel',
            'lo"}\n{"eventType":"run_completed"}\n'
         ]),
         schema: SimpleRunEventStreamSchema,
         onValue: (event) => {
            events.push(event.eventType);
         }
      });

      expect(events).toEqual([RunEvent.content_delta, RunEvent.run_completed]);
   });

   it("throws on invalid event payloads", async () => {
      await expect(
         consumeNdjsonStream({
            stream: streamFromChunks(['{"eventType":"Nope"}\n']),
            schema: SimpleRunEventStreamSchema,
            onValue: () => undefined
         })
      ).rejects.toThrow(/Invalid NDJSON event/);
   });

   it("preserves tool-call and paused-run payloads", async () => {
      const events: unknown[] = [];

      await consumeNdjsonStream({
         stream: streamFromChunks([
            '{"eventType":"tool_call_started","eventData":{"tool":{"toolCallId":"tool-1","toolName":"delegate_task_to_member","toolArgs":{"agentName":"Notebook Agent"}}}}\n',
            '{"eventType":"run_paused","eventData":{"runId":"run-1","toolCalls":[{"toolCallId":"tool-2","toolName":"execute_python_code","toolArgs":{"code":"print(1)"}}]}}\n',
            '{"eventType":"tool_call_completed","eventData":{"tool":{"toolCallId":"tool-1","toolName":"delegate_task_to_member","result":"delegated"}}}\n'
         ]),
         schema: SimpleRunEventStreamSchema,
         onValue: (event) => {
            events.push(event);
         }
      });

      expect(events).toEqual([
         expect.objectContaining({
            eventType: RunEvent.tool_call_started,
            eventData: expect.objectContaining({
               tool: expect.objectContaining({
                  toolCallId: "tool-1",
                  toolName: "delegate_task_to_member"
               })
            })
         }),
         expect.objectContaining({
            eventType: RunEvent.run_paused,
            eventData: expect.objectContaining({
               runId: "run-1",
               toolCalls: [
                  expect.objectContaining({
                     toolCallId: "tool-2",
                     toolName: "execute_python_code"
                  })
               ]
            })
         }),
         expect.objectContaining({
            eventType: RunEvent.tool_call_completed,
            eventData: expect.objectContaining({
               tool: expect.objectContaining({
                  toolCallId: "tool-1",
                  toolName: "delegate_task_to_member"
               })
            })
         })
      ]);
   });
});
