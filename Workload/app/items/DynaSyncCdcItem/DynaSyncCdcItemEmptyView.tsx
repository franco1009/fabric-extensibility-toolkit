import React from "react";
import { useTranslation } from "react-i18next";

import { WorkloadClientAPI } from "@ms-fabric/workload-client";
import { ItemWithDefinition } from "../../controller/ItemCRUDController";
import { DynaSyncCdcItemDefinition } from "./DynaSyncCdcItemDefinition";
import { ItemEditorEmptyView, EmptyStateTask } from "../../components/ItemEditor";
import "./DynaSyncCdcItem.scss";

interface DynaSyncCdcItemEmptyViewProps {
  workloadClient: WorkloadClientAPI;
  item?: ItemWithDefinition<DynaSyncCdcItemDefinition>;
  onNavigateToGettingStarted: () => void;
}

/**
 * Empty state component - the first screen users see
 * This is a static page that can be easily removed or replaced by developers
 * 
 * To skip this page, modify DynaSyncWorkloadHost.tsx
 * to always set currentView to 'getting-started'
 * 
 * This component uses the ItemEditorEmptyView control for consistency
 * across all item types.
 */
export function DynaSyncCdcItemEmptyView({
  workloadClient,
  item,
  onNavigateToGettingStarted
}: DynaSyncCdcItemEmptyViewProps) {
  const { t } = useTranslation();

  // Define onboarding tasks
  const tasks: EmptyStateTask[] = [
    {
      id: 'getting-started',
      label: t('DynaSyncCdcItemEmptyView_StartButton', 'Getting Started'),
      icon: undefined,
      description: t('DynaSyncCdcItemEmptyView_StartButton_Description', 'Learn how to set up your DynaSyncCdc item.'),
      onClick: onNavigateToGettingStarted,
    }
  ];

  return (
    <ItemEditorEmptyView
      title={t('DynaSyncCdcItemEmptyView_Title', 'Welcome to DynaSyncCdc!')}
      description={t('DynaSyncCdcItemEmptyView_Description', 'This is the first screen people will see after an item is created. Include some basic information to help them continue.')}
      imageSrc="/assets/items/DynaSyncCdcItem/EditorEmpty.svg"
      imageAlt="Empty state illustration"
      tasks={tasks}
    />
  );
}
