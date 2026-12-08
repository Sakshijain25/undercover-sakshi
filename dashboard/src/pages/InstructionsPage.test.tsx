import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { mockApi } from "../testing";
import { InstructionsPage } from "./InstructionsPage";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the agent's instructions, read only", async () => {
  mockApi({
    "GET /api/agent/instructions": () => ({
      text: "# The UnderCover Agent\n\nDecide.",
    }),
  });
  render(<InstructionsPage />);
  expect(await screen.findByText(/# The UnderCover Agent/)).toBeDefined();
  expect(screen.getByText("Read only")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

it("says when the backend isn't answering", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<InstructionsPage />);
  expect(await screen.findByText("The backend isn't answering")).toBeDefined();
});
