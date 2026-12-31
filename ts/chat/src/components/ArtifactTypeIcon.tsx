import {
   FileChartLineOutlined,
   FileImageOutlined,
   FileTextOutlined,
   NotebookOutlined,
   TableOutlined
} from "@kontext-tech/icons";
import { ArtifactType } from "@kontext-tech/schema";
import React from "react";

export interface ArtifactTypeIconProps {
   type: ArtifactType;
}

export const getArtifactTypeLabelKey = (
   type: ArtifactType | string
): string => {
   switch (type) {
      case ArtifactType.DataTable:
         return "artifacts.dataTable";
      case ArtifactType.Notebook:
         return "artifacts.notebook";
      case ArtifactType.Chart:
         return "artifacts.chart";
      case ArtifactType.Image:
         return "artifacts.image";
      default:
         return "artifacts.artifact";
   }
};

const ArtifactTypeIcon: React.FC<ArtifactTypeIconProps> = ({ type }) => {
   switch (type) {
      case ArtifactType.DataTable:
         return <TableOutlined />;
      case ArtifactType.Notebook:
         return <NotebookOutlined />;
      case ArtifactType.Chart:
         return <FileChartLineOutlined />;
      case ArtifactType.Image:
         return <FileImageOutlined />;
      default:
         return <FileTextOutlined />;
   }
};

export default ArtifactTypeIcon;
