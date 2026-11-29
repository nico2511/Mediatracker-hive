export type LibraryBatch = {
  id: number;
  kind: string;
  kind_label: string;
  title: string;
  detail: string;
  trash_count: number;
  move_count: number;
  created_at: string;
  undone_at: string | null;
  can_undo: boolean;
};

export type LibraryAutomation = {
  id: string;
  label: string;
  description: string;
  active: boolean;
  badge: string;
  last_at: string | null;
  next_at: string | null;
  last_label: string | null;
  next_label: string | null;
  info_line: string | null;
  settings_href: string;
  settings_label: string;
};