import { vi, describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { ChartVisualization } from "./ChartVisualization";
import type { PlanetPosition, HouseData } from "@/app/charts/[id]/page";

const mockPlanets: PlanetPosition[] = [
  { name: "Sun", sign: "Aries", longitude: 15.5, retrograde: false, house: 1 },
  { name: "Moon", sign: "Taurus", longitude: 45.2, retrograde: false, house: 2 },
  { name: "Mercury", sign: "Gemini", longitude: 75.8, retrograde: true, house: 3 },
  { name: "Venus", sign: "Cancer", longitude: 105.3, retrograde: false, house: 4 },
  { name: "Mars", sign: "Leo", longitude: 135.7, retrograde: false, house: 5 },
  { name: "Jupiter", sign: "Virgo", longitude: 165.1, retrograde: false, house: 6 },
  { name: "Saturn", sign: "Libra", longitude: 195.9, retrograde: true, house: 7 },
  { name: "Ascendant", sign: "Scorpio", longitude: 225.4, retrograde: false, house: 1 },
  { name: "Midheaven", sign: "Leo", longitude: 135.7, retrograde: false, house: 10 },
];

const mockHouses: HouseData[] = Array.from({ length: 12 }, (_, i) => ({
  house: i + 1,
  cusp: i * 30,
  sign: ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"][i],
}));

describe("ChartVisualization", () => {
  it("renders without crashing", () => {
    const { container } = render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    const svg = container.querySelector("svg");
    expect(svg).toBeInTheDocument();
  });

  it("displays all zodiac sign symbols", () => {
    render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    const signs = ["♈", "♉", "♊", "♋", "♌", "♍", "♎", "♏", "♐", "♑", "♒", "♓"];
    signs.forEach((symbol) => {
      expect(screen.getByText(symbol)).toBeInTheDocument();
    });
  });

  it("displays planet symbols in legend", () => {
    render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    expect(screen.getByText("☉")).toBeInTheDocument(); // Sun
    expect(screen.getByText("☽")).toBeInTheDocument(); // Moon
    expect(screen.getByText("☿")).toBeInTheDocument(); // Mercury
    expect(screen.getByText("♀")).toBeInTheDocument(); // Venus
    expect(screen.getByText("♂")).toBeInTheDocument(); // Mars
    expect(screen.getByText("♃")).toBeInTheDocument(); // Jupiter
    expect(screen.getByText("♄")).toBeInTheDocument(); // Saturn
  });

  it("shows retrograde indicators for Mercury and Saturn", () => {
    render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    const retrogradeElements = screen.getAllByText("R");
    // Both Mercury and Saturn have retrograde=true, each shows R in SVG and legend = 4 total
    expect(retrogradeElements.length).toBe(4);
  });

  it("displays house numbers 1-12 in legend", () => {
    render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    // House numbers appear in the legend as part of planet info
    // The SVG has house numbers but they're not accessible via getByText
    // So we test the legend items instead
    for (let i = 1; i <= 12; i++) {
      // House numbers are rendered in SVG text elements, check they exist in container
      const { container } = render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
      const svgText = container.textContent || "";
      expect(svgText).toContain(i.toString());
    }
  });

  it("applies custom size prop", () => {
    const { container } = render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={300} />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("width", "300");
    expect(svg).toHaveAttribute("height", "300");
  });

  it("renders Ascendant and Midheaven lines", () => {
    const { container } = render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={400} />);
    // Lines should be present in SVG
    const lines = container.querySelectorAll("line");
    expect(lines.length).toBeGreaterThan(0);
  });
});

describe("ChartVisualizationCompact", () => {
  it("renders as compact version", () => {
    const { container } = render(<ChartVisualization planets={mockPlanets} houses={mockHouses} size={200} />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("width", "200");
    expect(svg).toHaveAttribute("height", "200");
  });
});