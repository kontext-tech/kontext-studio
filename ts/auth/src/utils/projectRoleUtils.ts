import { ProjectRole } from "../constants/ProjectRole";

/**
 * Common role groups used throughout the application
 */
export const CommonRoleGroups = {
   // All authenticated users
   ALL_USERS: [
      ProjectRole.READER,
      ProjectRole.CONTRIBUTOR,
      ProjectRole.ADMIN,
      ProjectRole.OWNER
   ],

   // Users who can edit content
   CONTENT_EDITORS: [
      ProjectRole.CONTRIBUTOR,
      ProjectRole.ADMIN,
      ProjectRole.OWNER
   ],

   // Users who can manage the project
   PROJECT_MANAGERS: [ProjectRole.ADMIN, ProjectRole.OWNER]
};
