import React, { createContext, useContext, useMemo } from 'react';

import { t as translateMessage } from '../ui/i18n';
// Transport-neutral provider-page context. The web mount supplies navigation,
// form submission and URL intents; native screens can supply their own adapters.
export const ProviderContext = createContext(null);

export function useProvider() {
  return useContext(ProviderContext) || {};
}

export function ProviderProvider({
  model,
  labels,
  onOpenUrl,
  onSubmit,
  onNavigate,
  palette,
  buttonPalette,
  renderIcon,
  children,
}) {
  const value = useMemo(() => ({
    model,
    labels: labels || model?.labels || {},
    // Server labels win; anything they omit falls back to the message catalog.
    t: text => (labels || model?.labels || {})[text] ?? translateMessage(text),
    onOpenUrl,
    onSubmit,
    onNavigate,
    palette,
    buttonPalette,
    renderIcon,
  }), [model, labels, onOpenUrl, onSubmit, onNavigate, palette, buttonPalette, renderIcon]);
  return React.createElement(ProviderContext.Provider, { value }, children);
}
