import type { ApiErrorResult } from "@kontext-tech/common";
import { translate } from "@kontext-tech/i18n";
import { useService } from "@kontext-tech/app-runtime/hooks";
import type { ProjectModel } from "@kontext-tech/schema";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ProjectService } from "../ProjectService";
import { projectQueryKeys } from "../projectQueryKeys";

export interface ProjectListingOptions {
   initialPageSize?: number;
   initialSearchText?: string;
   lazy?: boolean;
}

export interface ProjectListingState {
   projects: ProjectModel[];
   isLoading: boolean;
   error: string | null;
   pageIndex: number;
   pageSize: number;
   totalCount: number;
   totalPages: number;
   searchText: string;
   setPageIndex: (page: number) => void;
   setPageSize: (size: number) => void;
   setSearchText: (text: string) => void;
   resetFilters: () => void;
   loadProjects: () => void;
}

export function useProjectListing(
   options: ProjectListingOptions = {},
   errorHandler?: (error: ApiErrorResult) => Promise<void>
): ProjectListingState {
   const {
      initialPageSize = 10,
      initialSearchText = "",
      lazy = false
   } = options;

   const [pageIndex, setPageIndex] = useState<number>(1);
   const [pageSize, setPageSize] = useState<number>(initialPageSize);
   const [searchText, setSearchText] = useState<string>(initialSearchText);
   const [hasRequestedLoad, setHasRequestedLoad] = useState(!lazy);
   const hasRequestedLoadRef = useRef(hasRequestedLoad);

   const projectService = useService(ProjectService, errorHandler);

   const listingQueryKey = useMemo(
      () =>
         projectQueryKeys.listing({
            searchText,
            pageIndex,
            pageSize
         }),
      [pageIndex, pageSize, searchText]
   );

   const projectListingQuery = useQuery({
      queryKey: listingQueryKey,
      enabled: hasRequestedLoad,
      placeholderData: keepPreviousData,
      queryFn: async () => {
         const response = await projectService.getFilteredProjects(
            searchText || undefined,
            pageIndex,
            pageSize
         );

         if (!response.succeed || !response.data) {
            throw new Error(
               response.error?.title ||
                  translate("projects", "errors.loadProjects")
            );
         }

         return response.data;
      }
   });
   const refetchProjects = projectListingQuery.refetch;

   useEffect(() => {
      hasRequestedLoadRef.current = hasRequestedLoad;
   }, [hasRequestedLoad]);

   const resetFilters = useCallback(() => {
      setSearchText(initialSearchText);
      setPageIndex(1);
   }, [initialSearchText]);

   const loadProjects = useCallback(() => {
      if (!hasRequestedLoadRef.current) {
         setHasRequestedLoad(true);
         return;
      }

      void refetchProjects();
   }, [refetchProjects]);

   const projects = projectListingQuery.data?.items || [];
   const totalCount = projectListingQuery.data?.totalCount || 0;
   const totalPages = projectListingQuery.data?.totalPages || 1;
   const isLoading =
      projectListingQuery.isLoading || projectListingQuery.isFetching;
   const error =
      projectListingQuery.error instanceof Error
         ? projectListingQuery.error.message
         : null;

   return {
      projects,
      isLoading,
      error,
      pageIndex,
      pageSize,
      totalCount,
      totalPages,
      searchText,
      setPageIndex,
      setPageSize,
      setSearchText,
      resetFilters,
      loadProjects
   };
}
