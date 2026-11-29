import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useLibraryVerifyAll } from "../../composables/useLibraryVerifyAll";
import { useServiceStatus } from "../../composables/useServiceStatus";
import { api, userFacingApiError } from "../../api";
import { candidateFacts, mediaKind, tmdbPage, tmdbSearch } from "../../labels";
import type { QuickTarget } from "../../quick";
import { fileSizeLine, formatBytes, jobLine } from "../../diskFormat";
import { cleanDisplayTitle } from "../../titles";
import { fixedRetentionSnapshot } from "../../fixedRetention";

import {
  LIBRARY_TABS,
  SECTION_STORAGE_KEY,
  type LibraryTab,
  type AlignReport,
  type CalmMediaMeta,
  type Candidate,
  type EmptyFolder,
  type IncompleteReport,
  type ManualPanel,
  type RegroupGroup,
  type RegroupReport,
  type ReviewFile,
  type ReviewFolder,
  type ReviewReport,
  type ReviewSeries,
  type Suggestion,
} from "./types";
import { automationActiveLabel } from "./libraryAutomationFormat";
import { formatBatchWhen } from "./libraryBatchFormat";
import type { LibraryAutomation, LibraryBatch } from "./libraryTypes";
import {
  bindActionLabel,
  fileApplyLabel,
  fileMoves,
  isFilmGroup,
  kindLabel,
  matchLabel,
  mismatchSeriesLabel,
  openMoves,
  parentDir,
  pushLabel,
  regroupSummary,
  regroupTally,
  seriesFilesButtonLabel,
  trashMoves,
  trashPreview,
  incompleteFolderLine,
  incompleteKeptHint,
  incompleteSummary,
  formatIncompleteKeepUntil,
} from "./helpers";
import {
  buildARangerRows,
  filterARangerRows,
  aRangerSummary,
  previewMovesForRow,
  previewToConfirmMoves,
  type ARangerFilter,
  type ARangerRow,
} from "./aRangerModel";
import { CONFIRM_TRASH_FOOTER, regroupConfirmSummary, regroupPrimaryLabel } from "./confirmCopy";
import { contentGroupMatchesSearch } from "./contentEtatHelpers";
import {
  JELLYFIN_ALIGN_STEP1_FOOTER,
  JELLYFIN_RENAME_CONFIRM_FOOTER,
  jellyfinBlockPendingCount,
  jellyfinFicheConfirmMoves,
  jellyfinFicheCount,
} from "./jellyfinBlockHelpers";
import type { LibraryConfirmMove, LibraryConfirmState } from "./types";

const A_TRAITER_BLOCK_IDS = ["a-ranger", "unrecognized", "suspect", "align", "recent-moves"] as const;

