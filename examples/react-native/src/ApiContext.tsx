import { createContext, useContext } from 'react';
import type { Api } from './api';

// Screens get the API from context, so tests can pass a fake without mocking modules.
export const ApiContext = createContext<Api | null>(null);

export function useApi(): Api {
  const api = useContext(ApiContext);
  if (api === null) throw new Error('useApi must be used inside an ApiContext provider.');
  return api;
}
