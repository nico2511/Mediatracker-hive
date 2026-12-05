import { ref } from "vue";

import { api, userFacingApiError } from "../api";
import type { TmdbIdentifyCandidate } from "./types";

interface SearchHit {
  tmdb_id: number;
  media_type: string;
  title: string;
  year: number | null;
  overview: string | null;
  poster_url: string | null;
  season_count?: number | null;
  episode_count?: number | null;
  runtime?: number | null;
}

export function useTmdbMetadataSearch() {
  const busy = ref(false);
  const error = ref("");
  const results = ref<TmdbIdentifyCandidate[]>([]);

  async function search(query: string, mediaType: "film" | "series") {
    const text = query.trim();
    error.value = "";
    results.value = [];
    if (text.length < 2) {
      return;
    }
    busy.value = true;
    try {
      const params = new URLSearchParams({ q: text, type: mediaType });
      const body = await api<{ items: SearchHit[] }>(`/api/v1/metadata/tmdb/search?${params}`);
      results.value = body.items.map((hit) => ({
        tmdb_id: hit.tmdb_id,
        title: hit.title,
        year: hit.year,
        media_type: hit.media_type,
        poster_url: hit.poster_url,
        overview: hit.overview,
        season_count: hit.season_count ?? null,
        episode_count: hit.episode_count ?? null,
        runtime: hit.runtime ?? null,
      }));
    } catch (err) {
      error.value = userFacingApiError(err, "Recherche impossible.");
    } finally {
      busy.value = false;
    }
  }

  return { busy, error, results, search };
}