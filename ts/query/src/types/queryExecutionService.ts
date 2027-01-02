import type { ApiResult } from "@kontext-tech/common";
import type { QueryExecRequest, QueryResponse } from "@kontext-tech/schema";

/**
 * Interface for query execution service operations.
 * Used by notebook components for executing SQL queries.
 */
export interface QueryExecutionServiceContract {
   /**
    * Execute a SQL query within a session
    */
   executeQuery(request: QueryExecRequest): Promise<ApiResult<QueryResponse>>;
}
