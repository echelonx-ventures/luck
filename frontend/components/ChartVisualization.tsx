"use client";

import { useMemo } from "react";
import type { PlanetPosition, HouseData } from "@/app/charts/[id]/page";

interface ChartVisualizationProps {
  planets: PlanetPosition[];
  houses: HouseData[];
  size?: number;
}

const ZODIAC_SIGNS = [
  { name: "Aries", symbol: "♈", element: "Fire", modality: "Cardinal" },
  { name: "Taurus", symbol: "♉", element: "Earth", modality: "Fixed" },
  { name: "Gemini", symbol: "♊", element: "Air", modality: "Mutable" },
  { name: "Cancer", symbol: "♋", element: "Water", modality: "Cardinal" },
  { name: "Leo", symbol: "♌", element: "Fire", modality: "Fixed" },
  { name: "Virgo", symbol: "♍", element: "Earth", modality: "Mutable" },
  { name: "Libra", symbol: "♎", element: "Air", modality: "Cardinal" },
  { name: "Scorpio", symbol: "♏", element: "Water", modality: "Fixed" },
  { name: "Sagittarius", symbol: "♐", element: "Fire", modality: "Mutable" },
  { name: "Capricorn", symbol: "♑", element: "Earth", modality: "Cardinal" },
  { name: "Aquarius", symbol: "♒", element: "Air", modality: "Fixed" },
  { name: "Pisces", symbol: "♓", element: "Water", modality: "Mutable" },
];

const PLANET_SYMBOLS: Record<string, string> = {
  Sun: "☉",
  Moon: "☽",
  Mercury: "☿",
  Venus: "♀",
  Mars: "♂",
  Jupiter: "♃",
  Saturn: "♄",
  Uranus: "⛢",
  Neptune: "♆",
  Pluto: "♇",
  Rahu: "☊",
  Ketu: "☋",
  Ascendant: "↑",
  Midheaven: "M",
};

const PLANET_COLORS: Record<string, string> = {
  Sun: "#FFD700",
  Moon: "#F0F8FF",
  Mercury: "#FF8C00",
  Venus: "#FF69B4",
  Mars: "#DC143C",
  Jupiter: "#DAA520",
  Saturn: "#808080",
  Uranus: "#40E0D0",
  Neptune: "#4169E1",
  Pluto: "#8B008B",
  Rahu: "#800080",
  Ketu: "#800080",
  Ascendant: "#00FF00",
  Midheaven: "#FF4500",
};

