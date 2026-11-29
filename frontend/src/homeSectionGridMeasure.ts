import type { InjectionKey } from "vue";

export type HomeSectionGridMeasureRegister = (el: HTMLElement | null) => void;

export const HOME_SECTION_GRID_MEASURE_KEY: InjectionKey<HomeSectionGridMeasureRegister> = Symbol(
  "homeSectionGridMeasure",
);