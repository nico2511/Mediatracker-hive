import type { InjectionKey } from "vue";

import type { useLibraryPage } from "./useLibraryPage";

export const LIBRARY_PAGE_KEY: InjectionKey<ReturnType<typeof useLibraryPage>> = Symbol("libraryPage");
