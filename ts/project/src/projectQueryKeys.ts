export const projectQueryKeys = {
   listing: (options: {
      searchText: string;
      pageIndex: number;
      pageSize: number;
   }) => ["projects", "listing", options] as const
};
