export interface PlanetPosition {
  name: string;
  longitude: number;
  house: number;
  sign: string;
  retrograde: boolean;
}

export interface HouseData {
  house: number;
  cusp: number;
  sign: string;
}