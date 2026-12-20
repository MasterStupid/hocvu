import { useQuery } from '@tanstack/react-query';
import { api, type SampleQaQuery } from '@/lib/api';

export const healthKey = ['health'] as const;
export const catalogKey = ['catalog'] as const;
export const suggestionsKey = ['suggestions'] as const;
export const systemOverviewKey = ['system-overview'] as const;
export const evaluationKey = ['evaluation'] as const;
export const sampleQaLibraryKey = (params: SampleQaQuery) => ['sample-qa-library', params] as const;

export const useHealth = () =>
  useQuery({ queryKey: healthKey, queryFn: ({ signal }) => api.health(signal), refetchInterval: 60_000, retry: 1 });
export const useCatalog = () =>
  useQuery({ queryKey: catalogKey, queryFn: ({ signal }) => api.catalog(signal), retry: 1 });
export const useSuggestions = () =>
  useQuery({ queryKey: suggestionsKey, queryFn: ({ signal }) => api.suggestions(signal), staleTime: 10 * 60_000, retry: 1 });
export const useSystemOverview = () =>
  useQuery({ queryKey: systemOverviewKey, queryFn: ({ signal }) => api.systemOverview(signal), staleTime: 60_000, retry: 1 });
export const useEvaluation = (enabled = true) =>
  useQuery({ queryKey: evaluationKey, queryFn: ({ signal }) => api.evaluation(signal), staleTime: 5 * 60_000, retry: 1, enabled });
export const useSampleQaLibrary = (params: SampleQaQuery, enabled = true) =>
  useQuery({
    queryKey: sampleQaLibraryKey(params),
    queryFn: ({ signal }) => api.sampleQaLibrary(params, signal),
    staleTime: 60_000,
    retry: 1,
    enabled,
  });
