// FavorCut 2.5 distribution: curated-v2-20261018
export interface Step<S extends string = string> {
  at: number;
  state: S;
  duration?: number;
}
