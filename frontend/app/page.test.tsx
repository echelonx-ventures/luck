import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import Page from "../app/page";

describe("Home page", () => {
  it("renders without crashing", () => {
    render(<Page />);
    expect(screen.getByRole("heading", { level: 1 })).toBeTruthy();
  });
});
