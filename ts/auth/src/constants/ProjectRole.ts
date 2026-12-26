/**
 * Enum representing project roles in the application
 * Maps to the backend ProjectRoleClaim constants
 */
export enum ProjectRole {
   /**
    * Admin role - has full administrative permissions for a project
    */
   ADMIN = "admin",

   /**
    * Owner role - has ownership permissions for a project
    */
   OWNER = "owner",

   /**
    * Reader role - has read-only permissions for a project
    */
   READER = "reader",

   /**
    * Contributor role - has permissions to contribute content to a project
    */
   CONTRIBUTOR = "contributor"
}
