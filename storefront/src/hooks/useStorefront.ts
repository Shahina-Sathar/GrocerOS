import { useQuery } from "@tanstack/react-query";

import { storefrontApi } from "../services/storefrontApi";

export function useStorefront() {
  return useQuery({
    queryKey: ["storefront"],
    queryFn: storefrontApi.getStore,
    staleTime: 5 * 60_000,
  });
}