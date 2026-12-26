/**
 * Navigates to a URL using browser navigation.
 * This works universally for both React routes and external URLs (like Astro pages).
 *
 * @param url - The URL to navigate to
 */
export const navigateToUrl = (url: string): void => {
   // Use window.location.replace to avoid React Router interference
   // and ensure proper navigation to absolute URLs
   window.location.replace(url);
};