export function useLibraryPage() {
  const review = ref<ReviewReport | null>(null);
  const regroup = ref<RegroupReport | null>(null);
  const route = useRoute();
  const router = useRouter();
  const { jellyfinConfigured, serviceStatusLoaded } = useServiceStatus();

  const incompleteOrphanKeepDays = computed(() => fixedRetentionSnapshot()?.incomplete_orphan_keep_days ?? null);
  const jellyfinAlignVisible = computed(() => serviceStatusLoaded.value && jellyfinConfigured.value);


  const activeTab = ref<LibraryTab>("a-traiter");
  const incomplete = ref<IncompleteReport | null>(null);
  const incompleteStatus = ref("");
  const incompleteStep = ref<"list" | "preview" | "done">("list");
  const incompleteSelection = ref<string[]>([]);
  const incompleteUndoIds = ref<number[]>([]);
  const incompleteBusy = ref(false);
  const align = ref<AlignReport | null>(null);
  const alignStep = ref(0);
  const suggestions = ref<Record<string, Suggestion[]>>({});
  const renameId = ref<number | null>(null);
  const lastReadAt = ref<Date | null>(null);
  const lastReadLabel = computed(() => {
    if (!lastReadAt.value) {
      return "";
    }
    return `Lu à ${lastReadAt.value.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })}`;
  });
  const error = ref("");
  const message = ref("");
  const busy = ref(false);

  const manual = ref<ManualPanel | null>(null);
  const quick = ref<QuickTarget | null>(null);
  const quickFollow = ref(false);
  const reviewGroups = computed(() => review.value?.series ?? []);
  const problemFilms = computed(() => reviewGroups.value.filter((row) => row.problem && isFilmGroup(row)));
  const problemSeries = computed(() => reviewGroups.value.filter((row) => row.problem && !isFilmGroup(row)));
  const calmFilms = computed(() => reviewGroups.value.filter((row) => !row.problem && isFilmGroup(row)));
  const calmSeries = computed(() => reviewGroups.value.filter((row) => !row.problem && !isFilmGroup(row)));

  const problemSections = computed(() =>
    [
      { id: "problems-series", label: "Séries à ranger", groups: problemSeries.value },
      { id: "problems-films", label: "Films à ranger", groups: problemFilms.value },
    ].filter((block) => block.groups.length),
  );

  const contentSections = computed(() => [
    { id: "content-films", label: "Films OK", emptyFilter: "Aucun film dans ce filtre.", groups: calmFilms.value },
    { id: "content-series", label: "Séries OK", emptyFilter: "Aucune série dans ce filtre.", groups: calmSeries.value },
  ]);

  const sectionOpen = ref<Record<string, boolean>>({});
  const openLibraryBlock = ref<string | null>(null);
  const aRangerFilter = ref<ARangerFilter>("all");
  const expandedARangerKey = ref<string | null>(null);
  const rowARangerResult = ref<Record<string, { line: string; renameId: number | null }>>({});
  const recentBatches = ref<LibraryBatch[]>([]);
  const automations = ref<LibraryAutomation[]>([]);
  const automationsMeta = ref<{ active_count: number; total_count: number; last_scan_at: string | null } | null>(
    null,
  );
  const scanLibraryBusy = ref(false);
  const contentPage = ref(1);
  const contentPageSize = 8;

  const libraryConfirm = ref<LibraryConfirmState | null>(null);
  let confirmTitleSerial = 0;


  const calmMediaById = ref<Record<number, CalmMediaMeta>>({});
  const contentQuery = ref("");
  const contentSort = ref<"alpha" | "added">("alpha");
  const contentFilter = ref<"all" | "verified" | "missing" | "unidentified">("all");

  function sectionExpanded(id: string, fallback = false): boolean {
    const stored = sectionOpen.value[id];
    return stored === undefined ? fallback : stored;
  }

  function setSectionOpen(id: string, open: boolean) {
    sectionOpen.value = { ...sectionOpen.value, [id]: open };
    try {
      localStorage.setItem(SECTION_STORAGE_KEY, JSON.stringify(sectionOpen.value));
    } catch {
      /* private mode */
    }
  }

  function toggleSection(id: string, fallback = false) {
    setSectionOpen(id, !sectionExpanded(id, fallback));
  }

  function toggleLibraryBlock(id: string) {
    const wasOpen = sectionExpanded(id, false);
    for (const key of A_TRAITER_BLOCK_IDS) {
      setSectionOpen(key, false);
    }
    if (!wasOpen) {
      setSectionOpen(id, true);
      openLibraryBlock.value = id;
    } else {
      openLibraryBlock.value = null;
    }
  }

  function setARangerFilter(filter: ARangerFilter) {
    aRangerFilter.value = filter;
  }

  function toggleARangerRow(key: string) {
    expandedARangerKey.value = expandedARangerKey.value === key ? null : key;
  }

  function loadSectionPrefs() {
    try {
      const stored = localStorage.getItem(SECTION_STORAGE_KEY);
      if (stored) {
        sectionOpen.value = JSON.parse(stored) as Record<string, boolean>;
      }
    } catch {
      sectionOpen.value = {};
    }
  }

  const alignPendingCount = computed(() => jellyfinBlockPendingCount(align.value));

  const regroupCount = computed(() => {
    if (!regroup.value) {
      return 0;
    }
    return (
      regroup.value.groups.length +
      (regroup.value.loose?.length ?? 0) +
      regroup.value.unmatched.length +
      regroup.value.ambiguous.length
    );
  });

  const cleanupCount = computed(() => review.value?.empty.length ?? 0);
  const suspectFiles = computed(() => review.value?.suspect_files ?? []);
  const problemsCount = computed(() => problemFilms.value.length + problemSeries.value.length);

  const problemGroupsForRanger = computed(() =>
    [...problemSeries.value, ...problemFilms.value].filter((row) => row.problem !== "unmatched"),
  );

  const aRangerRows = computed(() =>
    buildARangerRows(
      problemGroupsForRanger.value,
      regroup.value?.groups ?? [],
      regroup.value?.loose ?? [],
    ),
  );

  const filteredARangerRows = computed(() => filterARangerRows(aRangerRows.value, aRangerFilter.value));

  const unrecognizedCount = computed(() => {
    const fromReview = reviewGroups.value.filter((row) => row.problem === "unmatched").length;
    const loose = regroup.value?.unmatched.length ?? 0;
    return fromReview + loose;
  });

  const unrecognizedSummary = computed(() => {
    const n = unrecognizedCount.value;
    if (!n) {
      return "Aucun dossier non reconnu";
    }
    return `${n} dossier${n > 1 ? "s" : ""} sans fiche · à relier à TMDB`;
  });

  const suspectSummary = computed(() => {
    const n = suspectFiles.value.length;
    if (!n) {
      return "Aucun fichier suspect";
    }
    return `${n} fichier${n > 1 ? "s" : ""} dont le conteneur semble illisible`;
  });

  const jellyfinBlockSummary = computed(() => {
    if (!align.value) {
      return "Jellyfin non lu";
    }
    const n = alignPendingCount.value;
    const auto = align.value.auto_rename ? "activé" : "désactivé";
    return `${n} changement${n > 1 ? "s" : ""} proposé${n > 1 ? "s" : ""} · renommage automatique ${auto}`;
  });

  const recentMovesCount = computed(() => recentBatches.value.filter((row) => !row.undone_at).length);

  const recentMovesSummary = computed(() => {
    const active = recentBatches.value.filter((row) => !row.undone_at);
    if (!active.length) {
      return "Aucun déplacement récent";
    }
    const last = active[0];
    const undoable = last.can_undo ? " · annulable" : "";
    return `dernier lot : ${formatBatchWhen(last.created_at)}${undoable}`;
  });

  const etatAutomationsSummary = computed(() => {
    const meta = automationsMeta.value;
    if (!meta) {
      return "";
    }
    const scan = meta.last_scan_at
      ? `Lecture à ${formatBatchWhen(meta.last_scan_at)}`
      : "Lecture en attente";
    const total = meta.total_count + 1;
    return `${scan} · ${total} automatismes (${automationActiveLabel(meta.active_count)})`;
  });

  const aTraiterTabBadge = computed(() => {
    let total = aRangerRows.value.length + unrecognizedCount.value + suspectFiles.value.length;
    if (jellyfinAlignVisible.value && alignPendingCount.value) {
      total += 1;
    }
    return total;
  });

  const aTraiterCount = aTraiterTabBadge;

  const aRangerSummaryText = computed(() => aRangerSummary(aRangerRows.value));

  const aRangerRegroupableCount = computed(
    () => aRangerRows.value.filter((row) => row.source === "regroup" && row.regroupGroup).length,
  );

  const nettoyageCount = computed(() => (incomplete.value?.files.length ?? 0) + cleanupCount.value);

  const etatContenuCount = computed(() => calmFilms.value.length + calmSeries.value.length);

  function tabCount(tab: LibraryTab): number {
    if (tab === "a-traiter") {
      return aTraiterCount.value;
    }
    if (tab === "nettoyage") {
      return nettoyageCount.value;
    }
    return etatContenuCount.value;
  }

  function readLibraryTabFromRoute(): void {
    let raw = typeof route.query.onglet === "string" ? route.query.onglet : "";
    if (raw === "contenu") {
      raw = "etat";
    }
    activeTab.value = LIBRARY_TABS.some((row) => row.id === raw) ? (raw as LibraryTab) : "a-traiter";
    if (route.query.incomplets === "corbeille") {
      activeTab.value = "nettoyage";
    }
  }

  function syncLibraryTabQuery(): void {
    const query = { ...route.query } as Record<string, string | string[] | undefined>;
    if (activeTab.value === "a-traiter") {
      delete query.onglet;
    } else {
      query.onglet = activeTab.value;
    }
    void router.replace({ query });
  }

  function setLibraryTab(tab: LibraryTab): void {
    if (activeTab.value === tab) {
      return;
    }
    activeTab.value = tab;
    syncLibraryTabQuery();
  }

  function contentMatchesFilter(group: ReviewSeries, key: typeof contentFilter.value): boolean {
    const media = group.media_id != null ? calmMediaById.value[group.media_id] : null;
    if (key === "unidentified") {
      return group.tmdb_id == null || group.media_id == null;
    }
    if (key === "missing") {
      return Boolean(media?.file_absent);
    }
    if (key === "verified") {
      return group.media_id != null && group.tmdb_id != null && !media?.file_absent;
    }
    return true;
  }

  function visibleContentGroups(source: ReviewSeries[]): ReviewSeries[] {
    const needle = contentQuery.value.trim();
    const rows = source.filter((group) => {
      if (!contentGroupMatchesSearch(group, needle)) {
        return false;
      }
      return contentMatchesFilter(group, contentFilter.value);
    });
    return [...rows].sort((left, right) => {
      if (contentSort.value === "added") {
        const leftAt = left.media_id != null ? calmMediaById.value[left.media_id]?.created_at || "" : "";
        const rightAt = right.media_id != null ? calmMediaById.value[right.media_id]?.created_at || "" : "";
        return rightAt.localeCompare(leftAt);
      }
      const leftTitle = cleanDisplayTitle(left.title) || left.title;
      const rightTitle = cleanDisplayTitle(right.title) || right.title;
      return leftTitle.localeCompare(rightTitle, "fr");
    });
  }

  function countContentForFilter(key: typeof contentFilter.value, groups: ReviewSeries[]): number {
    if (key === "all") {
      return groups.length;
    }
    return groups.filter((group) => contentMatchesFilter(group, key)).length;
  }






  const jellyfinOpenRenames = computed(() => align.value?.renames.filter((row) => !row.blocked).length ?? 0);

  async function loadCalmMedia() {
    const ids = new Set(
      [...calmFilms.value, ...calmSeries.value]
        .map((group) => group.media_id)
        .filter((id): id is number => id != null),
    );
    if (!ids.size) {
      calmMediaById.value = {};
      return;
    }
    try {
      const body = await api<{
        items: {
          id: number;
          on_hold: boolean;
          availability?: string;
          disk_label?: string | null;
          follow_origin?: string;
          created_at?: string;
          followed?: boolean;
          watched?: boolean;
          on_disk?: boolean;
          file_absent?: boolean;
          tmdb_id?: number | null;
        }[];
      }>("/api/v1/media");
      const map: Record<number, CalmMediaMeta> = {};
      for (const item of body.items) {
        if (ids.has(item.id)) {
          map[item.id] = {
            on_hold: item.on_hold,
            followed: item.followed,
            watched: item.watched,
            on_disk: item.on_disk,
            availability: item.availability,
            disk_label: item.disk_label,
            follow_origin: item.follow_origin,
            created_at: item.created_at,
            file_absent: item.file_absent,
            tmdb_id: item.tmdb_id,
          };
        }
      }
      calmMediaById.value = map;
    } catch {
      calmMediaById.value = {};
    }
  }

  const {
    running: verifyAllRunning,
    starting: verifyAllStarting,
    lastSummary: verifyAllSummary,
    progressLine: verifyAllProgressLine,
    progressPercent: verifyAllProgressPercent,
    resultHeadline: verifyAllResultHeadline,
    resultActionsLine: verifyAllResultActionsLine,
    buttonLabel: verifyAllButtonLabel,
    buttonDisabled: verifyAllButtonDisabled,
    fetchError: verifyAllFetchError,
    start: startVerifyAll,
  } = useLibraryVerifyAll(() => {
    void analyze();
  });

  const libraryHeadStats = computed(() => {
    const films = calmFilms.value.length;
    const series = calmSeries.value.length;
    return `${films} film${films > 1 ? "s" : ""} · ${series} série${series > 1 ? "s" : ""} · ${aTraiterTabBadge.value} à traiter`;
  });

  const etatSummaryCards = computed(() => ({
    films: calmFilms.value.length,
    series: calmSeries.value.length,
    pending: aTraiterTabBadge.value,
  }));

  const pagedContentSections = computed(() => {
    const all = [...calmFilms.value, ...calmSeries.value];
    const filtered = visibleContentGroups(all);
    const start = (contentPage.value - 1) * contentPageSize;
    return filtered.slice(start, start + contentPageSize);
  });

  const contentPageCount = computed(() => {
    const all = [...calmFilms.value, ...calmSeries.value];
    const total = visibleContentGroups(all).length;
    return Math.max(1, Math.ceil(total / contentPageSize));
  });

  const contentFilteredTotal = computed(() =>
    visibleContentGroups([...calmFilms.value, ...calmSeries.value]).length,
  );

  const contentRangeStart = computed(() => {
    if (!contentFilteredTotal.value) {
      return 0;
    }
    return (contentPage.value - 1) * contentPageSize + 1;
  });

  const contentRangeEnd = computed(() =>
    Math.min(contentPage.value * contentPageSize, contentFilteredTotal.value),
  );

  watch([contentFilter, contentQuery, contentSort], () => {
    contentPage.value = 1;
  });

  function openLibraryConfirm(input: {
    title: string;
    summary: string;
    primaryLabel: string;
    footerNote?: string;
    moves: LibraryConfirmMove[];
    run: () => Promise<void>;
  }) {
    confirmTitleSerial += 1;
    libraryConfirm.value = {
      open: true,
      busy: false,
      title: input.title,
      summary: input.summary,
      primaryLabel: input.primaryLabel,
      footerNote: input.footerNote ?? CONFIRM_TRASH_FOOTER,
      moves: input.moves,
      dialogTitleId: `library-confirm-title-${confirmTitleSerial}`,
      run: input.run,
    };
  }

  function closeLibraryConfirm() {
    if (libraryConfirm.value?.busy) {
      return;
    }
    libraryConfirm.value = null;
  }

  async function confirmLibraryAction() {
    const state = libraryConfirm.value;
    if (!state) {
      return;
    }
    state.busy = true;
    try {
      await state.run();
      libraryConfirm.value = null;
    } finally {
      if (libraryConfirm.value) {
        libraryConfirm.value.busy = false;
      }
    }
  }

  async function loadLibraryBatches() {
    try {
      const body = await api<{ items: LibraryBatch[] }>("/api/v1/library/batches");
      recentBatches.value = body.items;
      const fresh = body.items.find((row) => !row.undone_at);
      renameId.value = fresh?.id ?? null;
    } catch {
      /* lecture seule */
    }
  }

  async function loadAutomations() {
    try {
      const body = await api<{
        items: LibraryAutomation[];
        active_count: number;
        total_count: number;
        last_scan_at: string | null;
      }>("/api/v1/library/automations");
      automations.value = body.items;
      automationsMeta.value = {
        active_count: body.active_count,
        total_count: body.total_count,
        last_scan_at: body.last_scan_at,
      };
    } catch {
      /* lecture seule */
    }
  }

  function openLibraryScanConfirm() {
    openLibraryConfirm({
      title: "Scanner le disque maintenant ?",
      summary: "Relit les dossiers films et séries. Aucun fichier ne sera supprimé.",
      primaryLabel: "Scanner",
      moves: [],
      run: async () => {
        scanLibraryBusy.value = true;
        error.value = "";
        try {
          await api("/api/v1/library/scan", { method: "POST", body: JSON.stringify({}) });
          message.value = "Scan du disque lancé.";
          await loadAutomations();
          await analyze();
        } catch (err) {
          error.value = userFacingApiError(err, "Scan impossible.");
        } finally {
          scanLibraryBusy.value = false;
        }
      },
    });
  }

  function setRowResult(row: ARangerRow, line: string, renameIdValue: number | null) {
    rowARangerResult.value = {
      ...rowARangerResult.value,
      [row.key]: { line, renameId: renameIdValue },
    };
    expandedARangerKey.value = null;
    if (renameIdValue != null) {
      renameId.value = renameIdValue;
    }
    void loadLibraryBatches();
  }

  async function applyRegroupCore(groups: RegroupGroup[], loose = false) {
    const ids = groups.map((group) => group.media_id).filter((id): id is number => id != null);
    const count = groups.reduce((sum, group) => sum + openMoves(group).length, 0);
    if ((!ids.length && !loose) || !count) {
      return null;
    }
    busy.value = true;
    error.value = "";
    try {
      const result = await api<RegroupReport>("/api/v1/library/regroup", {
        method: "POST",
        body: JSON.stringify({ validated: true, media_ids: ids, include_loose: loose }),
      });
      regroup.value = result;
      return result;
    } catch (err) {
      error.value = userFacingApiError(err, "Regroupement impossible.");
      return null;
    } finally {
      busy.value = false;
    }
  }

  async function applyARangerRow(row: ARangerRow) {
    const preview = previewMovesForRow(row);
    const moves = previewToConfirmMoves(preview);
    const tally = row.regroupGroup
      ? regroupTally([row.regroupGroup])
      : {
          moves: moves.filter((m) => !m.trash).length,
          trash: moves.filter((m) => m.trash).length,
          fiches: 1,
          blocked: 0,
          emptied: 0,
        };
    const trashOnly = tally.moves === 0 && tally.trash > 0;
    openLibraryConfirm({
      title: row.regroupGroup
        ? `Regrouper ${row.title}${row.year ? ` (${row.year})` : ""} ?`
        : trashOnly
          ? "Mettre à la corbeille ?"
          : `Ranger ${row.title}${row.year ? ` (${row.year})` : ""} ?`,
      summary: regroupConfirmSummary(tally.moves, tally.trash),
      primaryLabel: regroupPrimaryLabel(tally.moves, tally.trash),
      moves,
      run: async () => {
        if (row.regroupGroup) {
          const result = await applyRegroupCore([row.regroupGroup]);
          if (result?.applied) {
            setRowResult(row, `regroupée : ${tally.moves} fichiers renommés, ${tally.trash} à la corbeille.`, result.rename_id);
            await analyze();
          }
          return;
        }
        const group = row.reviewGroup;
        if (!group) {
          return;
        }
        if (group.merges.some((move) => !move.blocked)) {
          await applyMerge(group, true);
          setRowResult(row, "dossiers regroupés.", renameId.value);
          return;
        }
        const trash = group.files.filter((file) => file.action === "trash" && !file.blocked);
        if (trash.length) {
          await applyFiles(
            trash.map((file) => file.path),
            true,
            trash,
            true,
          );
        } else {
          const paths = fileMoves(group).map((file) => file.path);
          if (paths.length) {
            await applyFiles(paths, false, fileMoves(group), true);
          }
        }
        const renamed = fileMoves(group).length || 1;
        const toTrash = trash.length;
        setRowResult(
          row,
          `rangée : ${renamed} renommé${renamed > 1 ? "s" : ""}${toTrash ? `, ${toTrash} à la corbeille` : ""}.`,
          renameId.value,
        );
      },
    });
  }

  async function applyRegroupBulk() {
    const groups = aRangerRows.value
      .map((row) => row.regroupGroup)
      .filter((group): group is RegroupGroup => group != null);
    const tally = regroupTally(groups);
    const moves = groups.flatMap((group) => previewMovesForRow({ key: "", title: "", year: null, cause: "hors-norme", subtext: "", source: "regroup", regroupGroup: group }));
    openLibraryConfirm({
      title: "Tout regrouper ?",
      summary: regroupConfirmSummary(tally.moves, tally.trash),
      primaryLabel: regroupPrimaryLabel(tally.moves, tally.trash),
      moves: previewToConfirmMoves(moves),
      run: async () => {
        const result = await applyRegroupCore(groups, Boolean(regroup.value?.loose?.length));
        if (result?.applied) {
          message.value = "Regroupement appliqué.";
          await analyze();
        }
      },
    });
  }

  async function undoARangerRow(key: string) {
    const entry = rowARangerResult.value[key];
    if (!entry?.renameId) {
      return;
    }
    renameId.value = entry.renameId;
    await undoRename();
    const copy = { ...rowARangerResult.value };
    delete copy[key];
    rowARangerResult.value = copy;
    await loadLibraryBatches();
  }

  async function undoRecentBatch(id: number) {
    renameId.value = id;
    await undoRename();
    await loadLibraryBatches();
  }

  function openSeries(group: ReviewSeries, follow = false) {
    quickFollow.value = follow && !group.followed;
    quick.value = {
      title: cleanDisplayTitle(group.title) || group.title,
      year: group.year,
      posterUrl: group.poster_url,
      mediaType: group.media_type,
      followed: group.followed,
      tmdbId: group.tmdb_id,
      tmdbUrl: group.tmdb_id ? tmdbPage(group.tmdb_id, group.media_type) : null,
      mediaId: group.media_id,
    };
  }




  async function followFolder(folder: ReviewFolder, follow: boolean) {
    busy.value = true;
    error.value = "";
    try {
      const result = await api<{ message: string; followed: boolean }>("/api/v1/library/folders/follow", {
        method: "POST",
        body: JSON.stringify({ path: folder.path, follow }),
      });
      message.value = result.message;
      await analyze();
    } catch (err) {
      error.value = userFacingApiError(err, "Suivi impossible.");
    } finally {
      busy.value = false;
    }
  }

  const incompleteSelected = computed(() => {
    const chosen = new Set(incompleteSelection.value);
    return (incomplete.value?.files ?? []).filter((file) => chosen.has(file.path));
  });

  const incompleteSelectedBytes = computed(() =>
    incompleteSelected.value.reduce((sum, file) => sum + (file.written_bytes || file.size), 0),
  );

  const incompleteCorbeilleRoute = computed(() => route.query.incomplets === "corbeille");

  const incompleteCorbeilleEmpty = computed(
    () =>
      incompleteCorbeilleRoute.value &&
      !incomplete.value?.files.length &&
      (incomplete.value?.kept_recent_count ?? 0) > 0,
  );

  const incompletePanelVisible = computed(() => {
    if (!incomplete.value) {
      return false;
    }
    if (incomplete.value.files.length || incomplete.value.auto_message || incompleteStep.value === "done") {
      return true;
    }
    if (incompleteCorbeilleEmpty.value) {
      return true;
    }
    return false;
  });



  function syncIncompleteSelection() {
    incompleteSelection.value = (incomplete.value?.files ?? []).map((file) => file.path);
  }

  function openIncompleteFromRoute() {
    if (!incompleteCorbeilleRoute.value) {
      return;
    }
    activeTab.value = "nettoyage";
    setSectionOpen("incomplete", true);
    if (incomplete.value?.files.length) {
      incompleteStep.value = "list";
      syncIncompleteSelection();
    } else {
      incompleteStep.value = "list";
    }
  }

  async function loadIncomplete() {
    incompleteBusy.value = true;
    try {
      incomplete.value = await api<IncompleteReport>("/api/v1/library/incomplete");
      syncIncompleteSelection();
      if (incompleteStep.value === "done" && !incomplete.value.files.length) {
        incompleteStep.value = "done";
      } else if (!incomplete.value.files.length) {
        incompleteStep.value = "list";
      }
      openIncompleteFromRoute();
    } catch (err) {
      if (!error.value) {
        error.value = userFacingApiError(err, "Incomplets indisponibles.");
      }
    } finally {
      incompleteBusy.value = false;
    }
  }

  async function analyze() {
    error.value = "";
    busy.value = true;
    try {
      review.value = await api<ReviewReport>("/api/v1/library/review");
      regroup.value = await api<RegroupReport>("/api/v1/library/regroup");
      align.value = await api<AlignReport>("/api/v1/library/jellyfin");
      alignStep.value = jellyfinFicheCount(align.value) === 0 ? 1 : 0;
    } catch (err) {
      error.value = userFacingApiError(err, "Analyse impossible.");
    }
    await loadIncomplete();
    if (activeTab.value === "etat") {
      await loadCalmMedia();
    }
    lastReadAt.value = new Date();
    busy.value = false;
    await loadLibraryBatches();
  }

  async function refreshJellyfin(full = false) {
    error.value = "";
    busy.value = true;
    try {
      align.value = await api<AlignReport>(`/api/v1/library/jellyfin/refresh?full=${full ? "true" : "false"}`, {
        method: "POST",
      });
      alignStep.value = jellyfinFicheCount(align.value) === 0 ? 1 : 0;
      message.value = align.value.scanning
        ? align.value.message
        : `Catalogue Jellyfin relu (${align.value.refreshed} élément(s)).`;
    } catch (err) {
      error.value = userFacingApiError(err, "Lecture Jellyfin impossible.");
    } finally {
      busy.value = false;
    }
  }

  async function applyAlignment() {
    if (!align.value || align.value.scanning) {
      return;
    }
    const fiches = jellyfinFicheCount(align.value);
    if (!fiches) {
      alignStep.value = Math.max(alignStep.value, 1);
      message.value = "Aucune fiche à mettre à jour. L'étape 2 est disponible.";
      return;
    }
    const run = async () => {
      error.value = "";
      busy.value = true;
      try {
        align.value = await api<AlignReport>("/api/v1/library/jellyfin/align", {
          method: "POST",
          body: JSON.stringify({ validated: true }),
        });
        alignStep.value = Math.max(alignStep.value, 1);
        message.value = align.value.message;
      } catch (err) {
        error.value = userFacingApiError(err, "Alignement impossible.");
      } finally {
        busy.value = false;
      }
    };
    openLibraryConfirm({
      title: "Mettre les fiches à jour d'après Jellyfin ?",
      summary:
        fiches === 1
          ? "1 fiche sera modifiée. Aucun fichier n'est déplacé."
          : `${fiches} fiches seront modifiées. Aucun fichier n'est déplacé.`,
      primaryLabel: "Mettre les fiches à jour",
      footerNote: JELLYFIN_ALIGN_STEP1_FOOTER,
      moves: jellyfinFicheConfirmMoves(align.value),
      run,
    });
  }

  async function applyJellyfinRename() {
    if (!align.value || align.value.scanning || alignStep.value < 1) {
      return;
    }
    const open = align.value.renames.filter((row) => !row.blocked);
    if (!open.length) {
      alignStep.value = Math.max(alignStep.value, 2);
      message.value = "Rien à renommer pour l'instant.";
      return;
    }
    const run = async () => {
      error.value = "";
      busy.value = true;
      try {
        align.value = await api<AlignReport>("/api/v1/library/jellyfin/rename", {
          method: "POST",
          body: JSON.stringify({ validated: true }),
        });
        alignStep.value = Math.max(alignStep.value, 2);
        if (align.value.rename_id != null) {
          renameId.value = align.value.rename_id;
          await loadLibraryBatches();
        }
        message.value = align.value.message;
      } catch (err) {
        error.value = userFacingApiError(err, "Renommage impossible.");
      } finally {
        busy.value = false;
      }
    };
    openLibraryConfirm({
      title:
        open.length === 1 ? "Renommer 1 fichier pour Jellyfin ?" : `Renommer ${open.length} fichiers pour Jellyfin ?`,
      summary: `Vers « Titre (Année) [tmdbid-N]/Season NN ». Rien n'est effacé.`,
      primaryLabel: open.length === 1 ? "Renommer 1 fichier" : `Renommer ${open.length} fichiers`,
      footerNote: JELLYFIN_RENAME_CONFIRM_FOOTER,
      moves: open.map((row) => ({ src: row.src, dest: row.dest })),
      run,
    });
  }



  function toggleIncomplete(path: string) {
    const set = new Set(incompleteSelection.value);
    if (set.has(path)) {
      set.delete(path);
    } else {
      set.add(path);
    }
    incompleteSelection.value = [...set];
  }

  function selectAllIncomplete() {
    syncIncompleteSelection();
  }

  function showIncompletePreview() {
    if (!incompleteSelected.value.length) {
      return;
    }
    incompleteStep.value = "preview";
  }

  function backToIncompleteList() {
    incompleteStep.value = "list";
  }

  async function applyIncomplete() {
    if (!incompleteSelected.value.length) {
      return;
    }
    busy.value = true;
    error.value = "";
    const bytes = incompleteSelectedBytes.value;
    try {
      const result = await api<IncompleteReport>("/api/v1/library/incomplete", {
        method: "POST",
        body: JSON.stringify({ validated: true, paths: incompleteSelected.value.map((file) => file.path) }),
      });
      incomplete.value = result;
      incompleteUndoIds.value = result.trash_ids ?? [];
      const note = incompleteSummary(result, bytes);
      incompleteStatus.value = note;
      message.value = note;
      incompleteStep.value = "done";
      syncIncompleteSelection();
      await analyze();
      if ((result.failed ?? 0) > 0) {
        const detail = result.errors?.length ? result.errors.join(" ") : note;
        error.value = detail;
        incompleteStatus.value = detail;
      }
    } catch (err) {
      error.value = userFacingApiError(err, "Nettoyage des incomplets impossible.");
    } finally {
      busy.value = false;
    }
  }

  async function undoIncompleteTrash() {
    if (!incompleteUndoIds.value.length) {
      return;
    }
    busy.value = true;
    error.value = "";
    try {
      for (const entryId of incompleteUndoIds.value) {
        await api(`/api/v1/trash/${entryId}/restore`, { method: "POST" });
      }
      incompleteUndoIds.value = [];
      incompleteStatus.value = "";
      incompleteStep.value = "list";
      message.value = "Fichiers remis en place.";
      await loadIncomplete();
    } catch (err) {
      error.value = userFacingApiError(err, "Annulation impossible.");
    } finally {
      busy.value = false;
    }
  }


  async function deleteEmpty(paths: string[]) {
    if (!paths.length) {
      return;
    }
    busy.value = true;
    error.value = "";
    try {
      const body = await api<{ paths: string[] }>("/api/v1/library/empty-folders", {
        method: "POST",
        body: JSON.stringify({ paths }),
      });
      message.value = `${body.paths.length} élément(s) mis à la corbeille.`;
      await analyze();
    } catch (err) {
      error.value = userFacingApiError(err, "Nettoyage impossible.");
    } finally {
      busy.value = false;
    }
  }

  async function cleanEmpty() {
    const paths = review.value?.empty.map((folder) => folder.path) ?? [];
    if (!paths.length) {
      return;
    }
    if (
      !window.confirm(
        `Mettre ${paths.length} élément(s) à la corbeille ?\nLes vidéos restent. Rien n'est effacé.`,
      )
    ) {
      return;
    }
    await deleteEmpty(paths);
  }

  async function removeOne(folder: EmptyFolder) {
    const detail = folder.summary ? `\n${folder.summary}` : "";
    if (!window.confirm(`Mettre ce dossier vide à la corbeille ?\n${folder.path}${detail}`)) {
      return;
    }
    await deleteEmpty([folder.path]);
  }

  function openManual(folder: ReviewFolder, query: string) {
    manual.value = {
      path: folder.path,
      query: query || folder.title || folder.name,
      type: folder.media_type === "film" ? "film" : "series",
      tmdbId: "",
      preview: null,
      results: [],
      searching: false,
    };
  }

  async function identify(folder: ReviewFolder, redo = false) {
    error.value = "";
    busy.value = true;
    try {
      const result = await api<{
        tmdb_id: number | null;
        confidence: string;
        source: string;
        title: string;
        suggestions: Suggestion[];
      }>("/api/v1/library/folders/identify", {
        method: "POST",
        body: JSON.stringify({ path: folder.path }),
      });
      suggestions.value = { ...suggestions.value, [folder.path]: result.suggestions };
      openManual(folder, result.title || folder.title);
      if (!redo && result.tmdb_id != null && result.confidence !== "ambiguous" && result.confidence !== "none") {
        manual.value = manual.value ? { ...manual.value, tmdbId: String(result.tmdb_id) } : manual.value;
        message.value = "Correspondance proposée. Le dossier n'est pas modifié tant que vous n'appliquez pas.";
      }
    } catch (err) {
      error.value = userFacingApiError(err, "Identification impossible.");
      openManual(folder, folder.title);
    } finally {
      busy.value = false;
    }
  }

  async function applyFolder(folder: ReviewFolder, tmdbId: number, type: string) {
    error.value = "";
    busy.value = true;
    try {
      const result = await api<{ path: string; title: string; attached: number; rename_id?: number | null }>(
        "/api/v1/library/folders/bind",
        {
          method: "POST",
          body: JSON.stringify({ path: folder.path, tmdb_id: tmdbId, type }),
        },
      );
      if (result.rename_id != null) {
        renameId.value = result.rename_id;
      }
      message.value = `${result.title} : ${result.attached} fichier(s) rattaché(s).`;
      manual.value = null;
      await analyze();
    } catch (err) {
      error.value = userFacingApiError(err, "Association impossible.");
    } finally {
      busy.value = false;
    }
  }

  async function searchManual() {
    if (!manual.value || manual.value.query.trim().length < 2) {
      return;
    }
    manual.value.searching = true;
    error.value = "";
    try {
      const params = new URLSearchParams({
        q: manual.value.query.trim(),
        type: manual.value.type,
        detail: "true",
      });
      const body = await api<{ items: Candidate[] }>(`/api/v1/metadata/tmdb/search?${params.toString()}`);
      manual.value.results = body.items;
    } catch (err) {
      error.value = userFacingApiError(err, "Recherche TMDB impossible.");
    } finally {
      manual.value.searching = false;
    }
  }

  async function previewManual() {
    if (!manual.value) {
      return;
    }
    const id = Number(manual.value.tmdbId);
    if (!Number.isInteger(id) || id < 1) {
      error.value = "Indiquez un identifiant TMDB.";
      return;
    }
    error.value = "";
    try {
      manual.value.preview = await api<Candidate>(`/api/v1/metadata/tmdb/${manual.value.type}/${id}`);
    } catch (err) {
      manual.value.preview = null;
      error.value = userFacingApiError(err, "Aperçu TMDB impossible.");
    }
  }





  async function applyRegroup(groups: RegroupGroup[], loose = false) {
    const tally = regroupTally(groups);
    const moves = groups.flatMap((group) => previewMovesForRow({ key: "", title: "", year: null, cause: "hors-norme", subtext: "", source: "regroup", regroupGroup: group }));
    const looseNote = loose ? " Les copies non normées sans fiche partent aussi à la corbeille." : "";
    openLibraryConfirm({
      title: "Regrouper cette fiche ?",
      summary: `${regroupConfirmSummary(tally.moves, tally.trash)}${looseNote}`,
      primaryLabel: regroupPrimaryLabel(tally.moves, tally.trash),
      moves: previewToConfirmMoves(moves),
      run: async () => {
        const result = await applyRegroupCore(groups, loose);
        if (result?.rename_id != null) {
          renameId.value = result.rename_id;
        }
        message.value = result?.applied
          ? "Regroupement appliqué. Annuler restaure les déplacements. Les fichiers à la corbeille y restent."
          : "Rien n'a été déplacé.";
        await analyze();
      },
    });
  }


  async function applyFiles(paths: string[], trash = false, files: ReviewFile[] = [], skipConfirm = false) {
    if (!paths.length) {
      return;
    }
    const run = async () => {
      busy.value = true;
      error.value = "";
      try {
        const result = await api<{ id: number | null; applied: boolean; moves: number }>("/api/v1/library/review/files", {
          method: "POST",
          body: JSON.stringify({ paths, validated: true }),
        });
        renameId.value = result.id;
        message.value = result.applied
          ? trash
            ? result.moves === 1
              ? "1 fichier mis à la corbeille. Il n'est pas effacé."
              : `${result.moves} fichiers mis à la corbeille. Ils ne sont pas effacés.`
            : result.moves === 1
              ? "1 fichier déplacé. Annuler restaure l'ancien chemin."
              : `${result.moves} fichiers déplacés. Annuler restaure l'ancien chemin.`
          : "Rien n'a été déplacé.";
        await analyze();
      } catch (err) {
        error.value = userFacingApiError(err, "Déplacement impossible.");
      } finally {
        busy.value = false;
      }
    };
    if (skipConfirm) {
      await run();
      return;
    }
    const moves: LibraryConfirmMove[] = files.map((file) => ({
      src: file.name,
      dest: file.target_name || (trash ? "Corbeille" : file.target_path),
      trash,
      size: file.size,
      otherSize: file.other_size,
    }));
    openLibraryConfirm({
      title: trash ? "Mettre à la corbeille ?" : paths.length === 1 ? "Déplacer 1 fichier ?" : `Déplacer ${paths.length} fichiers ?`,
      summary: trash ? trashPreview(files) : "Liste avant → après. Rien n'est effacé.",
      primaryLabel: trash ? "Mettre à la corbeille" : "Confirmer le déplacement",
      moves,
      run,
    });
  }

  async function applyMerge(group: ReviewSeries, skipConfirm = false) {
    const count = group.merges.filter((move) => !move.blocked).length;
    if (!count) {
      return;
    }
    const run = async () => {
      busy.value = true;
      error.value = "";
      try {
        const result = await api<{ id: number | null; applied: boolean; moves: number }>("/api/v1/library/review/merge", {
          method: "POST",
          body: JSON.stringify({ key: group.key, validated: true }),
        });
        renameId.value = result.id;
        message.value = result.applied ? "Fichiers regroupés dans le dossier de référence." : "Rien n'a été déplacé.";
        await analyze();
      } catch (err) {
        error.value = userFacingApiError(err, "Regroupement impossible.");
      } finally {
        busy.value = false;
      }
    };
    if (skipConfirm) {
      await run();
      return;
    }
    openLibraryConfirm({
      title: "Regrouper les dossiers ?",
      summary:
        count === 1
          ? "1 fichier ira dans le dossier conservé. Rien n'est effacé."
          : `${count} fichiers iront dans le dossier conservé. Rien n'est effacé.`,
      primaryLabel: "Regrouper les dossiers",
      moves: group.merges
        .filter((move) => !move.blocked)
        .map((move) => ({ src: move.name, dest: move.dest })),
      run,
    });
  }

  async function undoRename() {
    if (renameId.value == null) {
      return;
    }
    error.value = "";
    try {
      await api("/api/v1/library/folders/undo", {
        method: "POST",
        body: JSON.stringify({ id: renameId.value }),
      });
      await analyze();
      await loadLibraryBatches();
    } catch (err) {
      error.value = userFacingApiError(err, "Annulation impossible.");
    }
  }

  watch(
    () => route.query.incomplets,
    () => {
      openIncompleteFromRoute();
    },
  );

  watch(
    () => route.query.onglet,
    () => {
      readLibraryTabFromRoute();
    },
  );

  watch(activeTab, (tab) => {
    if (tab === "etat") {
      setSectionOpen("etat-content", true);
      setSectionOpen("etat-analysis", true);
      void loadCalmMedia();
      void loadAutomations();
    }
  });

  onMounted(async () => {
    loadSectionPrefs();
    readLibraryTabFromRoute();
    await Promise.all([loadLibraryBatches(), loadAutomations()]);
    await analyze();
    if (incomplete.value?.files.length && sectionOpen.value.incomplete === undefined) {
      setSectionOpen("incomplete", true);
    }
  });
  return {
    review,
    regroup,
    route,
    router,
    incompleteOrphanKeepDays,
    jellyfinAlignVisible,
    activeTab,
    incomplete,
    incompleteStatus,
    incompleteStep,
    incompleteSelection,
    incompleteUndoIds,
    incompleteBusy,
    align,
    alignStep,
    suggestions,
    renameId,
    lastReadAt,
    lastReadLabel,
    error,
    message,
    busy,
    manual,
    quick,
    quickFollow,
    reviewGroups,
    problemFilms,
    problemSeries,
    calmFilms,
    calmSeries,
    problemSections,
    contentSections,
    sectionOpen,
    calmMediaById,
    contentQuery,
    contentSort,
    contentFilter,
    sectionExpanded,
    setSectionOpen,
    toggleSection,
    loadSectionPrefs,
    alignPendingCount,
    regroupCount,
    cleanupCount,
    suspectFiles,
    problemsCount,
    aTraiterCount,
    nettoyageCount,
    etatContenuCount,
    tabCount,
    aTraiterTabBadge,
    aRangerRows,
    filteredARangerRows,
    aRangerSummaryText,
    aRangerFilter,
    expandedARangerKey,
    rowARangerResult,
    unrecognizedCount,
    unrecognizedSummary,
    suspectSummary,
    jellyfinBlockSummary,
    recentMovesCount,
    recentMovesSummary,
    openLibraryBlock,
    toggleLibraryBlock,
    setARangerFilter,
    toggleARangerRow,
    applyARangerRow,
    applyRegroupBulk,
    undoARangerRow,
    undoRecentBatch,
    aRangerRegroupableCount,
    libraryConfirm,
    closeLibraryConfirm,
    confirmLibraryAction,
    etatSummaryCards,
    contentPage,
    contentPageCount,
    pagedContentSections,
    contentPageSize,
    contentFilteredTotal,
    contentRangeStart,
    contentRangeEnd,
    recentBatches,
    automations,
    automationsMeta,
    etatAutomationsSummary,
    openLibraryScanConfirm,
    scanLibraryBusy,
    loadLibraryBatches,
    loadAutomations,
    readLibraryTabFromRoute,
    syncLibraryTabQuery,
    setLibraryTab,
    contentMatchesFilter,
    visibleContentGroups,
    countContentForFilter,
    jellyfinOpenRenames,
    loadCalmMedia,
    libraryHeadStats,
    openSeries,
    followFolder,
    incompleteSelected,
    incompleteSelectedBytes,
    incompleteCorbeilleRoute,
    incompleteCorbeilleEmpty,
    incompletePanelVisible,
    syncIncompleteSelection,
    openIncompleteFromRoute,
    loadIncomplete,
    analyze,
    refreshJellyfin,
    applyAlignment,
    applyJellyfinRename,
    toggleIncomplete,
    selectAllIncomplete,
    showIncompletePreview,
    backToIncompleteList,
    applyIncomplete,
    undoIncompleteTrash,
    deleteEmpty,
    cleanEmpty,
    removeOne,
    openManual,
    identify,
    applyFolder,
    searchManual,
    previewManual,
    applyRegroup,
    applyFiles,
    applyMerge,
    undoRename,
    verifyAllRunning,
    verifyAllStarting,
    verifyAllSummary,
    verifyAllProgressLine,
    verifyAllProgressPercent,
    verifyAllButtonDisabled,
    verifyAllButtonLabel,
    verifyAllFetchError,
    verifyAllResultHeadline,
    verifyAllResultActionsLine,
    startVerifyAll,
    LIBRARY_TABS,
  };
}
