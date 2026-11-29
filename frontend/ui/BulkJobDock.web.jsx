import React from 'react';
import { t } from './i18n';

export function BulkJobDock({ children, label = t('Bulk jobs') }) {
  return <div className="ui-dock" role="group" aria-live="polite" aria-label={label}>
    {children}
  </div>;
}
