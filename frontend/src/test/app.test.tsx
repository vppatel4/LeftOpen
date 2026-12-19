import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, vi } from "vitest";
import App from "../App";
import { RiskPill } from "../components/ui";

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <App />
    </MemoryRouter>,
  );
}

afterEach(() => vi.restoreAllMocks());

test("risk pill always shows words, not just color", () => {
  render(<RiskPill level="high" score={0.82} />);
  expect(screen.getByText("High risk")).toBeInTheDocument();
  expect(screen.getByText("82%")).toBeInTheDocument();
});

test("queue shows the API-down state when the API cannot be reached", async () => {
  vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
  renderAt("/");
  expect(await screen.findByText("The API is down")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /try again/i })).toBeInTheDocument();
});

test("queue lists questions from the API, highest risk first", async () => {
  const rows = [
    { id: 1, title: "Deadlock on insert", excerpt: "...", tags: ["sql-server"], posted_at: "2026-05-01T10:00:00",
      risk: 0.9, risk_level: "high", reasons: [], actual_unanswered: 1 },
    { id: 2, title: "Vacuum question", excerpt: "...", tags: ["postgresql"], posted_at: "2026-05-01T11:00:00",
      risk: 0.1, risk_level: "low", reasons: [], actual_unanswered: 0 },
  ];
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response(JSON.stringify(rows), { status: 200, headers: { "Content-Type": "application/json" } }),
  );
  renderAt("/");
  await waitFor(() => expect(screen.getAllByText("Deadlock on insert").length).toBeGreaterThan(0));
  const items = screen.getAllByRole("button", { pressed: undefined }).filter((b) => b.textContent?.includes("risk"));
  expect(items[0]).toHaveTextContent("Deadlock on insert");
});

test("queue shows an empty state when nothing matches", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    new Response("[]", { status: 200, headers: { "Content-Type": "application/json" } }),
  );
  renderAt("/");
  expect(await screen.findByText(/No questions match/)).toBeInTheDocument();
});
