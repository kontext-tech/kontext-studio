import { create } from "zustand";
import { persist } from "zustand/middleware";

interface LayoutState {
   sideMenuCollapsed: boolean;
   setSideMenuCollapsed: (collapsed: boolean) => void;
   toggleSideMenu: () => void;
}

export const useLayoutStore = create<LayoutState>()(
   persist(
      (set, get) => ({
         sideMenuCollapsed: false,
         setSideMenuCollapsed: (collapsed: boolean) => {
            set({ sideMenuCollapsed: collapsed });
         },
         toggleSideMenu: () => {
            set({ sideMenuCollapsed: !get().sideMenuCollapsed });
         }
      }),
      {
         name: "kontext-layout-storage"
      }
   )
);