export function ChartVisualization({ planets, houses, size = 400 }: ChartVisualizationProps) {
  const center = size / 2;
  const outerRadius = center * 0.9;
  const innerRadius = center * 0.3;
  const houseRadius = center * 0.6;
  const planetRadius = center * 0.75;

  const getAngle = (longitude: number) => {
    // Convert longitude to SVG angle (0° at top, clockwise)
    return ((longitude - 90) * Math.PI) / 180;
  };

  const getPoint = (radius: number, angle: number) => ({
    x: center + radius * Math.cos(angle),
    y: center + radius * Math.sin(angle),
  });

  const signPaths = useMemo(() => {
    return ZODIAC_SIGNS.map((sign, i) => {
      const startAngle = getAngle(i * 30);
      const endAngle = getAngle((i + 1) * 30);
      const startOuter = getPoint(outerRadius, startAngle);
      const endOuter = getPoint(outerRadius, endAngle);
      const startInner = getPoint(innerRadius, startAngle);
      const endInner = getPoint(innerRadius, endAngle);

      return (
        <path
          key={sign.name}
          d={`M ${center} ${center} L ${startOuter.x} ${startOuter.y} A ${outerRadius} ${outerRadius} 0 0 1 ${endOuter.x} ${endOuter.y} L ${endInner.x} ${endInner.y} A ${innerRadius} ${innerRadius} 0 0 0 ${startInner.x} ${startInner.y} Z`}
          fill={i % 2 === 0 ? "#f8f9fa" : "#e9ecef"}
          stroke="#dee2e6"
          strokeWidth="1"
        />
      );
    });
  }, [center, outerRadius, innerRadius]);

  const signLabels = useMemo(() => {
    return ZODIAC_SIGNS.map((sign, i) => {
      const angle = getAngle(i * 30 + 15);
      const labelRadius = outerRadius * 1.05;
      const point = getPoint(labelRadius, angle);
      return (
        <text
          key={sign.name}
          x={point.x}
          y={point.y}
          textAnchor="middle"
          dominantBaseline="middle"
          fontSize={size * 0.035}
          fontWeight="bold"
          fill="#495057"
        >
          {sign.symbol}
        </text>
      );
    });
  }, [center, outerRadius, size]);

  const houseLines = useMemo(() => {
    return houses.map((house) => {
      const angle = getAngle(house.cusp);
      const start = getPoint(innerRadius, angle);
      const end = getPoint(outerRadius, angle);
      return (
        <line
          key={house.house}
          x1={start.x}
          y1={start.y}
          x2={end.x}
          y2={end.y}
          stroke="#adb5bd"
          strokeWidth="1"
          strokeDasharray="5,5"
        />
      );
    });
  }, [houses, center, innerRadius, outerRadius]);

  const houseLabels = useMemo(() => {
    return houses.map((house) => {
      const angle = getAngle(house.cusp + 15);
      const point = getPoint(houseRadius, angle);
      return (
        <text
          key={house.house}
          x={point.x}
          y={point.y}
          textAnchor="middle"
          dominantBaseline="middle"
          fontSize={size * 0.025}
          fontWeight="bold"
          fill="#6c757d"
        >
          {house.house}
        </text>
      );
    });
  }, [houses, center, houseRadius, size]);

  const planetElements = useMemo(() => {
    return planets.map((planet) => {
      const angle = getAngle(planet.longitude);
      const point = getPoint(planetRadius, angle);
      const symbol = PLANET_SYMBOLS[planet.name] || "●";
      const color = PLANET_COLORS[planet.name] || "#333";

      return (
        <g key={planet.name} className="planet-group">
          <circle
            cx={point.x}
            cy={point.y}
            r={size * 0.025}
            fill={color}
            stroke="#fff"
            strokeWidth="2"
            filter="drop-shadow(0 2px 4px rgba(0,0,0,0.2))"
          />
          <text
            x={point.x}
            y={point.y + size * 0.01}
            textAnchor="middle"
            dominantBaseline="middle"
            fontSize={size * 0.03}
            fill="#fff"
            fontWeight="bold"
          >
            {symbol}
          </text>
          {planet.retrograde && (
            <text
              x={point.x + size * 0.03}
              y={point.y - size * 0.03}
              textAnchor="middle"
              dominantBaseline="middle"
              fontSize={size * 0.02}
              fill="#dc3545"
              fontWeight="bold"
            >
              R
            </text>
          )}
        </g>
      );
    });
  }, [planets, center, planetRadius, size]);

  const ascendantLine = useMemo(() => {
    const asc = planets.find((p) => p.name === "Ascendant");
    if (!asc) return null;
    const angle = getAngle(asc.longitude);
    const start = getPoint(innerRadius * 0.5, angle);
    const end = getPoint(outerRadius * 1.02, angle);
    return (
      <line
        x1={start.x}
        y1={start.y}
        x2={end.x}
        y2={end.y}
        stroke="#28a745"
        strokeWidth="3"
        strokeDasharray="10,5"
      />
    );
  }, [planets, center, innerRadius, outerRadius]);

  const midheavenLine = useMemo(() => {
    const mc = planets.find((p) => p.name === "Midheaven");
    if (!mc) return null;
    const angle = getAngle(mc.longitude);
    const start = getPoint(innerRadius * 0.5, angle);
    const end = getPoint(outerRadius * 1.02, angle);
    return (
      <line
        x1={start.x}
        y1={start.y}
        x2={end.x}
        y2={end.y}
        stroke="#dc3545"
        strokeWidth="3"
        strokeDasharray="10,5"
      />
    );
  }, [planets, center, innerRadius, outerRadius]);

  return (
    <div className="flex flex-col items-center">
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="chart-wheel">
        <defs>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="2" result="coloredBlur" />
            <feMerge>
              <feMergeNode in="coloredBlur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        {/* Zodiac wheel background */}
        <circle
          cx={center}
          cy={center}
          r={outerRadius}
          fill="#fff"
          stroke="#343a40"
          strokeWidth="2"
        />
        <circle
          cx={center}
          cy={center}
          r={innerRadius}
          fill="#f8f9fa"
          stroke="#dee2e6"
          strokeWidth="1"
        />
        {/* Sign sectors */}
        {signPaths}
        {/* Sign symbols */}
        {signLabels}
        {/* House cusp lines */}
        {houseLines}
        {/* House numbers */}
        {houseLabels}
        {/* Ascendant line */}
        {ascendantLine}
        {/* Midheaven line */}
        {midheavenLine}
        {/* Planets */}
        {planetElements}
      </svg>

      {/* Legend */}
      <div className="mt-4 flex flex-wrap justify-center gap-4 text-xs" style={{ maxWidth: size }}>
        {planets.map((planet) => (
          <span
            key={planet.name}
            className="flex items-center gap-1 px-2 py-1 rounded bg-gray-50"
            style={{ borderColor: PLANET_COLORS[planet.name] || "#ccc" }}
          >
            <span
              className="w-2 h-2 rounded-full"
              style={{ backgroundColor: PLANET_COLORS[planet.name] || "#333" }}
            />
            <span className="font-medium text-gray-700">{planet.name}</span>
            <span className="text-gray-500">
              {planet.sign} {planet.longitude.toFixed(1)}°
            </span>
            {planet.retrograde && <span className="text-red-500 font-bold">R</span>}
          </span>
        ))}
      </div>
    </div>
  );
}

export function ChartVisualizationCompact({ planets, houses, size = 200 }: ChartVisualizationProps) {
  return <ChartVisualization planets={planets} houses={houses} size={size} />;
}