export type Unit = {
  id: number;
  name: string;
  symbol: string;
  allows_decimal: boolean;
};

export type UnitCreate = {
  name: string;
  symbol: string;
  allows_decimal: boolean;
};
